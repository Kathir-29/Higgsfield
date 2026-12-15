; Inno Setup script for the Windows installer. The workflow builds it after packaging/build.sh:
;   ISCC.exe /DVersion=0.1.1 packaging\windows.iss      (writes Open-Higgsfield-windows-setup.exe next to the repository root)
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppName=Open Higgsfield
AppVersion={#Version}
AppPublisher=Synvia
DefaultDirName={localappdata}\Programs\Open Higgsfield
DefaultGroupName=Open Higgsfield
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\Open Higgsfield.exe
OutputDir=..
OutputBaseFilename=Open-Higgsfield-windows-setup
Compression=lzma2
SolidCompression=yes

[Tasks]
Name: "desktopicon"; Description: "Add a shortcut to the desktop"; Flags: unchecked

[Files]
Source: "..\dist\Open Higgsfield\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Open Higgsfield"; Filename: "{app}\Open Higgsfield.exe"
Name: "{autodesktop}\Open Higgsfield"; Filename: "{app}\Open Higgsfield.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Open Higgsfield.exe"; Description: "Open Open Higgsfield"; Flags: nowait postinstall skipifsilent
