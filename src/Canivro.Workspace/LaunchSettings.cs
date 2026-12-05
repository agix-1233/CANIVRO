using System.Diagnostics;
using System.IO;
using System.Text.Json;

namespace Canivro.Workspace;

internal sealed record LaunchSettings(string Stock, string Accounts, string? Photo = null)
{
    public static LaunchSettings Empty { get; } = new("", "");
    public bool IsConfigured => !string.IsNullOrWhiteSpace(Stock) && !string.IsNullOrWhiteSpace(Accounts);
}

internal sealed class SettingsFile(string path)
{
    private static readonly JsonSerializerOptions JsonOptions = new() { WriteIndented = true };

    public LaunchSettings Read()
    {
        if (!File.Exists(path))
            return LaunchSettings.Empty;

        using var stream = File.OpenRead(path);
        var settings = JsonSerializer.Deserialize<LaunchSettings>(stream, JsonOptions)
            ?? throw new InvalidDataException("The workspace settings could not be read.");

        return new LaunchSettings(settings.Stock ?? "", settings.Accounts ?? "", settings.Photo);
    }

    public void Write(LaunchSettings settings)
    {
        var directory = Path.GetDirectoryName(path)!;
        Directory.CreateDirectory(directory);

        // Write in the same directory so readers see either the previous or the new file.
        var tempPath = Path.Combine(directory, $"{Guid.NewGuid():N}.tmp");
        try
        {
            using (var stream = new FileStream(tempPath, FileMode.CreateNew, FileAccess.Write))
                JsonSerializer.Serialize(stream, settings, JsonOptions);

            File.Move(tempPath, path, overwrite: true);
        }
        finally
        {
            File.Delete(tempPath);
        }
    }
}

internal static class LegacyLauncher
{
    public const string PickerFilter =
        "Access shortcut or database|*.lnk;*.mdb;*.mde;*.accdb;*.accde";

    public static string Validate(string input, string name)
    {
        if (string.IsNullOrWhiteSpace(input))
            throw new InvalidDataException($"Choose the existing {name} shortcut.");

        var path = input.Trim();
        var extension = Path.GetExtension(path).ToLowerInvariant();
        if (!Path.IsPathFullyQualified(path) ||
            extension is not (".lnk" or ".mdb" or ".mde" or ".accdb" or ".accde"))
        {
            throw new InvalidDataException($"Choose a Windows shortcut or Access file for {name}.");
        }

        if (!File.Exists(path))
            throw new FileNotFoundException($"The {name} shortcut or Access file is unavailable. Check its location or network connection.");

        return Path.GetFullPath(path);
    }

    public static void Open(string input, string name)
    {
        var path = Validate(input, name);
        var launch = new ProcessStartInfo(path) { UseShellExecute = true };

        // Windows resolves a .lnk exactly as it would when opened from Explorer.
        // For a bare database, use the database's folder as the working directory.
        if (!Path.GetExtension(path).Equals(".lnk", StringComparison.OrdinalIgnoreCase))
            launch.WorkingDirectory = Path.GetDirectoryName(path)!;

        using var process = Process.Start(launch);
    }
}
