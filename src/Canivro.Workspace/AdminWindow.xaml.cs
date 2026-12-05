using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Globalization;
using System.IO;
using System.Security;
using System.Security.Principal;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Win32;

namespace Canivro.Workspace;

public partial class AdminWindow : Window
{
    private readonly ObservableCollection<StaffAccess> _staff = [];
    private bool _busy;

    public AdminWindow()
    {
        InitializeComponent();
        StaffList.ItemsSource = _staff;
        LoadStaff();
        LoadBackup();
    }

    protected override void OnClosing(CancelEventArgs e)
    {
        if (_busy)
        {
            e.Cancel = true;
            Tell("Wait for the current operation to finish before closing Administration.");
        }
        base.OnClosing(e);
    }

    private void LoadStaff()
    {
        try
        {
            var policy = PolicyStore.Read();
            ManagedAccess.IsChecked = policy.Enabled;
            StockShortcut.Text = policy.Stock;
            AccountsShortcut.Text = policy.Accounts;
            foreach (var staff in policy.Staff)
                _staff.Add(staff);
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or SecurityException or JsonException)
        {
            Tell("The saved staff policy could not be read. It can be repaired by saving the correct settings.", true);
        }
    }

    private void LoadBackup()
    {
        try
        {
            var settings = BackupService.ReadSettings();
            if (settings is not null)
            {
                BackupFiles.Text = string.Join(Environment.NewLine, settings.Sources ?? []);
                BackupFolder.Text = settings.Destination;
                BackupTime.Text = settings.At.ToString("HH:mm", CultureInfo.InvariantCulture);
            }
            UpdateBackupSummary();
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException)
        {
            BackupSummary.Text = "The saved backup settings could not be read. Choose the database and backup folder again.";
        }
    }

    private void PickStock_Click(object sender, RoutedEventArgs e) => PickShortcut(StockShortcut, "Stock");
    private void PickAccounts_Click(object sender, RoutedEventArgs e) => PickShortcut(AccountsShortcut, "Accounts");

    private void PickShortcut(TextBox box, string module)
    {
        var picker = new OpenFileDialog
        {
            Title = $"Choose the existing {module} shortcut",
            Filter = LegacyLauncher.PickerFilter,
            CheckFileExists = true,
            DereferenceLinks = false
        };
        if (picker.ShowDialog(this) == true)
            box.Text = picker.FileName;
    }

    private void StaffSelected(object sender, SelectionChangedEventArgs e)
    {
        if (StaffList.SelectedItem is StaffAccess selected)
        {
            AccountInput.Text = selected.Account;
            RoleInput.SelectedIndex = (int)selected.Role - 1;
        }
    }

    private async void UpsertStaff_Click(object sender, RoutedEventArgs e)
    {
        var name = AccountInput.Text.Trim();
        if (name.Length == 0)
        {
            Tell("Enter an existing Windows account, such as OFFICE-PC\\alex.", true);
            return;
        }

        var role = (ModuleAccess)(RoleInput.SelectedIndex + 1);
        await Run("Looking up the Windows account…", async () =>
        {
            var staff = await Task.Run(() =>
            {
                var account = name.Contains('\\') || name.Contains('@')
                    ? new NTAccount(name)
                    : new NTAccount(Environment.MachineName, name);
                var sid = (SecurityIdentifier)account.Translate(typeof(SecurityIdentifier));
                var display = (NTAccount)sid.Translate(typeof(NTAccount));
                return new StaffAccess(display.Value, sid.Value, role);
            });

            var old = _staff.FirstOrDefault(r => r.Sid == staff.Sid);
            if (old is null)
                _staff.Add(staff);
            else
                _staff[_staff.IndexOf(old)] = staff;
            StaffList.SelectedItem = staff;
            Tell("Staff access updated in this list. Save staff access to apply it.");
        });
    }

    private void RemoveStaff_Click(object sender, RoutedEventArgs e)
    {
        if (StaffList.SelectedItem is not StaffAccess selected)
        {
            Tell("Select a staff assignment to remove.", true);
            return;
        }
        _staff.Remove(selected);
        AccountInput.Clear();
        Tell("Assignment removed from this list. Save staff access to apply it.");
    }

