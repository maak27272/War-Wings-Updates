using System;

// Presentation only. All scores, membership and levels are computed by the server.
public static class WarWingsSquadronDisplay
{
    public static string Personal(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425 ? squadron.PersonalPoint.ToString() : "0";
    }

    public static string Level(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425 ? "LV. " + squadron.Level.ToString() : "ONLINE";
    }

    public static string Progress(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425
            ? squadron.LevelPoints.ToString() + " / " + squadron.LevelNextPoints.ToString()
            : squadron.AccumulatePoint.ToString();
    }

    public static string Rank(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425 ? "#" + squadron.Rank.ToString() : "Online";
    }

    public static int RankingPosition(SquadronInfoData squadron, int fallback)
    {
        return squadron.ProtocolVersion >= 425 && squadron.Rank > 0 ? squadron.Rank : fallback;
    }

    public static string Season(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425 ? "Weekly ranking" : "Online members";
    }

    public static string Description(SquadronInfoData squadron)
    {
        return squadron.ProtocolVersion >= 425
            ? "Win battles to level up your squadron."
            : "Online weekly rewards are not configured yet.";
    }

    public static float Fill(SquadronInfoData squadron)
    {
        float numerator = squadron.ProtocolVersion >= 425 ? squadron.LevelPoints : squadron.AccumulatePoint;
        float denominator = squadron.ProtocolVersion >= 425 ? squadron.LevelNextPoints : 50000;
        if (denominator <= 0) return 0;
        return Math.Max(0, Math.Min(1, numerator / denominator));
    }
}
