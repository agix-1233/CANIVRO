using System.ComponentModel;
using System.Diagnostics;
using System.Security;
using System.IO;
using System.Security.Principal;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

namespace Canivro.Workspace;

public partial class MainWindow : Window
{
    private readonly SettingsFile _settingsFile = new(LocalJson.Location("workspace.json"));
    private readonly string _sid;
    private LaunchSettings _settings = LaunchSettings.Empty;
    private int _photoVersion;
    private bool _busy;

    public MainWindow()
    {
        InitializeComponent();

        using var identity = WindowsIdentity.GetCurrent();
        _sid = identity.User?.Value ?? "";
        WindowsAccount.Text = identity.Name;
        SessionAccount.Text = identity.Name;
        Loaded += LoadPhotoOnStart;
    }

    private async void LoadPhotoOnStart(object sender, RoutedEventArgs e)
    {
        SignInButton.Focus();
        var currentVersion = _photoVersion;
        try
        {
            var photo = await Task.Run(() => ReadPhoto(_settingsFile.Read().Photo ?? FindPackagedPhoto()));
            if (currentVersion == _photoVersion)
                ApplyPhoto(photo);
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException or NotSupportedException or ArgumentException)
        {
            // A moved or invalid optional photo falls back to the built-in image.
        }
    }

    private void SignIn_Click(object sender, RoutedEventArgs e)
    {
        WorkspacePolicy policy;
        try
        {
            policy = PolicyStore.Read();
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or SecurityException or JsonException)
        {
            ShowMessage("The workstation access policy could not be read. Ask your administrator to check it.", true);
            return;
        }

        if (policy.Enabled)
        {
            var role = policy.For(_sid);
            if (role == ModuleAccess.None)
            {
                ShowMessage("This Windows account has no workspace access. Ask your administrator to assign Stock or Accounts.", true);
                return;
            }

            ShowModules(role, managed: true);
            return;
        }

        try
        {
            _settings = _settingsFile.Read();
            if (_settings.IsConfigured)
                ShowModules(ModuleAccess.Both, managed: false);
            else
                EditSetup();
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or JsonException)
        {
            _settings = LaunchSettings.Empty;
            EditSetup();
            ShowMessage("Saved shortcuts could not be read. Select the two existing shortcuts to repair setup.", true);
        }
    }

    private void ShowModules(ModuleAccess role, bool managed)
    {
        var stockVisible = role.HasFlag(ModuleAccess.Stock);
        var accountsVisible = role.HasFlag(ModuleAccess.Accounts);
        StockButton.Visibility = stockVisible ? Visibility.Visible : Visibility.Collapsed;
        AccountsButton.Visibility = accountsVisible ? Visibility.Visible : Visibility.Collapsed;
        Grid.SetColumnSpan(StockButton, accountsVisible ? 1 : 3);
        Grid.SetColumn(AccountsButton, stockVisible ? 2 : 0);
        Grid.SetColumnSpan(AccountsButton, stockVisible ? 1 : 3);
        SetupButton.Visibility = managed ? Visibility.Collapsed : Visibility.Visible;
        Show(WorkspaceView, stockVisible ? StockButton : AccountsButton);
    }

