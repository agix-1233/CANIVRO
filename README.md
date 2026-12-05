# Canivro Workspace

A Windows workspace for the existing Canivro Stock and Accounts applications. The workspace uses the operator’s signed-in Windows account and launches the original Windows shortcuts. Microsoft Access continues to handle inventory, sales, accounting, accounts and printing.

## Open the workspace

1. On a Windows workstation where both legacy shortcuts already work, extract the release ZIP into a local folder.
2. Run `Canivro.Workspace.exe` and choose **Continue with Windows**. Any legacy Access sign-in or permission prompt still applies inside Access.
3. In **Workstation setup**, use **Browse** to select the existing Stock and Accounts `.lnk` files. Choose a database file itself only if staff normally open it directly. The original shortcut preserves settings such as the Access executable, arguments and working directory.
4. Save the shortcuts. Choose **Stock** or **Accounts**. Windows opens the selected module in its usual window. Closing or signing out of the workspace leaves any open Access windows under the operator’s control.
5. To change the sign-in image, open **Workstation setup**, select a JPG or PNG and save. The photo stays wherever you saved it. The workspace stores only its path in the current Windows profile. You can also place the original JPG or PNG beside the app as `login-photo.jpg` or `login-photo.png` so it appears from the first launch. The personal photo is shown in full with a light silver tint. The app uses its bundled Canivro image when a personal photo is unavailable.

The release contains the .NET desktop runtime. The existing Access or Access Runtime installation, drivers and printer setup are workstation prerequisites. Match package architecture to **Windows**, independently of the Access installation’s architecture. The archived barcode component is 32-bit. Keep the working Access installation and driver set for the first workstation trial. Target Windows 11 and Microsoft-supported Windows 10 editions listed by .NET 10. The current build is unsigned. [Microsoft Access deployment](https://support.microsoft.com/en-us/access/deploy-an-access-application) · [.NET 10 operating systems](https://github.com/dotnet/core/blob/main/release-notes/10.0/supported-os.md)

## Shared data and printing

Configure each workstation with its existing network-ready Stock and Accounts shortcuts. Both should resolve their linked tables to the same back-end database on the main computer. The archive contains historical link destinations, so verify the current links in Access before relying on the supplied files on a new computer. Use the documented Windows share and Access configuration already known to work at the shop. [Access split database guidance](https://support.microsoft.com/en-us/access/split-an-access-database)

- [Archive findings and workflow checks](docs/access-baseline.md)
- [Saved barcode margins and physical print checks](docs/barcode-printing.md)
- [Workstation rollout and workflow acceptance](docs/rollout-and-parity.md)
- [Legacy reports, sections and categories](docs/legacy-object-map.md)
- [Staff access and automatic backups](docs/administration-and-backups.md)

## Work on the source

Use the .NET 10 SDK. Restore and build from the repository root.

```powershell
dotnet build src/Canivro.Workspace/Canivro.Workspace.csproj -c Release
dotnet run --project src/Canivro.Workspace
dotnet run --project tests/Canivro.Workspace.Checks -c Release
```

Build a portable package for one Windows architecture with:

```powershell
dotnet publish src/Canivro.Workspace/Canivro.Workspace.csproj -c Release -r win-x64 --self-contained true -o dist/win-x64
```

GitHub Actions builds the Windows packages on pull requests and changes to `main`. Increase `Version` in the project file to publish a new release from `main`. Releases include ZIPs for x64, Arm64 and x86. Download a numbered build from **Releases** and retain the ZIP used for each workstation trial. Keep real Access files, workstation shortcuts, license information, printer exports containing internal hostnames, and family photos outside the repository.

Canivro provided its logo reference. The bundled monogram and sign-in photo come from the company's website. [Canivro](https://canivro.com/)
