using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using Canivro.Workspace;

var root = Path.Combine(Path.GetTempPath(), $"canivro-check-{Guid.NewGuid():N}");
Directory.CreateDirectory(root);
try
{
    var live = Directory.CreateDirectory(Path.Combine(root, "Shared data")).FullName;
    var other = Directory.CreateDirectory(Path.Combine(root, "Additional data")).FullName;
    var backups = Directory.CreateDirectory(Path.Combine(root, "Verified backups")).FullName;
    var stock = Path.Combine(live, "Stock shortcut.lnk");
    var mainData = Path.Combine(live, "Canivro – 2026.mdb");
    var extraData = Path.Combine(other, "Canivro – 2026.mdb");
    var photo = Path.Combine(root, "Family photo.png");
    const string mainContent = "sample shared stock and accounts data";
    const string extraContent = "sample additional cheque data";
    File.WriteAllText(stock, "synthetic shortcut");
    File.WriteAllText(mainData, mainContent);
    File.WriteAllText(extraData, extraContent);

    var config = Path.Combine(root, "workspace.json");
    var settings = new SettingsFile(config);
    Require(!settings.Read().IsConfigured, "first run defaults");
    Require(LegacyLauncher.Validate(stock, "Stock") == stock, "keep the original shortcut");
    Require(LegacyLauncher.Validate(mainData, "Accounts") == mainData, "preserve the database path");
    var profile = new LaunchSettings(stock, mainData, photo);
    settings.Write(profile);
    Require(settings.Read() == profile, "settings round-trip with Unicode and spaces");
    settings.Write(profile with { Photo = null });
    Require(settings.Read().Photo is null, "settings can be replaced");
    File.WriteAllText(config, """{"Stock":"stock.lnk","Accounts":"accounts.lnk"}""");
    Require(settings.Read().Photo is null, "older settings without a photo");
    Expect<InvalidDataException>(() => LegacyLauncher.Validate("stock.lnk", "Stock"));
    Expect<InvalidDataException>(() => LegacyLauncher.Validate(Path.Combine(root, "other.exe"), "Stock"));
    Expect<FileNotFoundException>(() => LegacyLauncher.Validate(Path.Combine(root, "missing.lnk"), "Stock"));

    var staff = new[]
    {
        new StaffAccess("PC\\Stock", "S-1", ModuleAccess.Stock),
        new StaffAccess("PC\\Accounts", "S-2", ModuleAccess.Accounts),
        new StaffAccess("PC\\Both", "S-3", ModuleAccess.Both)
    };
    var policy = new WorkspacePolicy(true, stock, mainData, staff);
    Require(policy.For("S-1") == ModuleAccess.Stock && policy.For("S-2") == ModuleAccess.Accounts, "separate staff roles");
    Require(policy.For("S-3") == ModuleAccess.Both && policy.For("S-4") == ModuleAccess.None, "full and unassigned access");
    Require((policy with { Enabled = false }).For("S-4") == ModuleAccess.Both, "unmanaged launch behavior");

    Require(BackupService.TryReadTime("23:00", out var time) &&
            !BackupService.TryReadTime("24:00", out _), "daily time validation");
    Expect<InvalidDataException>(() => BackupService.Validate([mainData], live, time));
    Expect<InvalidDataException>(() => BackupService.Validate([stock], backups, time));
    var backup = BackupService.Validate([mainData, extraData, mainData], backups, time);
    Require(backup.Sources.Length == 2, "deduplicate the same database path");
    var archive = BackupService.CreateArchive(backup);
    using (var zip = ZipFile.OpenRead(archive))
    {
        var manifest = zip.GetEntry("manifest.json") ?? throw new Exception("Missing manifest.");
        using var json = JsonDocument.Parse(manifest.Open());
        Require(json.RootElement.GetProperty("Files").GetArrayLength() == 2, "per-file integrity manifest");
        VerifyEntry(zip, json, 0, "databases/01/Canivro – 2026.mdb", mainContent);
        VerifyEntry(zip, json, 1, "databases/02/Canivro – 2026.mdb", extraContent);
    }

    using (File.Open(mainData, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
        Expect<IOException>(() => BackupService.CreateArchive(backup));
    Require(Directory.GetFiles(backups).SequenceEqual([archive]), "locked source never appears as a completed backup");

    var empty = Path.Combine(live, "Empty.mdb");
    File.WriteAllBytes(empty, []);
    Expect<InvalidDataException>(() => BackupService.CreateArchive(BackupService.Validate([mainData, empty], backups, time)));
    Require(Directory.GetFiles(backups).SequenceEqual([archive]), "empty source leaves verified archives intact");
    Require(File.ReadAllText(mainData) == mainContent && File.ReadAllText(extraData) == extraContent, "source bytes preserved");

    var taskPath = Path.Combine(root, "task.xml");
    BackupSchedule.WriteTask(taskPath, "S-1-5-21-1-2-3-4", Path.Combine(root, "Canivro.Workspace.exe"),
        new DateTime(2026, 12, 5, 23, 0, 0));
    var xml = File.ReadAllText(taskPath);
    Require(File.ReadAllBytes(taskPath).Take(2).SequenceEqual(new byte[] { 0xFF, 0xFE }) &&
            xml.Contains("utf-16", StringComparison.OrdinalIgnoreCase), "Task Scheduler XML encoding");
    Require(xml.Contains("InteractiveToken") && xml.Contains("LeastPrivilege") &&
            xml.Contains("--run-backup") && xml.Contains("PT15M"), "daily task uses current user and limited retries");
    Console.WriteLine("Passed settings, role, backup integrity, locked file and schedule checks.");
    if (args is ["--windows-integration", var executable])
        WindowsIntegration.Check(Path.GetFullPath(executable), extraData, root);
}
finally
{
    Directory.Delete(root, recursive: true);
}

static void VerifyEntry(ZipArchive zip, JsonDocument manifest, int index, string name, string content)
{
    var entry = zip.GetEntry(name) ?? throw new Exception($"Missing archive entry {name}.");
    using var stream = entry.Open();
    using var reader = new StreamReader(stream);
    Require(reader.ReadToEnd() == content, $"byte content of {name}");
    using var hashInput = entry.Open();
    var expected = manifest.RootElement.GetProperty("Files")[index].GetProperty("Sha256").GetString();
    Require(Convert.ToHexString(SHA256.HashData(hashInput)) == expected, $"SHA-256 of {name}");
}

static void Require(bool condition, string name)
{
    if (!condition)
        throw new Exception($"Check failed for {name}.");
}

static void Expect<T>(Action action) where T : Exception
{
    try
    {
        action();
    }
    catch (T)
    {
        return;
    }
    throw new Exception($"Expected {typeof(T).Name}.");
}
