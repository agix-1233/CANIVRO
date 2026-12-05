using System.Diagnostics;
using System.IO.Compression;
using System.Security.Principal;
using Canivro.Workspace;

internal static class WindowsIntegration
{
    public static void Check(string executable, string data, string root)
    {
        if (!OperatingSystem.IsWindows() || Environment.GetEnvironmentVariable("GITHUB_ACTIONS") != "true")
            throw new InvalidOperationException("The packaged Windows checks run on the temporary GitHub Windows runner.");

        var config = LocalJson.Location("backup-settings.json");
        var status = LocalJson.Location("backup-status.json");
        var gate = LocalJson.Location("backup.lock");
        if (File.Exists(config) || File.Exists(status) || File.Exists(gate))
            throw new InvalidOperationException("The test profile already has Canivro backup settings.");

        var taskName = $"Canivro backup test {Guid.NewGuid():N}";
        var taskSetup = Path.Combine(root, "task.xml");
        var outputFolder = Directory.CreateDirectory(Path.Combine(root, "Packaged backup")).FullName;
        var taskTool = Path.Combine(Environment.SystemDirectory, "schtasks.exe");
        using var identity = WindowsIdentity.GetCurrent();
        var sid = identity.User?.Value ?? throw new InvalidOperationException("Missing Windows test identity.");

        var installed = false;
        try
        {
            BackupSchedule.BuildTask(sid, executable, DateTime.Now.AddDays(1)).Save(taskSetup);
            Run(taskTool, 0, "/Create", "/TN", taskName, "/XML", taskSetup);
            installed = true;
            Run(taskTool, 0, "/Query", "/TN", taskName);

            LocalJson.Write(config, new BackupSettings([data], outputFolder, new TimeOnly(23, 0)));
            using (File.Open(data, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
                Run(executable, 1, "--run-backup");
            if (Directory.GetFiles(outputFolder).Length != 0)
                throw new InvalidOperationException("The scheduled executable left an artifact for a locked database.");

            Run(executable, 0, "--run-backup");
            var latest = BackupService.ReadStatus();
            if (latest?.LastArchive is null)
                throw new InvalidOperationException("The packaged app did not record a completed backup.");

            using var zip = ZipFile.OpenRead(latest.LastArchive);
            if (zip.GetEntry("manifest.json") is null || zip.Entries.Count != 2)
                throw new InvalidOperationException("The packaged app did not write the expected backup.");

            Console.WriteLine("Passed Windows Task Scheduler registration and packaged backup mode checks.");
        }
        finally
        {
            if (installed)
                Run(taskTool, 0, "/Delete", "/TN", taskName, "/F");
            File.Delete(config);
            File.Delete(status);
            File.Delete(gate);
        }
    }

    private static void Run(string executable, int expectedCode, params string[] arguments)
    {
        var command = new ProcessStartInfo(executable)
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        foreach (var argument in arguments)
            command.ArgumentList.Add(argument);

        using var process = Process.Start(command) ?? throw new InvalidOperationException("Windows did not start the check.");
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        if (!process.WaitForExit(30000))
        {
            process.Kill();
            throw new InvalidOperationException($"{Path.GetFileName(executable)} timed out.");
        }

        Task.WaitAll(stdout, stderr);
        if (process.ExitCode != expectedCode)
            throw new InvalidOperationException($"{Path.GetFileName(executable)} returned {process.ExitCode}. {stdout.Result} {stderr.Result}");
    }
}
