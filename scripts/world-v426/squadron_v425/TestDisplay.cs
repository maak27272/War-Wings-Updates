using System;
using System.Reflection;
using System.Runtime.Serialization;

public static class TestDisplay
{
    static int count;
    static void Equal(object actual, object expected, string detail)
    {
        if (!Object.Equals(actual, expected)) throw new Exception(detail + ": expected " + expected + ", got " + actual);
        count++;
    }

    public static void Main()
    {
        var recovery = Assembly.Load("WarWingsTdmRecovery");
        var decoder = recovery.GetType("SquadJsonV323", true).GetMethod("Decode",
            BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
        string json = "{\"ProtocolVersion\":425,\"Rank\":37,\"Score\":75,\"WeeklyPoint\":75," +
            "\"PersonalPoint\":45,\"AccumulatePoint\":50060,\"Level\":2,\"LevelPoints\":60,\"LevelNextPoints\":50000," +
            "\"MemberList\":[{\"ProtocolVersion\":425,\"WeeklyPoint\":45,\"AccumulatePoint\":300,\"Role\":1,\"Rank\":1}]}";
        var squadron = (SquadronInfoData)decoder.Invoke(null, new object[] { json, typeof(SquadronInfoData) });
        // Use the actual APK JSON decoder and native DTO methods. The private
        // cache deliberately differs so the test catches the old divide-by-four path.
        squadron.SetWeeklyPoint(999);
        squadron.MemberList[0].SetWeeklyPoint(999);
        Equal(squadron.GetWeeklyPoint(), 75, "native squad weekly points");
        Equal(squadron.MemberList[0].GetWeeklyPoint(), 45, "native member weekly points");
        Equal(squadron.MemberList[0].AccumulatePoint, 300, "member lifetime experience");
        Equal(WarWingsSquadronDisplay.Personal(squadron), "45", "personal summary");
        Equal(WarWingsSquadronDisplay.Progress(squadron), "60 / 50000", "level progress");
        Equal(WarWingsSquadronDisplay.Level(squadron), "LV. 2", "level label");
        Equal(WarWingsSquadronDisplay.Rank(squadron), "#37", "summary rank");
        Equal(WarWingsSquadronDisplay.RankingPosition(squadron, 1), 37, "filtered global rank");
        Equal(WarWingsSquadronDisplay.Fill(squadron), 60f / 50000f, "progress is per level");
        squadron.LevelNextPoints = 0;
        Equal(WarWingsSquadronDisplay.Fill(squadron), 0f, "invalid denominator");
        squadron.ProtocolVersion = 424;
        Equal(WarWingsSquadronDisplay.Level(squadron), "ONLINE", "legacy server summary");
        Equal(WarWingsSquadronDisplay.Progress(squadron), "50060", "legacy progress");
        Equal(WarWingsSquadronDisplay.RankingPosition(squadron, 3), 3, "legacy position fallback");
        var leader = new SquadronMemberData { ProtocolVersion = 425, Rank = 2, Role = 101, AccumulatePoint = 9999 };
        var contributor = new SquadronMemberData { ProtocolVersion = 425, Rank = 1, Role = 1, AccumulatePoint = 30 };
        foreach (string name in new[] { "osSquadronInfoUIProxy", "osSquadronMemberTab" })
        {
            var type = typeof(SquadronInfoData).Assembly.GetType(name, true);
            // Invoke only the pure comparer, without constructing Unity views.
            var view = FormatterServices.GetUninitializedObject(type);
            var sorter = type.GetMethod("MemberSorter", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
            Equal(Math.Sign((int)sorter.Invoke(view, new object[] { leader, contributor })), 1, name + " follows server contribution rank");
            Equal((int)sorter.Invoke(view, new object[] { contributor, contributor }), 0, name + " comparer equality");
            leader.ProtocolVersion = 424; contributor.ProtocolVersion = 424;
            Equal(Math.Sign((int)sorter.Invoke(view, new object[] { leader, contributor })), -1, name + " legacy sorting fallback");
            leader.ProtocolVersion = 425; contributor.ProtocolVersion = 425;
        }
        Console.WriteLine("Passed " + count + " managed-client checks using the APK's decoder and DTOs.");
    }
}
