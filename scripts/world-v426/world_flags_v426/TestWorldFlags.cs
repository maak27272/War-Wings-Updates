using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Globalization;

public static class TestWorldFlags
{
    static int checks;
    static readonly BindingFlags Flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
    static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
        checks++;
    }
    static int BigEndian(byte[] data, int offset)
    {
        return (data[offset] << 24) | (data[offset + 1] << 16) | (data[offset + 2] << 8) | data[offset + 3];
    }
    public static void Main(string[] args)
    {
        string[] codes = File.ReadAllLines(args[0]);
        var recovery = Assembly.Load("WarWingsTdmRecovery");
        var profile = recovery.GetType("ProfileCountriesV367", true);
        string[] selectable = (string[])profile.GetField("Codes", Flags).GetValue(null);
        var hangar = Assembly.Load("WarWingsLocalHangar");
        var identity = hangar.GetType("WarWingsLocalHangar.LocalPlayerIdentity", true);
        string[] saved = (string[])identity.GetField("Countries", Flags).GetValue(null);
        var combat = hangar.GetType("WarWingsLocalHangar.NativeCombatFlagsV239", true).GetMethod("Normalize", Flags);
        Check(codes.Length == 250, "Country and territory coverage");
        Check(selectable.SequenceEqual(codes), "Selector has the whole catalog");
        Check(saved.Contains("Unknown"), "Unknown choice is retained");
        int embedded = 0;
        foreach (string code in codes)
        {
            Check(saved.Contains(code), "Country cannot be saved: " + code);
            Check(WorldFlags426.Normalize("Nation_" + code.ToLowerInvariant()) == code, "Prefixed code: " + code);
            Check((string)profile.GetMethod("Normalize", Flags).Invoke(null, new object[] { code }) == code, "Profile whitelist: " + code);
            Check((string)combat.Invoke(null, new object[] { "Nation_" + code.ToLowerInvariant() }) == code, "Combat whitelist: " + code);
            Check(!String.IsNullOrEmpty((string)identity.GetMethod("CountryName", Flags).Invoke(null, new object[] { code })), "Selector label: " + code);
            byte[] png = WorldFlags426.Png(code);
            Check(WorldFlags426.CanServeAsset("Nation_" + code, typeof(UnityEngine.Texture2D)) == (png != null), "Typed texture route: " + code);
            Check(!WorldFlags426.CanServeAsset("Nation_" + code, typeof(UnityEngine.GameObject)), "Keep prefab route: " + code);
            Check(!WorldFlags426.CanServeAsset(code, typeof(UnityEngine.Texture2D)), "Do not intercept unrelated assets: " + code);
            if (png == null) continue;
            embedded++;
            Check(png.Length > 32 && png[0] == 137 && png[1] == 80 && png[2] == 78 && png[3] == 71, "PNG signature: " + code);
            Check(BigEndian(png, 16) == 122 && BigEndian(png, 20) == 77, "Native texture size: " + code);
        }
        Check(embedded == 165, "164 additions plus corrected Dominican Republic");
        Check(WorldFlags426.Png("CR") != null && WorldFlags426.Png("NP") != null, "Costa Rica and nonrectangular flag resources");
        Check(WorldFlags426.Png("US") == null, "Original US loader is retained");
        Check(WorldFlags426.Normalize("Soviet") == null && WorldFlags426.Normalize("Unknown") == null, "Legacy special fallback");
        Check(WorldFlags426.Normalize("../../CR") == null && WorldFlags426.Png(null) == null, "Unknown and invalid codes");
        Check(WorldFlags426.Normalize("UK") == "GB", "British alias");
        Check(!WorldFlags426.CanServeAsset("Nation_../../CR", typeof(UnityEngine.Texture2D)), "Reject invalid flag asset path");
        CultureInfo old = System.Threading.Thread.CurrentThread.CurrentUICulture;
        System.Threading.Thread.CurrentThread.CurrentUICulture = new CultureInfo("es-ES");
        Check(WorldFlags426.CountryName("CR") == "Costa Rica", "Spanish Costa Rica label");
        Check(WorldFlags426.CountryName("AD") == "Andorra", "Spanish new-country label");
        System.Threading.Thread.CurrentThread.CurrentUICulture = old;
        Console.WriteLine("Passed " + checks + " managed world-flag checks across all 250 codes; " + embedded + " embedded PNGs.");
    }
}
