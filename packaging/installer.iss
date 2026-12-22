; Windows installer. Run by packaging/build.py, which gives Version, Source and Icon.
; Installed for the current user only: no administrator rights needed.
[Setup]
AppId={{B7C4B0D2-3F55-4C1B-9A57-5E0C6C1C7A41}
AppName=Exulux
AppVersion={#Version}
DefaultDirName={autopf}\Exulux
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputBaseFilename=Exulux-Setup-{#Version}
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\Exulux.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

; An update starts from a clean folder. Characters are elsewhere, in %LOCALAPPDATA%\Exulux
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\_next"
Type: filesandordirs; Name: "{app}\_previous"
Type: files; Name: "{app}\_failed"

; Files brought by small updates (app/patch.py), which the installer does not know
[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\_next"
Type: filesandordirs; Name: "{app}\_previous"
Type: files; Name: "{app}\_failed"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Exulux"; Filename: "{app}\Exulux.exe"
Name: "{autodesktop}\Exulux"; Filename: "{app}\Exulux.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Exulux.exe"; Description: "{cm:LaunchProgram,Exulux}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\Exulux.exe"; Flags: nowait; Check: FromExulux

; Exulux updates itself with /SILENT /update=yes (app/release.py): wait for it to close, then open it again
[Code]
function FromExulux: Boolean;
begin
  Result := ExpandConstant('{param:update|no}') = 'yes';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Tries: Integer;
begin
  Tries := 0;
  while FromExulux and CheckForMutexes('ExuluxWindow') and (Tries < 60) do begin
    Sleep(500);
    Tries := Tries + 1;
  end;
  Result := '';
end;
