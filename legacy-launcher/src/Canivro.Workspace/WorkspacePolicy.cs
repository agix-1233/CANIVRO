using System.IO;
using System.Security;
using System.Security.Principal;
using System.Text.Json;
using Microsoft.Win32;

namespace Canivro.Workspace;

[Flags]
internal enum ModuleAccess
{
    None = 0,
    Stock = 1,
    Accounts = 2,
    Both = Stock | Accounts
}

internal sealed record StaffAccess(string Account, string Sid, ModuleAccess Role);

internal sealed record WorkspacePolicy(bool Enabled, string Stock, string Accounts, StaffAccess[] Staff)
{
    public static WorkspacePolicy Default { get; } = new(false, "", "", []);
    public ModuleAccess For(string sid) => Enabled
        ? Staff.FirstOrDefault(staff => staff.Sid == sid)?.Role ?? ModuleAccess.None
        : ModuleAccess.Both;
}

internal static class PolicyStore
{
    private const string RegistryPath = @"SOFTWARE\Canivro\Workspace";

    public static WorkspacePolicy Read()
    {
        using var localMachine = OpenLocalMachine();
        using var key = localMachine.OpenSubKey(RegistryPath);
        var saved = key?.GetValue("AccessPolicy");
        if (saved is null)
            return WorkspacePolicy.Default;
        if (saved is not string json)
            throw new InvalidDataException("The workstation access policy could not be read.");

        var policy = JsonSerializer.Deserialize<WorkspacePolicy>(json, LocalJson.Options);
        if (policy is null || policy.Staff is null ||
            policy.Staff.Any(staff => staff is null || string.IsNullOrWhiteSpace(staff.Sid) ||
                                     staff.Role is not (ModuleAccess.Stock or ModuleAccess.Accounts or ModuleAccess.Both)) ||
            (policy.Enabled && (string.IsNullOrWhiteSpace(policy.Stock) || string.IsNullOrWhiteSpace(policy.Accounts))))
            throw new InvalidDataException("The workstation access policy could not be read.");

        return policy;
    }

    public static void Write(WorkspacePolicy policy)
    {
        using var localMachine = OpenLocalMachine();
        using var key = localMachine.CreateSubKey(RegistryPath);
        if (key is null)
            throw new SecurityException("Windows did not grant permission to save the access policy.");

        key.SetValue("AccessPolicy", JsonSerializer.Serialize(policy, LocalJson.Options), RegistryValueKind.String);
    }

    private static RegistryKey OpenLocalMachine() => RegistryKey.OpenBaseKey(
        RegistryHive.LocalMachine, Environment.Is64BitOperatingSystem ? RegistryView.Registry64 : RegistryView.Registry32);

    public static bool IsAdministrator()
    {
        using var identity = WindowsIdentity.GetCurrent();
        return new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator);
    }
}
