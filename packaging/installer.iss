; Installateur Windows. Lancé par packaging/build.py, qui donne Version, Source et Icon.
; Installation pour l'utilisateur seul : pas de droits d'administrateur.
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

; Une mise à jour repart d'un dossier propre. Les personnages sont ailleurs, dans %LOCALAPPDATA%\Exulux
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Exulux"; Filename: "{app}\Exulux.exe"
Name: "{autodesktop}\Exulux"; Filename: "{app}\Exulux.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Exulux.exe"; Description: "{cm:LaunchProgram,Exulux}"; Flags: nowait postinstall skipifsilent
