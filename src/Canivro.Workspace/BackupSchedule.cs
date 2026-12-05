using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Security.Principal;
using System.Text;
using System.Xml.Linq;

namespace Canivro.Workspace;

internal static class BackupSchedule
{
    private static readonly XNamespace Schema = "http://schemas.microsoft.com/windows/2004/02/mit/task";

    private static string TaskName(string sid) => $"Canivro Workspace Backup - {sid}";

    public static void Install(TimeOnly at)
    {
        var sid = CurrentSid();
        var executable = Environment.ProcessPath ?? throw new InvalidDataException("Windows could not locate the workspace executable.");
        var xmlPath = LocalJson.Location($"backup-task-{Guid.NewGuid():N}.xml");
        var start = DateTime.Today.Add(at.ToTimeSpan());

        if (start <= DateTime.Now)
            start = start.AddDays(1);

        try
        {
            WriteTask(xmlPath, sid, executable, start);
            RunTaskTool("/Create", "/F", "/TN", TaskName(sid), "/XML", xmlPath);
        }
        finally
        {
            File.Delete(xmlPath);
        }
    }

    public static void Disable() => RunTaskTool("/Change", "/TN", TaskName(CurrentSid()), "/DISABLE");

    internal static void WriteTask(string path, string sid, string executable, DateTime start)
    {
        // Task Scheduler's command-line importer reliably reads UTF-16 task files.
        using var output = new StreamWriter(path, append: false, Encoding.Unicode);
        BuildTask(sid, executable, start).Save(output);
    }

    internal static XDocument BuildTask(string sid, string executable, DateTime start) =>
        new(new XElement(Schema + "Task", new XAttribute("version", "1.2"),
            Element("RegistrationInfo", Element("Description", "Back up and verify the shared Canivro Access databases.")),
            Element("Triggers", Element("CalendarTrigger",
                Element("StartBoundary", start.ToString("yyyy-MM-dd'T'HH:mm:ss", CultureInfo.InvariantCulture)),
                Element("Enabled", "true"),
                Element("ScheduleByDay", Element("DaysInterval", "1")))),
            Element("Principals", Element("Principal", new XAttribute("id", "CanivroOperator"),
                Element("UserId", sid), Element("LogonType", "InteractiveToken"), Element("RunLevel", "LeastPrivilege"))),
            Element("Settings", Element("MultipleInstancesPolicy", "IgnoreNew"),
                Element("DisallowStartIfOnBatteries", "false"), Element("StopIfGoingOnBatteries", "false"),
                Element("StartWhenAvailable", "true"), Element("Enabled", "true"), Element("ExecutionTimeLimit", "PT1H"),
                Element("RestartOnFailure", Element("Interval", "PT15M"), Element("Count", "8"))),
            Element("Actions", new XAttribute("Context", "CanivroOperator"),
                Element("Exec", Element("Command", executable), Element("Arguments", "--run-backup"),
                    Element("WorkingDirectory", Path.GetDirectoryName(executable) ?? AppContext.BaseDirectory)))));

    private static XElement Element(string name, params object[] contents) => new(Schema + name, contents);

    private static string CurrentSid()
    {
        using var user = WindowsIdentity.GetCurrent();
        return user.User?.Value ?? throw new InvalidDataException("Windows could not identify the backup operator.");
    }

    private static void RunTaskTool(params string[] args)
    {
        var command = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "schtasks.exe"))
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        foreach (var arg in args)
            command.ArgumentList.Add(arg);

        try
        {
            using var process = Process.Start(command) ?? throw new InvalidDataException("Windows Task Scheduler could not start.");
            var output = process.StandardOutput.ReadToEndAsync();
            var error = process.StandardError.ReadToEndAsync();
            if (!process.WaitForExit(20000))
            {
                process.Kill();
                throw new InvalidDataException("Windows Task Scheduler did not respond in time.");
            }
            Task.WaitAll(output, error);

            if (process.ExitCode != 0)
                throw new InvalidDataException($"Windows Task Scheduler could not update the schedule. {error.Result.Trim()}");
        }
        catch (Win32Exception ex)
        {
            throw new InvalidDataException("Windows Task Scheduler is unavailable.", ex);
        }
    }
}
