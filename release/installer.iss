; Vuno Çeviri — Inno Setup kurulum betiği
; Sessiz oto-güncelleme uyumludur: Setup.exe /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS
;
; Kullanım:
;   1) PyInstaller ile derle:  pyinstaller --noconfirm --windowed --name VunoCeviri main.py
;      (çıktı: dist\VunoCeviri\VunoCeviri.exe)
;   2) Inno Setup Compiler ile bu dosyayı derle (F9).
;   3) Çıkan release\Output\VunoCeviri-Setup-<surum>.exe dosyasını R2'ye yükle,
;      aynı sürüm numarasıyla release\version.json'u güncelle.

#define MyAppName "Vuno Çeviri"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#define MyAppPublisher "Vunera"
#define MyAppExeName "VunoCeviri.exe"
; Sabit AppId — sürümler arasında ASLA değiştirmeyin (yoksa güncelleme yeni kurulum sayar).
#define MyAppId "{{8F3C2B1A-7D4E-4A91-9C6B-2E5F1A0D3C74}}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=VunoCeviri-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=yes
RestartApplications=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\assets\app_icon_ceviri.ico

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; PyInstaller (onedir) çıktısının tamamı paketlenir.
Source: "..\dist\VunoCeviri\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; Kısayol bu dosyaya bakar. exe içindeki eski simge önbelleği masaüstünde kalmasın.
Source: "..\assets\app_icon_ceviri.ico"; DestDir: "{app}"; DestName: "vuno_icon.ico"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\vuno_icon.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\vuno_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Uygulamanın çalışırken oluşturduğu dosyalar (config.json, cache/, models/, crash.log) dahil
; kurulum klasörünü TAMAMEN siler. Böylece kaldırma sonrası klasör kalmaz ve
; yeniden kurulumda "Klasör zaten var" uyarısı çıkmaz.
Type: filesandordirs; Name: "{app}"

[Code]
// Kurulum veya kaldırma başında, çalışan uygulamayı (tepsiye gizli olsa bile) zorla kapat.
// Böylece "Kurulum yardımcısı uygulamaları kapatamadı" hatası oluşmaz.
procedure KillRunningApp();
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#MyAppExeName} /T', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function InitializeSetup(): Boolean;
begin
  KillRunningApp();
  Result := True;
end;

function InitializeUninstall(): Boolean;
begin
  KillRunningApp();
  Result := True;
end;

