using GameServer.Core.Protocol.Instance;
using GameServer.Modding;

// Registers the two jewels the monkey merchant sells in the server's own unique catalog (drop weight 0: they never drop,
// only the merchant creates them by name, see MonkeyWindow in the server patch).
//   Loved by the Sun  : +100 % reservation efficiency of skills (the stat is the unique "ReservationEfficiencyUnique__3__")
//   Ashes of the Sun  : life regeneration per level (3000 per minute per level = 50 Life per second per character level)
public sealed class MonkeyJewels : IMod
{
    static UniqueCatalog.Definition Jewel(string name, int influence, string mod, int value) =>
        new(name, "Metadata/Items/Jewels/JewelPrismatic", new[] { mod }, 1, false, Array.Empty<string>(),
            new[] { new UniqueCatalog.RollRange(mod, 0, value, value, false) }, false, (ItemInfluence)influence, 0, false,
            Array.Empty<UniqueCatalog.RollGroup>(), 0);

    public void Load(IModContext context)
    {
        string id = context.Manifest.Id;
        context.Lifetime.Own(UniqueCatalog.RegisterOverlay(id, Jewel("Loved by the Sun", 2, "ReservationEfficiencyUnique__3__", 100), 0.0, 0.0));
        context.Lifetime.Own(UniqueCatalog.RegisterOverlay(id, Jewel("Ashes of the Sun", 4, "LifeRegenerationPerLevelUnique__1", 3000), 0.0, 0.0));
        context.Log("monkeyjewels: registered Loved by the Sun and Ashes of the Sun");
    }
}
