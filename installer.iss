; Instalador do EV3 Controller (Inno Setup 6). Gerado por: python build.py --instalador
; Instala só para o usuário atual: não pede senha de administrador e o app pode
; gravar ev3-settings.json na própria pasta.

#ifndef AppVersion
  #error Use "python build.py --instalador", que informa a versão
#endif
#define AppName "EV3 Controller"

[Setup]
AppId={{C9FFE5FA-2455-4ABE-A61D-D4E2F3194C1B}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Matheus Braga
AppPublisherURL=https://github.com/matheuskbraga/ev3-controll
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.14393
LicenseFile=LICENSE
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#AppName}.exe
OutputDir=dist
OutputBaseFilename=EV3-Controller-Instalador-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; Atualização: remove os arquivos internos da versão anterior.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\{#AppName}\*"; DestDir: "{app}"; Excludes: "\config.json,\ev3-settings.json"; Flags: ignoreversion recursesubdirs createallsubdirs
; Cópia editável pelo usuário: não é sobrescrita numa atualização.
Source: "dist\{#AppName}\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\ev3-settings.json"

