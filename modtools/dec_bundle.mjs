// usage: node dec_bundle.mjs <bundle.bin> <out>    decompresses a whole PoE bundle (Oodle) to a file
import {pathToFileURL} from "url";
const {decompress} = await import(pathToFileURL(process.env.LOCALEXILE_DIR + "/Tools/ooz/node_modules/ooz-wasm/index.js").href);
import fs from "fs";
const b = fs.readFileSync(process.argv[2]);
const total = b.readUInt32LE(0), n = b.readInt32LE(36), gran = b.readInt32LE(40);
let off = 60 + 4 * n, outOff = 0;
const out = Buffer.alloc(total);
for (let i = 0; i < n; i++) {
  const cs = b.readInt32LE(60 + 4 * i);
  const raw = i === n - 1 ? total - outOff : gran;
  Buffer.from(decompress(b.subarray(off, off + cs), raw)).copy(out, outOff);
  off += cs; outOff += raw;
}
fs.writeFileSync(process.argv[3], out);
