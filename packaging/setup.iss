[Setup]
AppId={{BFB35660-5CAE-4684-A623-CDB214E14ACD}
AppName=SQL Monsters
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\SQL Monsters
DefaultGroupName=SQL Monsters
DisableProgramGroupPage=yes
DisableWelcomePage=no
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=..\payload\resources\app\assets\rosinka.ico
UninstallDisplayIcon={app}\SQL Monsters.exe
OutputDir=..\out
OutputBaseFilename=SQL-Monsters-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Ярлыки"

[Files]
Source: "..\portable\SQL-Monsters-3830926-win-x64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\SQL Monsters"; Filename: "{app}\SQL Monsters.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\SQL Monsters"; Filename: "{app}\SQL Monsters.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\SQL Monsters.exe"; Description: "Запустить SQL Monsters"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
