; Per-user Windows installer. Keyboard navigation is provided by the standard wizard.
[Setup]
AppId=NESTIMS.Nesty
AppName=Nesty
AppVersion=0.5.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=VA2.ico
AppPublisher=NESTIMS
DefaultDirName={localappdata}\Programs\Nesty
DefaultGroupName=Nesty
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=Nesty-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\NESTY.exe
CloseApplications=yes

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\NESTY\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Excludes: "_internal\vosk-model-small-ru-0.22\*"
Source: "dist\NESTY\_internal\vosk-model-small-ru-0.22\*"; DestDir: "{app}\_internal\vosk-model-small-ru-0.22"; Flags: recursesubdirs ignoreversion; Tasks: microphone
Source: "install_voice.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "docs\guide.md"; DestDir: "{app}"; DestName: "Nesty.txt"; Flags: ignoreversion

Source: "lessons\*.json"; DestDir: "{app}\lessons"; Flags: ignoreversion

Source: "CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "ROADMAP.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "docs\*.md"; DestDir: "{app}\docs"; Flags: ignoreversion

[Tasks]
Name: "desktop"; Description: "Создать ярлык на рабочем столе"
Name: "microphone"; Description: "Установить русскую модель Vosk для голосовых команд и субтитров"

[Icons]
Name: "{group}\Nesty"; Filename: "{app}\NESTY.exe"; WorkingDir: "{app}"
Name: "{group}\Практические задания"; Filename: "{app}\lessons"
Name: "{group}\Инструкция"; Filename: "{app}\Nesty.txt"
Name: "{group}\Установить голос Ирина (нужен Python 3.12 и интернет)"; Filename: "{app}\install_voice.cmd"; WorkingDir: "{app}"
Name: "{group}\Установить голос Денис (нужен Python 3.12 и интернет)"; Filename: "{app}\install_voice.cmd"; Parameters: "denis"; WorkingDir: "{app}"
Name: "{autodesktop}\Nesty"; Filename: "{app}\NESTY.exe"; WorkingDir: "{app}"; Tasks: desktop
