using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

// Add versioned server fields without changing the legacy weekly-point path.
public static class PatchModels
{
    public static void Main(string[] args)
    {
        if (args.Length != 2) throw new ArgumentException("source Managed directory, output directory");
        var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(args[0]);
        using (var assembly = AssemblyDefinition.ReadAssembly(
            Path.Combine(args[0], "Assembly-CSharp.dll"),
            new ReaderParameters { AssemblyResolver = resolver }))
        {
            var module = assembly.MainModule;
            foreach (string name in new[] { "SquadronInfoData", "SquadronMemberData" })
            {
                var type = module.Types.Single(t => t.Name == name);
                string[] fields = name == "SquadronInfoData"
                    ? new[] { "ProtocolVersion", "Rank", "Level", "LevelPoints", "LevelNextPoints", "PersonalPoint", "WeeklyPoint" }
                    : new[] { "ProtocolVersion", "WeeklyPoint" };
                foreach (string field in fields)
                {
                    if (type.Fields.Any(f => f.Name == field))
                        throw new InvalidOperationException("Already patched field " + name + "." + field);
                    type.Fields.Add(new FieldDefinition(field, FieldAttributes.Public, module.TypeSystem.Int32));
                }
                var method = type.Methods.Single(m => m.Name == "GetWeeklyPoint");
                var il = method.Body.GetILProcessor();
                var original = method.Body.Instructions[0];
                var prefix = new[] {
                    Instruction.Create(OpCodes.Ldarg_0),
                    Instruction.Create(OpCodes.Ldfld, type.Fields.Single(f => f.Name == "ProtocolVersion")),
                    Instruction.Create(OpCodes.Ldc_I4, 425),
                    Instruction.Create(OpCodes.Blt, original),
                    Instruction.Create(OpCodes.Ldarg_0),
                    Instruction.Create(OpCodes.Ldfld, type.Fields.Single(f => f.Name == "WeeklyPoint")),
                    Instruction.Create(OpCodes.Ret)
                };
                foreach (var instruction in prefix) il.InsertBefore(original, instruction);
            }
            var member = module.Types.Single(t => t.Name == "SquadronMemberData");
            var protocol = member.Fields.Single(f => f.Name == "ProtocolVersion");
            var rank = member.Fields.Single(f => f.Name == "Rank");
            var compare = new MethodReference("CompareTo", module.TypeSystem.Int32, module.TypeSystem.Int32) { HasThis = true };
            compare.Parameters.Add(new ParameterDefinition(module.TypeSystem.Int32));
            foreach (string name in new[] { "osSquadronInfoUIProxy", "osSquadronMemberTab" })
            {
                var method = module.Types.Single(t => t.Name == name).Methods.Single(m => m.Name == "MemberSorter");
                if (!method.HasThis || method.Parameters.Count != 2)
                    throw new InvalidOperationException("Unexpected member comparer signature");
                var first = method.Body.Instructions[0];
                var prefix = new[] {
                    Instruction.Create(OpCodes.Ldarg_1), Instruction.Create(OpCodes.Ldfld, protocol),
                    Instruction.Create(OpCodes.Ldc_I4, 425), Instruction.Create(OpCodes.Blt, first),
                    Instruction.Create(OpCodes.Ldarg_2), Instruction.Create(OpCodes.Ldfld, protocol),
                    Instruction.Create(OpCodes.Ldc_I4, 425), Instruction.Create(OpCodes.Blt, first),
                    Instruction.Create(OpCodes.Ldarg_1), Instruction.Create(OpCodes.Ldflda, rank),
                    Instruction.Create(OpCodes.Ldarg_2), Instruction.Create(OpCodes.Ldfld, rank),
                    Instruction.Create(OpCodes.Call, compare), Instruction.Create(OpCodes.Ret)
                };
                foreach (var instruction in prefix) method.Body.GetILProcessor().InsertBefore(first, instruction);
            }
            Directory.CreateDirectory(args[1]);
            assembly.Write(Path.Combine(args[1], "Assembly-CSharp.dll"));
        }
        Console.WriteLine("Added versioned squadron DTOs and member sorting; original gamepad and legacy weekly logic retained.");
    }
}
