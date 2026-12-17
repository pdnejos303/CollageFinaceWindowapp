; Inno Setup Script for SPVC Smart Receipt Desktop System
; Compile with ISCC.exe (Inno Setup 6+):
;   ISCC.exe /DMyAppVersion=2.0.0 installer\setup.iss
; Normally invoked by installer\build.ps1, which passes the single build version.

#ifndef MyAppVersion
  #define MyAppVersion "2.0.0"
#endif

#define MyAppName "SPVC Smart Receipt"
#define MyAppFullName "SPVC Smart Receipt Desktop System"
#define MyAppPublisher "Suphanburi Vocational College (SPVC)"
#define MyAppCopyright "Copyright (C) 2026 Suphanburi Vocational College (SPVC)"
#define MyAppURL "https://www.spvc.ac.th"
; Must match the executable produced by installer\CollegeFinanceGodApp.spec (APP_NAME)
#define MyAppExeName "SPVC_Smart_Receipt.exe"
; Data folder (%LOCALAPPDATA%\CollegeFinanceGodApp) is kept for backward compatibility
#define MyAppFolderName "CollegeFinanceGodApp"
#define MyAppIdGuid "8E4C9A1B-3F7D-4B2E-9A61-5D2C8E4F1B90"
; Must match the named mutex created in main.py
#define MyAppMutex "SPVC_SmartReceipt_Mutex"
; Must match SetCurrentProcessExplicitAppUserModelID in main.py / ui/icon_manager.py
#define MyAppUserModelID "spvc.collegefinance.godapp.2"
#ifndef DistDir
  #define DistDir "..\dist\SPVC_Smart_Receipt"
#endif

; ---- Optional branding assets (installer\assets). Missing files never break the build ----
#define AssetsDir "assets\"
#define HasAsset(Name) FileExists(SourcePath + AssetsDir + Name)
#define OptFileParam(Param, Name) HasAsset(Name) ? "; " + Param + ": """ + AssetsDir + Name + """" : ""
#define OptBmp(Name) HasAsset(Name) ? "," + AssetsDir + Name : ""

[Setup]
AppId={{{#MyAppIdGuid}}
AppName={#MyAppFullName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppFullName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}
AppMutex={#MyAppMutex}
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppFullName} Setup
VersionInfoProductName={#MyAppFullName}
VersionInfoProductVersion={#MyAppVersion}.0
VersionInfoCopyright={#MyAppCopyright}
MinVersion=10.0
DefaultDirName={autopf}\{#MyAppFolderName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
OutputDir=..
OutputBaseFilename=SPVC_SmartReceipt_Setup_v{#MyAppVersion}
SetupIconFile=..\ui\assets\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppFullName} {#MyAppVersion}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=yes
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#if HasAsset("license_th.txt")
LicenseFile={#AssetsDir}license_th.txt
#elif HasAsset("license_en.txt")
LicenseFile={#AssetsDir}license_en.txt
#endif
#if HasAsset("release_notes_th.txt")
InfoBeforeFile={#AssetsDir}release_notes_th.txt
#elif HasAsset("release_notes_en.txt")
InfoBeforeFile={#AssetsDir}release_notes_en.txt
#endif
#if HasAsset("wizard_large.bmp")
WizardImageFile={#AssetsDir}wizard_large.bmp{#OptBmp("wizard_large_150.bmp")}{#OptBmp("wizard_large_200.bmp")}
#endif
#if HasAsset("wizard_small.bmp")
WizardSmallImageFile={#AssetsDir}wizard_small.bmp{#OptBmp("wizard_small_150.bmp")}{#OptBmp("wizard_small_200.bmp")}
#endif

[Languages]
Name: "thai"; MessagesFile: "compiler:Languages\Thai.isl"{#OptFileParam("LicenseFile", "license_th.txt")}{#OptFileParam("InfoBeforeFile", "release_notes_th.txt")}
Name: "english"; MessagesFile: "compiler:Default.isl"{#OptFileParam("LicenseFile", "license_en.txt")}{#OptFileParam("InfoBeforeFile", "release_notes_en.txt")}

[CustomMessages]
english.DeleteUserDataPrompt=Do you want to delete all application data and database files in %LocalAppData%\CollegeFinanceGodApp?%n%nChoose "No" if you plan to keep your receipts and reinstall or upgrade later.
thai.DeleteUserDataPrompt=คุณต้องการลบข้อมูลการใช้งานและฐานข้อมูลทั้งหมดใน %LocalAppData%\CollegeFinanceGodApp ด้วยหรือไม่?%n%nเลือก "No" (ไม่) หากต้องการเก็บข้อมูลใบเสร็จไว้สำหรับการติดตั้งใหม่หรืออัปเกรดในภายหลัง
english.DowngradeBlocked=A newer version of {#MyAppName} (%1) is already installed.%n%nThis installer is version %2 and will not downgrade it. Uninstall the newer version first if you really want to install this one.
thai.DowngradeBlocked=ติดตั้ง {#MyAppName} เวอร์ชันใหม่กว่า (%1) ไว้แล้ว%n%nตัวติดตั้งนี้เป็นเวอร์ชัน %2 และจะไม่ติดตั้งทับเพื่อลดเวอร์ชัน หากต้องการติดตั้งเวอร์ชันนี้จริง ๆ โปรดถอนการติดตั้งเวอร์ชันใหม่กว่าก่อน

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Thai government-document fonts (used by DOCX/PDF export). Never removed on uninstall.
Source: "..\data\fonts\THSarabunNew.ttf"; DestDir: "{autofonts}"; FontInstall: "TH Sarabun New"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabunNew Bold.ttf"; DestDir: "{autofonts}"; FontInstall: "TH Sarabun New Bold"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabun.ttf"; DestDir: "{autofonts}"; FontInstall: "TH SarabunPSK"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabun Bold.ttf"; DestDir: "{autofonts}"; FontInstall: "TH SarabunPSK Bold"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "{#MyAppUserModelID}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; AppUserModelID: "{#MyAppUserModelID}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#MyAppIdGuid}}_is1';

// Returns the installed version string ('' when not installed), checking per-user and per-machine installs.
function GetInstalledVersion(): String;
var
  Value: String;
begin
  Result := '';
  if RegQueryStringValue(HKCU, UninstallKey, 'DisplayVersion', Value) then
    Result := Value
  else if RegQueryStringValue(HKLM64, UninstallKey, 'DisplayVersion', Value) then
    Result := Value
  else if RegQueryStringValue(HKLM32, UninstallKey, 'DisplayVersion', Value) then
    Result := Value;
end;

function InitializeSetup(): Boolean;
var
  InstalledStr: String;
  InstalledVer, NewVer: Int64;
begin
  Result := True;
  InstalledStr := GetInstalledVersion();
  if (InstalledStr <> '') and StrToVersion(InstalledStr, InstalledVer) and
     StrToVersion('{#MyAppVersion}', NewVer) then
  begin
    if ComparePackedVersion(InstalledVer, NewVer) > 0 then
    begin
      SuppressibleMsgBox(FmtMessage(CustomMessage('DowngradeBlocked'), [InstalledStr, '{#MyAppVersion}']),
        mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  UserDataDir: String;
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
  begin
    UserDataDir := ExpandConstant('{localappdata}\{#MyAppFolderName}');
    if DirExists(UserDataDir) then
    begin
      if MsgBox(CustomMessage('DeleteUserDataPrompt'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(UserDataDir, True, True, True);
      end;
    end;
  end;
end;
