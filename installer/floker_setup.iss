; РЎРєСЂРёРїС‚ Inno Setup 6 РґР»СЏ РёРіСЂС‹ Floker.
; РЎРѕР±РёСЂР°РµС‚ РїРѕР»РЅРѕС†РµРЅРЅС‹Р№ РјР°СЃС‚РµСЂ СѓСЃС‚Р°РЅРѕРІРєРё FlokerSetup_1.5.0.exe:
;  - СЂСѓСЃСЃРєРёР№ Рё Р°РЅРіР»РёР№СЃРєРёР№ РёРЅС‚РµСЂС„РµР№СЃ (РїРѕ СѓРјРѕР»С‡Р°РЅРёСЋ СЂСѓСЃСЃРєРёР№);
;  - СѓСЃС‚Р°РЅРѕРІРєР° РїРѕ СѓРјРѕР»С‡Р°РЅРёСЋ РІ РїР°РїРєСѓ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ Р±РµР· Р·Р°РїСЂРѕСЃР° UAC (%LOCALAPPDATA%\Programs\Floker),
;    СЃ РІРѕР·РјРѕР¶РЅРѕСЃС‚СЊСЋ РІС‹Р±СЂР°С‚СЊ В«РґР»СЏ РІСЃРµС… РїРѕР»СЊР·РѕРІР°С‚РµР»РµР№В» (Program Files) вЂ” СЃРѕС…СЂР°РЅРµРЅРёСЏ Рё Р·РІСѓРє РІСЃС‘ СЂР°РІРЅРѕ РїРёС€СѓС‚СЃСЏ РІ РїСЂРѕС„РёР»СЊ;
;  - СЏСЂР»С‹РєРё СЃ С„РёСЂРјРµРЅРЅРѕР№ РёРєРѕРЅРєРѕР№ РЅР° СЂР°Р±РѕС‡РµРј СЃС‚РѕР»Рµ Рё РІ РјРµРЅСЋ В«РџСѓСЃРєВ»;
;  - Р·Р°РїРёСЃСЊ РІ СЃРёСЃС‚РµРјРЅС‹Р№ СЃРїРёСЃРѕРє В«РЈСЃС‚Р°РЅРѕРІРєР° Рё СѓРґР°Р»РµРЅРёРµ РїСЂРѕРіСЂР°РјРјВ» СЃ РєРѕСЂСЂРµРєС‚РЅС‹Рј РґРµРёРЅСЃС‚Р°Р»Р»СЏС‚РѕСЂРѕРј;
;  - Restart Manager РєРѕСЂСЂРµРєС‚РЅРѕ Р·Р°РєСЂС‹РІР°РµС‚ Р·Р°РїСѓС‰РµРЅРЅСѓСЋ РєРѕРїРёСЋ РёРіСЂС‹ РїСЂРё РѕР±РЅРѕРІР»РµРЅРёРё РёР»Рё СѓРґР°Р»РµРЅРёРё (С‡РµСЂРµР· WM_CLOSE, Р±РµР· Р¶С‘СЃС‚РєРѕРіРѕ СЃРЅСЏС‚РёСЏ);
;  - Р°РІС‚РѕР·Р°РїСѓСЃРє РёРіСЂС‹ РїРѕСЃР»Рµ СѓСЃС‚Р°РЅРѕРІРєРё РѕС‚ РёРјРµРЅРё РѕР±С‹С‡РЅРѕРіРѕ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ.

#define MyAppName "Floker"
#define MyAppVersion "1.5.0"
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
VersionInfoDescription=РЈСЃС‚Р°РЅРѕРІС‰РёРє РёРіСЂС‹ Floker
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
Name: "{group}\Floker вЂ” РРіСЂР°С‚СЊ"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,Floker}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Floker"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,Floker}"; Flags: nowait postinstall skipifsilent runasoriginaluser


