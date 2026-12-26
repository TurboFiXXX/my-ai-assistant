#define MyAppName "My AI Assistant"
#define MyAppVersion "6.0.0-alpha1"
#define MyAppPublisher "MyAI"
#define MyAppExeName "MyAIAssistant.exe"

[Setup]
AppId={{B1A74F2C-9C3E-4E4C-9C1D-4C4E4C9A4900}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\MyAIAssistant
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release_6_0_0_alpha1
OutputBaseFilename=MyAIAssistant_Setup_6.0.0-alpha1
SetupIconFile=..\assets\alex.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные значки:"; Flags: unchecked

[Files]
Source: "..\dist_6_0_0_alpha1\MyAIAssistant\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\My AI Assistant"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\assets\alex.ico"
Name: "{autodesktop}\My AI Assistant"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\assets\alex.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить My AI Assistant"; Flags: postinstall nowait skipifsilent

[Code]
function GetDataDir(): String;
begin
  Result := ExpandConstant('{userappdata}\MyAIAssistant');
end;

procedure BackupOne(const FileName: String; const BackupDir: String);
var
  SourceFile, TargetFile: String;
begin
  SourceFile := GetDataDir() + '\' + FileName;
  if FileExists(SourceFile) then
  begin
    TargetFile := BackupDir + '\' + FileName + '.' + GetDateTimeString('yyyymmdd-hhnnss', '-', ':') + '.bak';
    FileCopy(SourceFile, TargetFile, False);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  BackupDir: String;
begin
  if CurStep = ssInstall then
  begin
    BackupDir := GetDataDir() + '\Backups';
    if ForceDirectories(BackupDir) then
    begin
      BackupOne('assistant_memory.db', BackupDir);
      BackupOne('voice_settings.json', BackupDir);
      BackupOne('personality_settings.json', BackupDir);
      BackupOne('theme_settings.json', BackupDir);
    end;
  end;
end;


