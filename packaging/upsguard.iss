; UPSGuard installer (Inno Setup 6). Built by packaging\build.ps1, which passes /DAppVersion=x.y.z
; after PyInstaller has filled dist\upsguard.
;
; Installs to C:\Program Files\UPSGuard only (no folder choice): the service runs from there as
; SYSTEM, so the folder must be one that ordinary users cannot change. Data and config live in
; C:\ProgramData\UPSGuard (created and locked down by "upsguard.exe service install").

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define Root ".."

[Setup]
AppId={{8D3B6E2A-4C1F-4E8B-9A7D-5F2C1B0E6A93}
AppName=UPSGuard
AppVersion={#AppVersion}
AppVerName=UPSGuard {#AppVersion}
AppPublisher=UPSGuard
AppPublisherURL=https://github.com/MarcSant71/UPSGuard
AppSupportURL=https://github.com/MarcSant71/UPSGuard/issues
DefaultDirName={autopf}\UPSGuard
DisableDirPage=yes
DefaultGroupName=UPSGuard
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Root}\dist
OutputBaseFilename=UPSGuard-Setup-{#AppVersion}
SetupIconFile={#Root}\upsguard\assets\online.ico
UninstallDisplayIcon={app}\upsguardw.exe
UninstallDisplayName=UPSGuard
LicenseFile={#Root}\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; The installer asks for the language (default: the Windows language).
ShowLanguageDialog=yes
; Setup stops the service and the tray icons itself (PrepareToInstall).
CloseApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
; The first window: plain wording instead of Inno's "idioma pra usar durante a instalação".
brazilianportuguese.SelectLanguageTitle=Instalação do UPSGuard
brazilianportuguese.SelectLanguageLabel=Selecione o Idioma:
english.SelectLanguageTitle=UPSGuard Setup
english.SelectLanguageLabel=Select the language:

[CustomMessages]
; The language chosen in this installer is also the language of UPSGuard's messages and windows.
brazilianportuguese.LangCode=pt
english.LangCode=en
brazilianportuguese.InstallingService=Instalando e iniciando o serviço UPSGuard...
english.InstallingService=Installing and starting the UPSGuard service...
brazilianportuguese.ServiceFailed=Não foi possível instalar o serviço UPSGuard (código %1).%n%nVeja C:\ProgramData\UPSGuard\upsguard.log, ou rode como administrador:%n"%2" service install
english.ServiceFailed=The UPSGuard service could not be installed (code %1).%n%nSee C:\ProgramData\UPSGuard\upsguard.log, or run as administrator:%n"%2" service install
brazilianportuguese.OpenSettings=Abrir as configurações (Telegram, programa a executar no desligamento)
english.OpenSettings=Open the settings (Telegram, program to run on shutdown)
brazilianportuguese.SettingsShortcut=UPSGuard - Configurações
english.SettingsShortcut=UPSGuard - Settings
brazilianportuguese.TrayShortcut=UPSGuard - Ícone de status
english.TrayShortcut=UPSGuard - Status icon
brazilianportuguese.DataShortcut=UPSGuard - Log e histórico
english.DataShortcut=UPSGuard - Log and history
brazilianportuguese.RemoveData=Apagar também as configurações, o log e o histórico do UPSGuard?%n%n(C:\ProgramData\UPSGuard)%n%nEscolha Não para manter, por exemplo, para reinstalar depois.
english.RemoveData=Also delete UPSGuard's settings, log and history?%n%n(C:\ProgramData\UPSGuard)%n%nChoose No to keep them, for example to reinstall later.

[InstallDelete]
; Libraries of an older version must not linger next to the new ones.
Type: filesandordirs; Name: "{app}\_internal"
; Shipped up to 0.1.2; both are on GitHub. The settings window is the way to configure, and
; the real configuration is C:\ProgramData\UPSGuard\config.toml.
Type: files; Name: "{app}\config.example.toml"
Type: files; Name: "{app}\README.md"

[Files]
Source: "{#Root}\dist\upsguard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Root}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\UPSGuard\{cm:SettingsShortcut}"; Filename: "{app}\upsguardw.exe"; Parameters: "settings"
Name: "{autoprograms}\UPSGuard\{cm:TrayShortcut}"; Filename: "{app}\upsguardw.exe"; Parameters: "tray"
Name: "{autoprograms}\UPSGuard\{cm:DataShortcut}"; Filename: "{commonappdata}\UPSGuard"
Name: "{autoprograms}\UPSGuard\{cm:UninstallProgram,UPSGuard}"; Filename: "{uninstallexe}"

[Registry]
; Read by the service (which runs as SYSTEM, whose own language may differ), the icon and the
; settings window.
Root: HKLM; Subkey: "Software\UPSGuard"; ValueType: string; ValueName: "Language"; ValueData: "{cm:LangCode}"; Flags: uninsdeletekey
; The status icon starts for every user who logs in.
Root: HKLM; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "UPSGuard"; ValueData: """{app}\upsguardw.exe"" tray"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\upsguardw.exe"; Parameters: "tray"; Flags: runasoriginaluser nowait
Filename: "{app}\upsguardw.exe"; Parameters: "settings"; Description: "{cm:OpenSettings}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM upsguardw.exe"; Flags: runhidden waituntilterminated; RunOnceId: "StopTray"
Filename: "{app}\upsguard.exe"; Parameters: "service remove"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveService"

[UninstallDelete]
; Files the program created itself (e.g. Python caches); then the folder, so nothing is left behind.
Type: filesandordirs; Name: "{app}\_internal"
Type: dirifempty; Name: "{app}"

[Code]
procedure StopRunningCopies();
var
  Code: Integer;
begin
  { An upgrade replaces files in use: stop the service and every tray icon / settings window. }
  Exec(ExpandConstant('{sys}\net.exe'), 'stop UPSGuard', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM upsguardw.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopRunningCopies();
  Result := '';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Exe: String;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := CustomMessage('InstallingService');
    Exe := ExpandConstant('{app}\upsguard.exe');
    if not Exec(Exe, 'service install', '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
      SuppressibleMsgBox(FmtMessage(CustomMessage('ServiceFailed'), [IntToStr(Code), Exe]),
        mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
    if MsgBox(CustomMessage('RemoveData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{commonappdata}\UPSGuard'), True, True, True);
end;
