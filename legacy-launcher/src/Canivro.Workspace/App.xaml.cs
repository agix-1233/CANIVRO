using System.Security;
using System.Text.Json;
using System.Windows;

namespace Canivro.Workspace;

public partial class App : Application
{
    protected override async void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        if (e.Args is ["--run-backup"])
        {
            ShutdownMode = ShutdownMode.OnExplicitShutdown;
            try
            {
                await Task.Run(BackupService.Run);
                Shutdown(0);
            }
            catch (Exception ex) when (ex is System.IO.InvalidDataException or System.IO.IOException or UnauthorizedAccessException
                                       or JsonException or ArgumentException or SecurityException)
            {
                Shutdown(1);
            }
            return;
        }

        if (e.Args is ["--administration"])
        {
            if (PolicyStore.IsAdministrator())
                new AdminWindow().Show();
            else
                Shutdown(1);
            return;
        }

        new MainWindow().Show();
    }
}
