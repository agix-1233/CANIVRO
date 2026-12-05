using System.ComponentModel;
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
    private readonly SettingsFile _settingsFile = new(Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "Canivro", "Workspace", "workspace.json"));
    private LaunchSettings _settings = LaunchSettings.Empty;
    private int _photoVersion;
    private bool _busy;

    public MainWindow()
    {
        InitializeComponent();

        using var identity = WindowsIdentity.GetCurrent();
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
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException or NotSupportedException or ArgumentException)
        {
            // A moved or invalid optional photo falls back to the built-in image.
        }
    }

    private void SignIn_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            _settings = _settingsFile.Read();
            if (_settings.IsConfigured)
                Show(WorkspaceView, StockButton);
            else
                EditSetup();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            _settings = LaunchSettings.Empty;
            EditSetup();
            ShowMessage("Saved shortcuts could not be read. Select the two existing shortcuts to repair setup.", true);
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
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or NotSupportedException or FormatException or ArgumentException)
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
        => await OpenModule(_settings.Stock, "Stock", StockButton);

    private async void Accounts_Click(object sender, RoutedEventArgs e)
        => await OpenModule(_settings.Accounts, "Accounts", AccountsButton);

    private async Task OpenModule(string path, string name, Button focus)
    {
        await RunBusy($"Opening {name}…", async () =>
        {
            await Task.Run(() => LegacyLauncher.Open(path, name));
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
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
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