    private void Administration_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            var executable = Environment.ProcessPath ?? throw new Win32Exception();
            using var process = Process.Start(new ProcessStartInfo(executable, "--administration")
            {
                UseShellExecute = true,
                Verb = "runas"
            });
        }
        catch (Win32Exception ex) when (ex.NativeErrorCode == 1223)
        {
            // The operator closed the Windows administrator prompt.
        }
        catch (Win32Exception)
        {
            ShowMessage("Windows could not open Administration. Sign in with an administrator account and try again.", true);
        }
    }

    private void SignOut_Click(object sender, RoutedEventArgs e) => Show(SignInView, SignInButton);
    private void Setup_Click(object sender, RoutedEventArgs e) => EditSetup();

    private void EditSetup()
    {
        StockPath.Text = _settings.Stock;
        AccountsPath.Text = _settings.Accounts;
        PhotoPath.Text = _settings.Photo ?? "";
        BackButton.Content = _settings.IsConfigured ? "Back" : "Sign out";
        Show(SetupView, BrowseStockButton);
    }

    private void Back_Click(object sender, RoutedEventArgs e)
    {
        if (_settings.IsConfigured)
            Show(WorkspaceView, StockButton);
        else
            Show(SignInView, SignInButton);
    }

    private void BrowseStock_Click(object sender, RoutedEventArgs e) => Browse(StockPath, "Stock");
    private void BrowseAccounts_Click(object sender, RoutedEventArgs e) => Browse(AccountsPath, "Accounts");

    private void BrowsePhoto_Click(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFileDialog
        {
            Title = "Choose a sign-in photo",
            Filter = "Photo files|*.jpg;*.jpeg;*.png",
            CheckFileExists = true
        };
        if (picker.ShowDialog(this) == true)
        {
            PhotoPath.Text = picker.FileName;
            ClearMessage();
        }
    }

    private void ApplyPhoto(ImageSource? photo)
    {
        FamilyPhoto.Source = photo;
        FamilyPhotoPanel.Visibility = photo is null ? Visibility.Collapsed : Visibility.Visible;
        BrandBackdrop.Visibility = photo is null ? Visibility.Visible : Visibility.Collapsed;
    }

    private static string? FindPackagedPhoto()
    {
        foreach (var name in new[] { "login-photo.jpg", "login-photo.jpeg", "login-photo.png" })
        {
            var path = Path.Combine(AppContext.BaseDirectory, name);
            if (File.Exists(path))
                return path;
        }
        return null;
    }

    private static ImageSource? ReadPhoto(string? path)
    {
        if (string.IsNullOrWhiteSpace(path))
            return null;

        var extension = Path.GetExtension(path).ToLowerInvariant();
        if (!Path.IsPathFullyQualified(path) ||
            extension is not (".jpg" or ".jpeg" or ".png"))
            throw new InvalidDataException("Choose a JPG or PNG file for the sign-in photo.");

        var image = new BitmapImage();
        try
        {
            using var stream = File.OpenRead(path);
            image.BeginInit();
            image.StreamSource = stream;
            image.CacheOption = BitmapCacheOption.OnLoad;
            image.DecodePixelWidth = 1920;
            image.EndInit();
            image.Freeze();
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or NotSupportedException or FormatException or ArgumentException)
        {
            throw new InvalidDataException("The sign-in photo could not be opened. Browse for a readable JPG or PNG file.", ex);
        }
        return image;
    }

    private void Browse(TextBox input, string module)
    {
        var picker = new OpenFileDialog
        {
            Title = $"Choose the existing {module} shortcut",
            Filter = LegacyLauncher.PickerFilter,
            CheckFileExists = true,
            DereferenceLinks = false
        };
        if (picker.ShowDialog(this) == true)
        {
            input.Text = picker.FileName;
            ClearMessage();
        }
    }

    private async void Save_Click(object sender, RoutedEventArgs e)
    {
        var stock = StockPath.Text;
        var accounts = AccountsPath.Text;
        var photoPath = PhotoPath.Text.Trim();

        await RunBusy("Checking the shortcuts…", async () =>
        {
            var (settings, photo) = await Task.Run(() =>
            {
                var settings = new LaunchSettings(
                    LegacyLauncher.Validate(stock, "Stock"),
                    LegacyLauncher.Validate(accounts, "Accounts"),
                    photoPath.Length > 0 ? photoPath : null);

                if (string.Equals(settings.Stock, settings.Accounts, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Select a different shortcut or Access file for each module.");

                var photo = ReadPhoto(settings.Photo ?? FindPackagedPhoto());
                _settingsFile.Write(settings);
                return (settings, photo);
            });

            _settings = settings;
            _photoVersion++;
            ApplyPhoto(photo);
            Show(WorkspaceView, StockButton);
        }, StockButton);
    }

    private async void Stock_Click(object sender, RoutedEventArgs e)
        => await OpenModule(ModuleAccess.Stock, StockButton);

    private async void Accounts_Click(object sender, RoutedEventArgs e)
        => await OpenModule(ModuleAccess.Accounts, AccountsButton);

    private async Task OpenModule(ModuleAccess module, Button focus)
    {
        var name = module.ToString();
        await RunBusy($"Opening {name}…", async () =>
        {
            await Task.Run(() =>
            {
                var policy = PolicyStore.Read();
                if (!policy.For(_sid).HasFlag(module))
                    throw new InvalidDataException($"Your Windows account is not assigned to {name}.");

                var path = module == ModuleAccess.Stock
                    ? (policy.Enabled ? policy.Stock : _settings.Stock)
                    : (policy.Enabled ? policy.Accounts : _settings.Accounts);
                LegacyLauncher.Open(path, name);
            });
            ShowMessage($"Windows received the request to open {name}.");
        }, focus);
    }

    private async Task RunBusy(string status, Func<Task> action, Button workspaceFocus)
    {
        if (_busy)
            return;

        _busy = true;
        WorkspaceView.IsEnabled = false;
        SetupView.IsEnabled = false;
        SessionControls.IsEnabled = false;
        ShowMessage(status);

        try
        {
            await action();
        }
        catch (Exception ex) when (ex is FileNotFoundException or InvalidDataException)
        {
            ShowMessage(ex.Message, true);
        }
        catch (Win32Exception)
        {
            ShowMessage("Windows could not open the shortcut. Try the same shortcut from your desktop to check Access and its settings.", true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or SecurityException or JsonException)
        {
            ShowMessage("The shortcut or its settings could not be accessed. Check the path and your Windows permissions.", true);
        }
        finally
        {
            WorkspaceView.IsEnabled = true;
            SetupView.IsEnabled = true;
            SessionControls.IsEnabled = true;
            _busy = false;
            if (WorkspaceView.Visibility == Visibility.Visible)
                workspaceFocus.Focus();
            else if (SetupView.Visibility == Visibility.Visible)
                SaveButton.Focus();
        }
    }

    private void Show(FrameworkElement view, Control focus)
    {
        SignInView.Visibility = view == SignInView ? Visibility.Visible : Visibility.Collapsed;
        WorkspaceView.Visibility = view == WorkspaceView ? Visibility.Visible : Visibility.Collapsed;
        SetupView.Visibility = view == SetupView ? Visibility.Visible : Visibility.Collapsed;
        SessionControls.Visibility = view == SignInView ? Visibility.Collapsed : Visibility.Visible;
        ClearMessage();
        focus.Focus();
    }

    private void ShowMessage(string text, bool isError = false)
    {
        StatusText.Text = text;
        StatusText.Foreground = (System.Windows.Media.Brush)FindResource(isError ? "ErrorBrush" : "MutedBrush");
        StatusPanel.Visibility = Visibility.Visible;
    }

    private void ClearMessage()
    {
        StatusText.Text = "";
        StatusPanel.Visibility = Visibility.Collapsed;
    }
}