    private async void SavePolicy_Click(object sender, RoutedEventArgs e)
    {
        var managed = ManagedAccess.IsChecked == true;
        var staff = _staff.ToArray();
        var stock = StockShortcut.Text.Trim();
        var accounts = AccountsShortcut.Text.Trim();

        if (managed && staff.Length == 0)
        {
            Tell("Assign at least one existing Windows account before turning on roles.", true);
            return;
        }

        await Run("Saving staff access…", async () =>
        {
            await Task.Run(() =>
            {
                if (managed)
                {
                    stock = LegacyLauncher.Validate(stock, "Stock");
                    accounts = LegacyLauncher.Validate(accounts, "Accounts");
                    if (string.Equals(stock, accounts, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Choose a different shortcut or Access file for each module.");
                }

                PolicyStore.Write(new WorkspacePolicy(managed, stock, accounts, staff));
            });
            Tell(managed
                ? "Staff access is active on this workstation. Sign out of the workspace and continue with Windows to refresh the module menu."
                : "Staff access is off. Operators can open their own configured shortcuts.");
        });
    }

    private void PickDatabases_Click(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFileDialog
        {
            Title = "Choose the shared Access database and any additional data files",
            Filter = "Access databases|*.mdb;*.accdb",
            CheckFileExists = true,
            Multiselect = true
        };

        if (picker.ShowDialog(this) == true)
            BackupFiles.Text = string.Join(Environment.NewLine, picker.FileNames);
    }

    private void PickBackupFolder_Click(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFolderDialog { Title = "Choose the backup folder" };
        if (picker.ShowDialog(this) == true)
            BackupFolder.Text = picker.FolderName;
    }

    private async void SaveSchedule_Click(object sender, RoutedEventArgs e)
    {
        if (!BackupService.TryReadTime(BackupTime.Text, out var at))
        {
            Tell("Enter the backup time as HH:mm, such as 23:00.", true);
            return;
        }

        var sources = BackupFiles.Text.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries);
        var folder = BackupFolder.Text.Trim();
        await Run("Saving the daily schedule…", async () =>
        {
            await Task.Run(() => BackupService.Schedule(BackupService.Validate(sources, folder, at)));
            Tell($"Daily backup scheduled at {at.ToString("HH:mm", CultureInfo.InvariantCulture)} for this Windows account.");
        });
    }

    private async void RunBackup_Click(object sender, RoutedEventArgs e)
    {
        await Run("Copying and verifying the configured databases…", async () =>
        {
            var result = await Task.Run(BackupService.Run);
            Tell(result.Message);
        }, refreshBackup: true);
    }

    private async void DisableSchedule_Click(object sender, RoutedEventArgs e)
    {
        await Run("Pausing the daily schedule…", async () =>
        {
            await Task.Run(BackupSchedule.Disable);
            Tell("Daily backup paused. Save the schedule to resume it.");
        });
    }

    private void UpdateBackupSummary()
    {
        try
        {
            var state = BackupService.ReadStatus();
            BackupSummary.Text = state is null
                ? "No backup has run for this Windows profile yet."
                : $"Last attempt {state.Attempted.ToLocalTime():g}. {state.Message}";
            BackupLocation.Text = state?.LastSuccess is null
                ? ""
                : $"Last verified archive {state.LastSuccess.Value.ToLocalTime():g}\n{state.LastArchive}";
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException)
        {
            BackupSummary.Text = "The backup history could not be read.";
            BackupLocation.Text = "";
        }
    }

    private async Task Run(string progress, Func<Task> operation, bool refreshBackup = false)
    {
        if (_busy)
            return;

        _busy = true;
        AdminTabs.IsEnabled = false;
        Tell(progress);
        try
        {
            await operation();
        }
        catch (IdentityNotMappedException)
        {
            Tell("Windows could not find that account. Check the computer or domain name and try again.", true);
        }
        catch (Exception ex) when (ex is InvalidDataException or FileNotFoundException)
        {
            Tell(ex.Message, true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException
                                   or SecurityException or JsonException or InvalidOperationException)
        {
            Tell("Windows could not finish the operation. Check the file paths and permissions, then try again.", true);
        }
        finally
        {
            AdminTabs.IsEnabled = true;
            _busy = false;
            if (refreshBackup)
                UpdateBackupSummary();
        }
    }

    private void Tell(string message, bool error = false)
    {
        Status.Text = message;
        Status.Foreground = (Brush)FindResource(error ? "ErrorBrush" : "MutedBrush");
    }
}
