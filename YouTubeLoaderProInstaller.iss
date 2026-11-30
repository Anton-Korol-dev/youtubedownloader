; Script generated for YouTubeLoaderPro installer
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{B4A1E7D2-9C3F-4E81-9A2B-7F5D6C8E1024}}
AppName=YouTubeLoaderPro
AppVersion={#AppVersion}
DefaultDirName={localappdata}\YouTubeLoaderPro
DefaultGroupName=YouTubeLoaderPro
DisableProgramGroupPage=no
OutputDir=dist\installer
OutputBaseFilename=YouTubeLoaderProInstaller
SetupIconFile=icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "dist\YouTubeLoaderPro\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "install_runtime_deps.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "ensure_dependencies.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements-runtime.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\YouTubeLoaderPro"; Filename: "{app}\YouTubeLoaderPro.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\YouTubeLoaderPro"; Filename: "{app}\YouTubeLoaderPro.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop icon"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\YouTubeLoaderPro.exe"; Description: "Launch YouTubeLoaderPro"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\*"
