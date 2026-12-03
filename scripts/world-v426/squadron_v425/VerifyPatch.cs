using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class VerifyPatch
{
    static int verified;
    static void Check(bool condition, string detail)
    {
        if (!condition) throw new InvalidOperationException(detail);
    }

    static IEnumerable<TypeDefinition> Types(IEnumerable<TypeDefinition> types)
    {
        foreach (var type in types)
        {
            yield return type;
            foreach (var child in Types(type.NestedTypes)) yield return child;
        }
    }

    static string Operand(MethodBody body, object value)
    {
        if (value == null) return "";
        if (value is Instruction) return "@" + body.Instructions.IndexOf((Instruction)value);
        if (value is Instruction[]) return String.Join(",", ((Instruction[])value).Select(i => Operand(body, i)).ToArray());
        if (value is VariableDefinition) return "v" + ((VariableDefinition)value).Index;
        if (value is ParameterDefinition) return "p" + ((ParameterDefinition)value).Index;
        if (value is MemberReference) return ((MemberReference)value).FullName;
        if (value is float) return ((float)value).ToString("R", System.Globalization.CultureInfo.InvariantCulture);
        if (value is double) return ((double)value).ToString("R", System.Globalization.CultureInfo.InvariantCulture);
        return value.ToString();
    }

    static string Body(MethodDefinition method)
    {
        if (!method.HasBody) return "no body";
        var body = method.Body;
        return body.InitLocals + "\n" + String.Join("\n", body.Variables.Select(v => v.VariableType.FullName).ToArray()) + "\n" +
            String.Join("\n", body.Instructions.Select(i => i.OpCode.Name + ":" + Operand(body, i.Operand)).ToArray()) + "\n" +
            String.Join("\n", body.ExceptionHandlers.Select(e => e.HandlerType + ":" + e.CatchType + ":" +
                Operand(body, e.TryStart) + ":" + Operand(body, e.TryEnd) + ":" +
                Operand(body, e.HandlerStart) + ":" + Operand(body, e.HandlerEnd) + ":" + Operand(body, e.FilterStart)).ToArray());
    }

    public static void Main(string[] args)
    {
        var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(args[0]);
        resolver.AddSearchDirectory(args[1]);
        foreach (string file in new[] { "Assembly-CSharp.dll", "WarWingsTdmRecovery.dll" })
        using (var original = AssemblyDefinition.ReadAssembly(Path.Combine(args[0], file), new ReaderParameters { AssemblyResolver = resolver }))
        using (var patched = AssemblyDefinition.ReadAssembly(Path.Combine(args[1], file), new ReaderParameters { AssemblyResolver = resolver }))
        {
            Check(original.Name.FullName == patched.Name.FullName, "Assembly identity changed");
            var before = Types(original.MainModule.Types).ToArray();
            var after = Types(patched.MainModule.Types).ToDictionary(t => t.FullName);
            Check(before.Length == after.Count, "Unexpected new or removed types");
            foreach (var type in before)
            {
                var replacement = after[type.FullName];
                Check(type.Attributes == replacement.Attributes, "Type flags changed: " + type.FullName);
                int additional = type.Name == "SquadronInfoData" ? 7 : type.Name == "SquadronMemberData" ? 2 : 0;
                Check(type.Fields.Count + additional == replacement.Fields.Count, "Unexpected fields: " + type.FullName);
                foreach (var field in type.Fields)
                {
                    var found = replacement.Fields.Single(f => f.Name == field.Name);
                    Check(field.FieldType.FullName == found.FieldType.FullName && field.Attributes == found.Attributes,
                        "Changed original field: " + field.FullName);
                }
                Check(type.Methods.Count == replacement.Methods.Count, "Method count changed: " + type.FullName);
                foreach (var method in type.Methods)
                {
                    var found = replacement.Methods.Single(m => m.FullName == method.FullName);
                    Check(method.Attributes == found.Attributes && method.ImplAttributes == found.ImplAttributes,
                        "Method attributes changed: " + method.FullName);
                    bool intended = (type.Name == "SquadronInfoData" || type.Name == "SquadronMemberData") && method.Name == "GetWeeklyPoint" ||
                        (type.Name == "osSquadronInfoUIProxy" || type.Name == "osSquadronMemberTab") && method.Name == "MemberSorter" ||
                        type.Name == "IntegrationBridge" && (method.Name == "SquadSummaryV323" || method.Name == "SquadRanks323");
                    if (intended) { Check(Body(method) != Body(found), "Expected patch missing: " + method.FullName); continue; }
                    Check(Body(method) == Body(found), "Unexpected IL change: " + method.FullName);
                    verified++;
                }
            }
            Check(original.MainModule.Resources.Count == patched.MainModule.Resources.Count, "Resource count changed");
            foreach (var resource in original.MainModule.Resources.OfType<EmbeddedResource>())
                Check(resource.GetResourceData().SequenceEqual(patched.MainModule.Resources.OfType<EmbeddedResource>()
                    .Single(r => r.Name == resource.Name).GetResourceData()), "Resource changed: " + resource.Name);
        }
        Console.WriteLine("Verified " + verified + " unchanged methods; only six intended squadron methods were modified.");
    }
}
