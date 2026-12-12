#define VersionHandle = FileOpen(SourcePath + "\..\VERSION.txt")
#if VersionHandle == 0
  #error VERSION.txt could not be opened
#endif
#define AppBuildVersion = FileRead(VersionHandle)
#expr FileClose(VersionHandle)

; Default: Full. ISCC /DLiteBuild=1 selects the framework-dependent package.
#ifdef LiteBuild
  #define Flavor "Lite"
  #define StageFolder "stage-lite"
  #define AppIdentity "AudiConnect.Desktop.Lite"
  #define AppDisplayName "AudiConnect Lite"
  #define InstallFolder "AudiConnect Lite"
#else
  #define Flavor "Full"
  #define StageFolder "stage-full"
  #define AppIdentity "AudiConnect.Desktop"
  #define AppDisplayName "AudiConnect"
  #define InstallFolder "AudiConnect"
#endif

[Setup]
AppId={#AppIdentity}
AppName={#AppDisplayName}
AppVersion={#AppBuildVersion}
AppVerName={#AppDisplayName} V{#AppBuildVersion}
VersionInfoVersion={#AppBuildVersion}.0
VersionInfoProductVersion={#AppBuildVersion}.0
VersionInfoProductTextVersion={#AppBuildVersion}
DefaultDirName={localappdata}\Programs\{#InstallFolder}
DefaultGroupName={#AppDisplayName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=AudiConnect_V{#AppBuildVersion}_{#Flavor}_Setup
SetupIconFile=..\AudiConnect.Launcher\AudiConnect.ico
UninstallDisplayIcon={app}\AudiConnect.exe
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=1
WizardStyle=modern
AppMutex=Local\AudiConnect.Launcher.Instance.v1
CloseApplications=no
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "{#StageFolder}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "\Web\appsettings.json"
Source: "{#StageFolder}\Web\appsettings.json"; DestDir: "{app}\Web"; Flags: onlyifdoesntexist uninsneveruninstall
[Icons]
Name: "{group}\{#AppDisplayName}"; Filename: "{app}\AudiConnect.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppDisplayName}"; Filename: "{app}\AudiConnect.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\AudiConnect.exe"; Description: "Launch AudiConnect"; WorkingDir: "{app}"; Flags: postinstall skipifsilent unchecked

#ifdef LiteBuild
[Code]
// Check the actual files under a registered x64 .NET installation.
// Only stable .NET 8 releases are accepted; SDK alone is not sufficient.
function HasFramework8(const DotnetRoot, FrameworkName, MainFile: String): Boolean;
var
  FrameworkPath, VersionName: String;
  FindRec: TFindRec;
begin
  Result := False;
  FrameworkPath := AddBackslash(DotnetRoot) + 'shared\' + FrameworkName + '\';
  if FindFirst(FrameworkPath + '8.0.*', FindRec) then
  begin
    try
      repeat
        VersionName := FindRec.Name;
        if (Copy(VersionName, 1, 4) = '8.0.') and
           (StrToIntDef(Copy(VersionName, 5, Length(VersionName)), -1) >= 0) and
           FileExists(FrameworkPath + VersionName + '\' + MainFile) then
        begin
          Result := True;
          Break;
        end;
      until not FindNext(FindRec);
    finally
      FindClose(FindRec);
    end;
  end;
end;

function HasRequiredRuntimes(const DotnetRoot: String): Boolean;
begin
  Result := (DotnetRoot <> '') and
    FileExists(AddBackslash(DotnetRoot) + 'dotnet.exe') and
    HasFramework8(DotnetRoot, 'Microsoft.NETCore.App', 'coreclr.dll') and
    HasFramework8(DotnetRoot, 'Microsoft.WindowsDesktop.App', 'System.Windows.Forms.dll') and
    HasFramework8(DotnetRoot, 'Microsoft.AspNetCore.App', 'Microsoft.AspNetCore.dll');
end;

function InitializeSetup(): Boolean;
var
  DotnetRoot: String;
  ErrorCode: Integer;
begin
  Result := False;
  DotnetRoot := '';
  if RegQueryStringValue(HKLM64, 'SOFTWARE\dotnet\Setup\InstalledVersions\x64', 'InstallLocation', DotnetRoot) then
    Result := HasRequiredRuntimes(DotnetRoot);
  if not Result then
    if RegQueryStringValue(HKLM32, 'SOFTWARE\dotnet\Setup\InstalledVersions\x64', 'InstallLocation', DotnetRoot) then
      Result := HasRequiredRuntimes(DotnetRoot);
  if not Result then
    Result := HasRequiredRuntimes(ExpandConstant('{pf64}\dotnet'));
  if Result then Exit;
  Log('Lite setup stopped: required x64 .NET 8 shared frameworks were not found.');
  if not WizardSilent then
    if MsgBox('AudiConnect Lite requires the x64 .NET 8 Desktop Runtime and ASP.NET Core Runtime.' + #13#10 +
              'Install both runtimes and run this installer again, or use the Full installer.' + #13#10 + #13#10 +
              'Open the official Microsoft download page?', mbInformation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://dotnet.microsoft.com/download/dotnet/8.0', '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode);
end;
#endif
