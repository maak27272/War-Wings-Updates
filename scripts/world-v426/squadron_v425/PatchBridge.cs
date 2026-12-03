using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class PatchBridge
{
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    static void WidenBranches(MethodDefinition method)
    {
        var opcodes = typeof(OpCodes).GetFields(BindingFlags.Public | BindingFlags.Static)
            .Where(f => f.FieldType == typeof(OpCode))
            .Select(f => (OpCode)f.GetValue(null)).ToDictionary(o => o.Name);
        foreach (var instruction in method.Body.Instructions)
        {
            if (instruction.OpCode.OperandType == OperandType.ShortInlineBrTarget)
                instruction.OpCode = opcodes[instruction.OpCode.Name.Substring(0, instruction.OpCode.Name.Length - 2)];
        }
    }

    static void Label(MethodDefinition method, string label, MethodReference replacement)
    {
        var instructions = method.Body.Instructions;
        var anchors = instructions.Where(i => i.OpCode == OpCodes.Ldstr && (string)i.Operand == label).ToArray();
        Require(anchors.Length > 0, "Missing UI label " + label);
        var il = method.Body.GetILProcessor();
        foreach (var anchor in anchors)
        {
            int index = instructions.IndexOf(anchor) + 1;
            var end = instructions.Skip(index).First(i =>
                i.OpCode == OpCodes.Call && ((MethodReference)i.Operand).Name == "RefTextV262");
            var expression = instructions.Skip(index).TakeWhile(i => i != end).ToArray();
            Require(expression.Length > 0, "Missing label value " + label);
            expression[0].OpCode = OpCodes.Ldarg_1;
            expression[0].Operand = null;
            foreach (var instruction in expression.Skip(1))
            {
                instruction.OpCode = OpCodes.Nop;
                instruction.Operand = null;
            }
            il.InsertAfter(expression[0], Instruction.Create(OpCodes.Call, replacement));
        }
    }

    public static void Main(string[] args)
    {
        if (args.Length != 2) throw new ArgumentException("source Managed directory, patched directory");
        var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(args[1]);
        resolver.AddSearchDirectory(args[0]);
        var parameters = new ReaderParameters { AssemblyResolver = resolver };
        using (var helper = AssemblyDefinition.ReadAssembly(Path.Combine(args[1], "WarWingsSquadronDisplay.dll"), parameters))
        using (var assembly = AssemblyDefinition.ReadAssembly(Path.Combine(args[0], "WarWingsTdmRecovery.dll"), parameters))
        {
            var module = assembly.MainModule;
            var display = helper.MainModule.Types.Single(t => t.Name == "WarWingsSquadronDisplay");
            Func<string, MethodReference> function = name => module.ImportReference(display.Methods.Single(m => m.Name == name));
            var bridge = module.Types.Single(t => t.Name == "IntegrationBridge");
            var summary = bridge.Methods.Single(m => m.Name == "SquadSummaryV323");
            WidenBranches(summary);
            Label(summary, "m_PersonnalPointLabel", function("Personal"));
            Label(summary, "m_PointProgressLabel", function("Progress"));
            Label(summary, "m_PointLevelLabel", function("Level"));
            Label(summary, "m_SquadronRankLabel", function("Rank"));
            Label(summary, "m_SeasonCountdownLabel", function("Season"));
            Label(summary, "m_PointRewardDescLabel", function("Description"));

            var fillCall = summary.Body.Instructions.Single(i => i.OpCode == OpCodes.Callvirt &&
                ((MethodReference)i.Operand).Name == "set_fillAmount");
            var expressionStart = summary.Body.Instructions.Last(i => i.Offset < fillCall.Offset && i.OpCode == OpCodes.Ldc_R4 && (float)i.Operand == 1f);
            var expression = summary.Body.Instructions.SkipWhile(i => i != expressionStart).TakeWhile(i => i != fillCall).ToArray();
            Require(expression.Any(i => i.OpCode == OpCodes.Ldc_R4 && (float)i.Operand == 50000f), "Progress-bar guard failed");
            expression[0].OpCode = OpCodes.Ldarg_1;
            expression[0].Operand = null;
            foreach (var instruction in expression.Skip(1)) { instruction.OpCode = OpCodes.Nop; instruction.Operand = null; }
            summary.Body.GetILProcessor().InsertAfter(expression[0], Instruction.Create(OpCodes.Call, function("Fill")));

            // Preserve the old positional fallback but use the true global rank,
            // including when a search returns only a subset of squadrons.
            var ranks = bridge.Methods.Single(m => m.Name == "SquadRanks323");
            WidenBranches(ranks);
            var rankStore = ranks.Body.Instructions.Single(i => i.OpCode == OpCodes.Stfld && ((FieldReference)i.Operand).Name == "Rank");
            var counter = rankStore.Previous;
            Require(counter.OpCode == OpCodes.Stloc_2 && counter.Previous.OpCode == OpCodes.Dup, "Unexpected ranking counter");
            var nextObject = rankStore.Next;
            var il = ranks.Body.GetILProcessor();
            var loadRow = Instruction.Create(OpCodes.Ldloc, ranks.Body.Variables[4]);
            il.InsertAfter(rankStore, loadRow);
            var loadSquadron = Instruction.Create(OpCodes.Ldloc_3); il.InsertAfter(loadRow, loadSquadron);
            var loadFallback = Instruction.Create(OpCodes.Ldloc_2); il.InsertAfter(loadSquadron, loadFallback);
            var compute = Instruction.Create(OpCodes.Call, function("RankingPosition")); il.InsertAfter(loadFallback, compute);
            il.InsertAfter(compute, Instruction.Create(OpCodes.Stfld, (FieldReference)rankStore.Operand));

            assembly.Write(Path.Combine(args[1], "WarWingsTdmRecovery.dll"));
        }
        Console.WriteLine("Patched squadron summary, member score display and true global rank; reward claims unchanged.");
    }
}
