using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;

namespace Canivro.Workspace;

internal sealed record BackupSettings(string[] Sources, string Destination, TimeOnly At);
internal sealed record BackupStatus(DateTimeOffset Attempted, string Message, DateTimeOffset? LastSuccess, string? LastArchive);
internal sealed record BackupEntry(string Name, string Sha256);

internal static class BackupService
{
    private static string ConfigPath => LocalJson.Location("backup-settings.json");
    private static string StatusPath => LocalJson.Location("backup-status.json");

    public static BackupSettings? ReadSettings() => LocalJson.Read<BackupSettings>(ConfigPath);
    public static BackupStatus? ReadStatus() => LocalJson.Read<BackupStatus>(StatusPath);

    public static BackupSettings Validate(IEnumerable<string> inputs, string destination, TimeOnly at)
    {
        var sources = inputs.Where(input => !string.IsNullOrWhiteSpace(input))
            .Select(input => input.Trim()).ToArray();
        if (sources.Length == 0)
            throw new InvalidDataException("Choose the shared Access database to back up.");

        if (!Path.IsPathFullyQualified(destination) || !Directory.Exists(destination))
            throw new InvalidDataException("Choose an existing backup folder.");

        var folder = Path.TrimEndingDirectorySeparator(Path.GetFullPath(destination));
        var unique = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var source in sources)
        {
            if (!Path.IsPathFullyQualified(source) ||
                Path.GetExtension(source).ToLowerInvariant() is not (".mdb" or ".accdb"))
                throw new InvalidDataException("Choose an Access database file ending in .mdb or .accdb.");

            var path = Path.GetFullPath(source);
            if (!File.Exists(path))
                throw new InvalidDataException($"The database {Path.GetFileName(source)} is unavailable.");

            if (string.Equals(Path.GetDirectoryName(path), folder, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Choose a backup folder separate from the database folder.");

            unique.Add(path);
        }

        return new BackupSettings(unique.ToArray(), folder, at);
    }

    public static void Schedule(BackupSettings settings)
    {
        using var gate = TakeLock();
        var previous = ReadSettings();
        LocalJson.Write(ConfigPath, settings);
        try
        {
            BackupSchedule.Install(settings.At);
        }
        catch
        {
            if (previous is null)
                File.Delete(ConfigPath);
            else
                LocalJson.Write(ConfigPath, previous);
            throw;
        }
    }

    public static BackupStatus Run()
    {
        using var gate = TakeLock();
        var started = DateTimeOffset.Now;
        BackupStatus? previous;
        try
        {
            previous = ReadStatus();
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException)
        {
            previous = null;
        }

        string archive;
        try
        {
            var saved = ReadSettings() ?? throw new InvalidDataException("Set up the backup before running it.");
            var settings = Validate(saved.Sources ?? [], saved.Destination ?? "", saved.At);
            archive = CreateArchive(settings);
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException or CryptographicException or ArgumentException or NotSupportedException)
        {
            var message = ex is InvalidDataException ? ex.Message :
                "Backup could not finish. Check that the databases are closed and the backup folder is available.";
            TryWriteStatus(new BackupStatus(started, message, previous?.LastSuccess, previous?.LastArchive));
            throw new InvalidDataException(message, ex);
        }

        var status = new BackupStatus(started, "Backup verified successfully.", DateTimeOffset.Now, archive);
        return TryWriteStatus(status) ? status : status with
        {
            Message = "Backup verified successfully. Windows could not save the backup history."
        };
    }

    private static bool TryWriteStatus(BackupStatus status)
    {
        try
        {
            LocalJson.Write(StatusPath, status);
            return true;
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException)
        {
            return false;
        }
    }

    private static FileStream TakeLock()
    {
        var path = LocalJson.Location("backup.lock");
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        try
        {
            return new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
        }
        catch (IOException ex)
        {
            throw new InvalidDataException("Another backup or schedule update is running. Try again when it finishes.", ex);
        }
    }

    internal static string CreateArchive(BackupSettings settings)
    {
        var time = DateTimeOffset.UtcNow;
        var name = $"Canivro-{time:yyyyMMdd-HHmmss}-utc-{Guid.NewGuid():N}";
        var partial = Path.Combine(settings.Destination, name + ".partial");
        var final = Path.Combine(settings.Destination, name + ".zip");
        var entries = new List<BackupEntry>();

        try
        {
            WriteArchive(settings.Sources, partial, entries, time);
            VerifyArchive(partial, entries);
            File.Move(partial, final);
            return final;
        }
        finally
        {
            File.Delete(partial);
        }
    }

    private static void WriteArchive(string[] sources, string path, List<BackupEntry> entries, DateTimeOffset time)
    {
        var files = new List<FileStream>();
        try
        {
            // Open every database exclusively before taking any copies.
            foreach (var source in sources)
            {
                var file = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.None);
                files.Add(file);
                if (file.Length == 0)
                    throw new InvalidDataException($"The database {Path.GetFileName(source)} is empty.");
            }

            using var zip = ZipFile.Open(path, ZipArchiveMode.Create);
            for (var index = 0; index < files.Count; index++)
            {
                var name = $"databases/{index + 1:D2}/{Path.GetFileName(sources[index])}";
                var entry = zip.CreateEntry(name, CompressionLevel.Optimal);
                using var output = entry.Open();
                using var sha = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
                var buffer = new byte[81920];
                int read;
                while ((read = files[index].Read(buffer)) > 0)
                {
                    output.Write(buffer, 0, read);
                    sha.AppendData(buffer, 0, read);
                }

                entries.Add(new BackupEntry(name, Convert.ToHexString(sha.GetHashAndReset())));
            }

            using var manifest = zip.CreateEntry("manifest.json").Open();
            JsonSerializer.Serialize(manifest, new { CapturedUtc = time, Files = entries }, LocalJson.Options);
        }
        finally
        {
            foreach (var file in files)
                file.Dispose();
        }
    }

    private static void VerifyArchive(string path, List<BackupEntry> entries)
    {
        using var zip = ZipFile.OpenRead(path);
        foreach (var expected in entries)
        {
            var entry = zip.GetEntry(expected.Name)
                ?? throw new InvalidDataException("The new archive is missing a database.");
            using var stream = entry.Open();
            var actual = Convert.ToHexString(SHA256.HashData(stream));
            if (!string.Equals(expected.Sha256, actual, StringComparison.Ordinal))
                throw new InvalidDataException("The new archive did not pass its integrity check.");
        }
    }

    public static bool TryReadTime(string value, out TimeOnly at) =>
        TimeOnly.TryParseExact(value.Trim(), "HH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out at);
}
