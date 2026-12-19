; Installateur Windows. Lancé par packaging/build.py, qui donne Version, Source et Icon.
; Installation pour l'utilisateur seul : pas de droits d'administrateur.
[Setup]
AppId={{6D0B7C0E-6C0B-4E0C-9D8C-7A5C3E1F2B10}
AppName=PoE2 Companion
AppVersion={#Version}
DefaultDirName={autopf}\PoE2 Companion
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputBaseFilename=PoE2-Companion-Setup-{#Version}
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\PoE2 Companion.exe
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

; Une mise à jour repart d'un dossier propre. Les personnages sont ailleurs, dans %LOCALAPPDATA%\PoE2 Companion
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\PoE2 Companion"; Filename: "{app}\PoE2 Companion.exe"
Name: "{autodesktop}\PoE2 Companion"; Filename: "{app}\PoE2 Companion.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\PoE2 Companion.exe"; Description: "{cm:LaunchProgram,PoE2 Companion}"; Flags: nowait postinstall skipifsilent
