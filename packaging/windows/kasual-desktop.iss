#define AppName "Kasual Desktop"
#define FirefoxSetup "firefox-setup.exe"
#define FirefoxAppPath "Software\Microsoft\Windows\CurrentVersion\App Paths\firefox.exe"

[Setup]
AppId={{8E0F6C52-5B0B-4C39-9E43-6D1B7A1C2F58}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=consoledesktop.org
VersionInfoVersion={#NumericVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
CloseApplications=no
OutputBaseFilename=kasual-desktop-{#AppVersion}-setup
SetupIconFile={#Stage}\assets\icons\kasual-desktop.ico
UninstallDisplayIcon={app}\assets\icons\kasual-desktop.ico
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"

[CustomMessages]
en.StillRunning=Kasual Desktop is still running. Close it and try again.
pl.StillRunning=Kasual Desktop nadal działa. Zamknij go i spróbuj ponownie.
en.RemoveSettings=Do you also want to delete your Kasual Desktop tiles, settings and web app sign-ins?
pl.RemoveSettings=Czy usunąć także kafle, ustawienia i logowania w aplikacjach WWW Kasual Desktop?
en.Streaming=Netflix, Prime Video, Apple TV, HBO Max, Canal+, Disney+ and the web:
pl.Streaming=Netflix, Prime Video, Apple TV, HBO Max, Canal+, Disney+ i strony WWW:
en.InstallFirefox=Install Mozilla Firefox, which these tiles need (downloads about 100 MB)
pl.InstallFirefox=Zainstaluj przeglądarkę Mozilla Firefox, której wymagają te kafle (pobierze ok. 100 MB)
en.DownloadingFirefox=Downloading Mozilla Firefox
pl.DownloadingFirefox=Pobieranie przeglądarki Mozilla Firefox
en.InstallingFirefox=Installing Mozilla Firefox...
pl.InstallingFirefox=Instalowanie przeglądarki Mozilla Firefox...
en.FirefoxNotDownloaded=Mozilla Firefox could not be downloaded. Kasual Desktop will be installed without it; you can install Firefox later from firefox.com.
pl.FirefoxNotDownloaded=Nie udało się pobrać przeglądarki Mozilla Firefox. Kasual Desktop zainstaluje się bez niej; możesz doinstalować ją później ze strony firefox.com.
en.FirefoxLanguage=en-US
pl.FirefoxLanguage=pl

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "firefox"; Description: "{cm:InstallFirefox}"; GroupDescription: "{cm:Streaming}"; Flags: unchecked; Check: not FirefoxIsInstalled

[InstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\src"
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{app}\apps"
Type: filesandordirs; Name: "{app}\assets"
Type: filesandordirs; Name: "{app}\locale"
Type: filesandordirs; Name: "{app}\packaging"

[Files]
Source: "{#Stage}\stop_installed.ps1"; Flags: dontcopy
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\src\windows_main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\icons\kasual-desktop.ico"; AppUserModelID: "org.consoledesktop.KasualDesktop"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\src\windows_main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\icons\kasual-desktop.ico"; AppUserModelID: "org.consoledesktop.KasualDesktop"; Tasks: desktopicon

[Run]
Filename: "{tmp}\{#FirefoxSetup}"; Parameters: "/S"; StatusMsg: "{cm:InstallingFirefox}"; Check: FirefoxIsDownloaded
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\src\windows_main.py"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: """{app}\src\windows_uninstall_main.py"""; Flags: runhidden; RunOnceId: "ForgetInstallation"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\src"
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{app}\apps"

[Code]
var
  FirefoxDownload: TDownloadWizardPage;

function FirefoxIsRegisteredIn(RootKey: Integer): Boolean;
var
  Path: String;
begin
  Result := RegQueryStringValue(RootKey, '{#FirefoxAppPath}', '', Path) and FileExists(RemoveQuotes(Path));
end;

function FirefoxIsInstalled: Boolean;
begin
  Result := FirefoxIsRegisteredIn(HKCU) or FirefoxIsRegisteredIn(HKLM);
end;

function FirefoxIsDownloaded: Boolean;
begin
  Result := FileExists(ExpandConstant('{tmp}\{#FirefoxSetup}'));
end;

procedure InitializeWizard;
begin
  FirefoxDownload := CreateDownloadPage(CustomMessage('DownloadingFirefox'), '', nil);
end;

procedure DownloadFirefox;
begin
  FirefoxDownload.Clear;
  FirefoxDownload.Add('https://download.mozilla.org/?product=firefox-latest-ssl&os=win64&lang='
    + CustomMessage('FirefoxLanguage'), '{#FirefoxSetup}', '');
  FirefoxDownload.Show;
  try
    try
      FirefoxDownload.Download;
    except
      Log('Firefox: ' + GetExceptionMessage);
      SuppressibleMsgBox(CustomMessage('FirefoxNotDownloaded'), mbInformation, MB_OK, IDOK);
    end;
  finally
    FirefoxDownload.Hide;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpReady) and WizardIsTaskSelected('firefox') and not FirefoxIsDownloaded then
    DownloadFirefox;
end;

function StopInstalled(Script: String): Boolean;
var
  ExitCode: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + Script + '" -App "' + ExpandConstant('{app}') + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ExitCode) and (ExitCode = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not DirExists(ExpandConstant('{app}\python')) then
    Exit;
  ExtractTemporaryFile('stop_installed.ps1');
  if not StopInstalled(ExpandConstant('{tmp}\stop_installed.ps1')) then
    Result := CustomMessage('StillRunning');
end;

procedure RemoveSettingsIfAgreed;
begin
  if UninstallSilent then
    Exit;
  if MsgBox(CustomMessage('RemoveSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
  begin
    DelTree(ExpandConstant('{userappdata}\kasual-desktop'), True, True, True);
    DelTree(ExpandConstant('{localappdata}\kasual-desktop'), True, True, True);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    StopInstalled(ExpandConstant('{app}\stop_installed.ps1'));
  if CurUninstallStep = usPostUninstall then
    RemoveSettingsIfAgreed;
end;
