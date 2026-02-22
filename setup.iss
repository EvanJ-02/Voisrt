; Inno Setup Script for Voisrt
; Generated for Voisrt V2.4.4

#define MyAppName "Voisrt"
#define MyAppVersion "2.4.4"
#define MyAppPublisher "EvanJ-02"
#define MyAppURL "https://github.com/yourusername/voisrt"
#define MyAppExeName "Voisrt.exe"

[Setup]
; NOTE: The value of AppId uniquely identifies this application.
; Do not use the same AppId value in installers for other applications.
; (To generate a new GUID, click Tools | Generate GUID inside the IDE.)
AppId={{A1B2C3D4-E5F6-7890-1234-567890ABCDEF}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Uncomment the following line to run in non administrative install mode (install for current user only.)
;PrivilegesRequired=lowest
PrivilegesRequired=admin
OutputBaseFilename=Voisrt_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
SetupIconFile=icon-square.ico
WizardSmallImageFile=setup-small-image.bmp
; Optional: show language selection dialog
; ShowLanguageDialog=yes

; Remove the following line if you want to allow installation on non-Windows x64 systems
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64

; Specify the output directory for the installer
OutputDir=installer

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
; Add other languages if needed

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1

[Files]
; Main executable and runtime files
Source: "dist\Voisrt\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Application icon
Source: "icon-square.ico"; DestDir: "{app}"; Flags: ignoreversion
; NOTE: Don't use "Flags: ignoreversion" on any shared system files

; Optional: separate FFmpeg and models if they are not already included in the dist folder
; Source: "dist\Voisrt\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion
; Source: "dist\Voisrt\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion
; Source: "dist\Voisrt\models\*"; DestDir: "{app}\models"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\icon-square.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; IconFilename: "{app}\icon-square.ico"
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
var
  StatusLabel: TNewStaticText;

procedure InitializeWizard;
begin
  StatusLabel := TNewStaticText.Create(WizardForm);
  StatusLabel.Parent := WizardForm.InstallingPage;
  StatusLabel.Left := ScaleX(20);
  StatusLabel.Top := WizardForm.ProgressGauge.Top + ScaleY(40);
  StatusLabel.Width := WizardForm.ClientWidth - ScaleX(40);
  StatusLabel.Height := ScaleY(40);
  StatusLabel.Caption := 'Preparing installation...';
  StatusLabel.Visible := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    StatusLabel.Caption := 'Unzipping the whisper model file, please wait... This may take a few minutes.';
    StatusLabel.Update;
  end;
end;
