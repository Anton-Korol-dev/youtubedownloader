; Script generated for YouTubeLoaderPro installer
#ifndef AppVersion
  #define AppVersion "1.1.3"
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
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"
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
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Run]
Filename: "{app}\YouTubeLoaderPro.exe"; Description: "{cm:LaunchProgram,YouTubeLoaderPro}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\*"

[Code]
function GetUserGeoID(GeoClass: Integer): Integer;
  external 'GetUserGeoID@kernel32.dll stdcall';

function GetUserDefaultLCID: DWORD;
  external 'GetUserDefaultLCID@kernel32.dll stdcall';

function InitializeSetup(): Boolean;
var
  GeoID: Integer;
  LCID: DWORD;
begin
  GeoID := GetUserGeoID(16);
  LCID := GetUserDefaultLCID and $FFFF;
  if (GeoID = 203) or (LCID = $0419) then
  begin
    MsgBox('This software is not available in your region.', mbCriticalError, MB_OK);
    Result := False;
    Exit;
  end;
  Result := True;
end;
