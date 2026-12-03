using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class PatchWorldFlags
{
    static void ArrayInitializer(ModuleDefinition module, TypeDefinition type, string fieldName, string[] codes, bool keepLegacy)
    {
        var method = type.Methods.Single(m => m.Name == ".cctor");
        var field = type.Fields.Single(f => f.Name == fieldName);
        var body = method.Body;
        var end = body.Instructions.Single(i => i.OpCode == OpCodes.Stsfld && ((FieldReference)i.Operand).FullName == field.FullName);
        var old = body.Instructions.TakeWhile(i => i != end).Concat(new[] { end }).ToArray();
        if (old.Any(i => i.OpCode.FlowControl == FlowControl.Branch || i.OpCode.FlowControl == FlowControl.Cond_Branch))
            throw new InvalidOperationException("Unexpected control flow in country initializer");
        string[] original = old.Where(i => i.OpCode == OpCodes.Ldstr).Select(i => (string)i.Operand).ToArray();
        var result = codes.AsEnumerable();
        if (keepLegacy) result = new[] { "Unknown" }.Concat(original.Where(c => c != "Unknown")).Concat(codes).Distinct();
        string[] values = result.ToArray();
        var il = body.GetILProcessor();
        var prefix = new List<Instruction> { Instruction.Create(OpCodes.Ldc_I4, values.Length), Instruction.Create(OpCodes.Newarr, module.TypeSystem.String) };
        for (int index = 0; index < values.Length; index++)
        {
            prefix.Add(Instruction.Create(OpCodes.Dup));
            prefix.Add(Instruction.Create(OpCodes.Ldc_I4, index));
            prefix.Add(Instruction.Create(OpCodes.Ldstr, values[index]));
            prefix.Add(Instruction.Create(OpCodes.Stelem_Ref));
        }
        prefix.Add(Instruction.Create(OpCodes.Stsfld, field));
        foreach (var instruction in prefix) il.InsertBefore(old[0], instruction);
        foreach (var instruction in old) il.Remove(instruction);
        Console.WriteLine(type.Name + "." + fieldName + ": " + original.Length + " -> " + values.Length);
    }

    static void ProviderPrefix(MethodDefinition method, MethodReference provider)
    {
        var first = method.Body.Instructions[0];
        var fallback = Instruction.Create(OpCodes.Pop);
        var prefix = new[] { Instruction.Create(OpCodes.Ldarg_0), Instruction.Create(OpCodes.Call, provider),
            Instruction.Create(OpCodes.Dup), Instruction.Create(OpCodes.Brfalse, fallback),
            Instruction.Create(OpCodes.Ret), fallback };
        foreach (var instruction in prefix) method.Body.GetILProcessor().InsertBefore(first, instruction);
    }

    public static void Main(string[] args)
    {
        if (args.Length != 3) throw new ArgumentException("Managed directory, output directory, codes.txt");
        string[] codes = File.ReadAllLines(args[2]).Where(c => c.Length > 0).ToArray();
        if (codes.Length != 250 || codes.Distinct().Count() != codes.Length || !codes.Contains("CR"))
            throw new InvalidOperationException("Incomplete world country catalog");
        var resolver = new DefaultAssemblyResolver(); resolver.AddSearchDirectory(args[0]); resolver.AddSearchDirectory(args[1]);
        var options = new ReaderParameters { AssemblyResolver = resolver };
        using (var provider = AssemblyDefinition.ReadAssembly(Path.Combine(args[1], "WarWingsWorldFlags.dll"), options))
        using (var recovery = AssemblyDefinition.ReadAssembly(Path.Combine(args[0], "WarWingsTdmRecovery.dll"), options))
        using (var hangar = AssemblyDefinition.ReadAssembly(Path.Combine(args[0], "WarWingsLocalHangar.dll"), options))
        using (var game = AssemblyDefinition.ReadAssembly(Path.Combine(args[0], "Assembly-CSharp.dll"), options))
        {
            var world = provider.MainModule.Types.Single(t => t.Name == "WorldFlags426");
            var module = recovery.MainModule;
            ArrayInitializer(module, module.Types.Single(t => t.Name == "ProfileCountriesV367"), "Codes", codes, false);
            var loader = module.Types.Single(t => t.Name == "IntegrationBridge").Methods.Single(m => m.Name == "OriginalCountryTexture335");
            ProviderPrefix(loader, module.ImportReference(world.Methods.Single(m => m.Name == "Load")));
            var identity = hangar.MainModule.Types.Single(t => t.Name == "LocalPlayerIdentity");
            ArrayInitializer(hangar.MainModule, identity, "Countries", codes, true);
            ProviderPrefix(identity.Methods.Single(m => m.Name == "CountryName"),
                hangar.MainModule.ImportReference(world.Methods.Single(m => m.Name == "CountryName")));
            var assetLoader = game.MainModule.Types.Single(t => t.Name == "osNguiRoot").Methods.Single(m => m.Name == "LoadAsset");
            if (!assetLoader.IsStatic || assetLoader.GenericParameters.Count != 1 || assetLoader.Parameters.Count != 2)
                throw new InvalidOperationException("Unexpected generic UI asset loader signature");
            var typeFromHandle = (MethodReference)assetLoader.Body.Instructions.Single(i => i.OpCode == OpCodes.Call &&
                ((MethodReference)i.Operand).Name == "GetTypeFromHandle").Operand;
            var first = assetLoader.Body.Instructions[0];
            var fallback = Instruction.Create(OpCodes.Pop);
            var assetPrefix = new[] {
                Instruction.Create(OpCodes.Ldarg_0), Instruction.Create(OpCodes.Ldtoken, assetLoader.GenericParameters[0]),
                Instruction.Create(OpCodes.Call, typeFromHandle),
                Instruction.Create(OpCodes.Call, game.MainModule.ImportReference(world.Methods.Single(m => m.Name == "Asset"))),
                Instruction.Create(OpCodes.Dup), Instruction.Create(OpCodes.Brfalse, fallback),
                Instruction.Create(OpCodes.Unbox_Any, assetLoader.GenericParameters[0]), Instruction.Create(OpCodes.Ret), fallback
            };
            foreach (var instruction in assetPrefix) assetLoader.Body.GetILProcessor().InsertBefore(first, instruction);
            Directory.CreateDirectory(args[1]);
            recovery.Write(Path.Combine(args[1], "WarWingsTdmRecovery.dll"));
            hangar.Write(Path.Combine(args[1], "WarWingsLocalHangar.dll"));
            game.Write(Path.Combine(args[1], "Assembly-CSharp.dll"));
        }
        Console.WriteLine("World flag catalogs and shared loader prepared; existing fallback remains intact.");
    }
}
