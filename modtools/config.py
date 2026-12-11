"""Paths. Set LOCALEXILE_DIR to your LocalExile folder (the one with Client, data, Tools) and
LOCALEXILE_SRC to a checkout of https://github.com/LocalExile/LocalExile (for the dat schema)."""
import os, sys

def need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"Set the environment variable {name} (see README).")
    return v

ROOT = need("LOCALEXILE_DIR")
SRC = need("LOCALEXILE_SRC")
BUNDLES = os.path.join(ROOT, "Client", "Bundles2")
CLIENT_DB = os.path.join(ROOT, "data", "client.db")
NODE = os.path.join(ROOT, "Tools", "node", "node.exe")
SCHEMA = os.path.join(SRC, "data", "schema", "schema.min.json")
HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(HERE, "icons")
