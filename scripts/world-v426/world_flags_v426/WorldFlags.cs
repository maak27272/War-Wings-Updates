using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using UnityEngine;

// A shared texture provider: screens keep their native UITexture/Material layout.
public static class WorldFlags426
{
    private static readonly Dictionary<string, string[]> names = ReadCatalog();
    private static readonly Dictionary<string, bool> resources = ReadResources();
    private static readonly Dictionary<string, Texture2D> textures = new Dictionary<string, Texture2D>(StringComparer.Ordinal);

    private static Dictionary<string, string[]> ReadCatalog()
    {
        var result = new Dictionary<string, string[]>(StringComparer.Ordinal);
        using (Stream stream = typeof(WorldFlags426).Assembly.GetManifestResourceStream("world.catalog"))
        using (var reader = new StreamReader(stream))
        {
            string line;
            while ((line = reader.ReadLine()) != null)
            {
                string[] parts = line.Split('\t');
                if (parts.Length != 3 || result.ContainsKey(parts[0])) throw new InvalidDataException("Invalid flag catalog");
                result.Add(parts[0], new[] { parts[1], parts[2] });
            }
        }
        return result;
    }

    private static Dictionary<string, bool> ReadResources()
    {
        var result = new Dictionary<string, bool>(StringComparer.Ordinal);
        foreach (string name in typeof(WorldFlags426).Assembly.GetManifestResourceNames())
            result[name] = true;
        return result;
    }

    public static string Normalize(string input)
    {
        if (input == null) return null;
        string code = input.Trim();
        if (code.StartsWith("Nation_", StringComparison.OrdinalIgnoreCase)) code = code.Substring(7);
        code = code.ToUpperInvariant();
        if (code == "UK") code = "GB";
        return names.ContainsKey(code) ? code : null;
    }

    public static string CountryName(string input)
    {
        string code = Normalize(input);
        if (code == null) return null;
        return names[code][CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "es" ? 1 : 0];
    }

    public static byte[] Png(string input)
    {
        string code = Normalize(input);
        if (code == null) return null;
        using (Stream stream = typeof(WorldFlags426).Assembly.GetManifestResourceStream("world.flag." + code.ToLowerInvariant()))
        {
            if (stream == null) return null; // Original flags retain their existing loader.
            var bytes = new byte[checked((int)stream.Length)];
            int offset = 0;
            while (offset < bytes.Length)
            {
                int count = stream.Read(bytes, offset, bytes.Length - offset);
                if (count <= 0) throw new EndOfStreamException();
                offset += count;
            }
            return bytes;
        }
    }

    public static bool CanServeAsset(string assetName, Type requestedType)
    {
        if (requestedType != typeof(Texture2D) || assetName == null ||
            !assetName.StartsWith("Nation_", StringComparison.OrdinalIgnoreCase)) return false;
        string code = Normalize(assetName);
        return code != null && resources.ContainsKey("world.flag." + code.ToLowerInvariant());
    }

    public static Texture2D Asset(string assetName, Type requestedType)
    {
        return CanServeAsset(assetName, requestedType) ? Load(assetName) : null;
    }

    public static Texture2D Load(string input)
    {
        string code = Normalize(input);
        if (code == null) return null;
        Texture2D texture;
        if (textures.TryGetValue(code, out texture)) return texture;
        byte[] png = Png(code);
        if (png == null) return null;
        texture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
        if (!texture.LoadImage(png))
        {
            UnityEngine.Object.Destroy(texture);
            return null;
        }
        texture.name = "WorldCountryFlag_" + code;
        texture.filterMode = FilterMode.Bilinear;
        texture.wrapMode = TextureWrapMode.Clamp;
        textures.Add(code, texture);
        return texture;
    }
}
