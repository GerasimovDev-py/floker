; Скрипт Inno Setup 6 для игры Floker.
; Собирает полноценный мастер установки FlokerSetup_1.0.0.exe:
;  - русский и английский интерфейс (по умолчанию русский);
;  - установка по умолчанию в папку пользователя без запроса UAC (%LOCALAPPDATA%\Programs\Floker),
;    с возможностью выбрать «для всех пользователей» (Program Files) — сохранения и звук всё равно пишутся в профиль;
;  - ярлыки с фирменной иконкой на рабочем столе и в меню «Пуск»;
;  - запись в системный список «Установка и удаление программ» с корректным деинсталлятором;
;  - Restart Manager корректно закрывает запущенную копию игры при обновлении или удалении (через WM_CLOSE, без жёсткого снятия);
;  - автозапуск игры после установки от имени обычного пользователя.

#define MyAppName "Floker"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Floker"
#define MyAppExeName "Floker.exe"
#define SourceDir "..\dist\Floker"

[Setup]
AppId={{8E41B6A2-3D7C-4F19-A5B8-6C2D9E7F4B31}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://floker.local
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Установщик игры Floker
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
DefaultDirName={autopf}\Floker
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DisableProgramGroupPage=yes
DisableReadyPage=no
OutputDir=..\installer_output
OutputBaseFilename=FlokerSetup_{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
CloseApplicationsFilter=Floker.exe
ChangesAssociations=no
UsePreviousAppDir=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\audio\Cannon_License.txt"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\Floker — Играть"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,Floker}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Floker"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,Floker}"; Flags: nowait postinstall skipifsilent runasoriginaluser
