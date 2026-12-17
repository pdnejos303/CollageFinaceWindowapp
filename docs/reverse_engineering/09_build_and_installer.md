# บทที่ 9: ระบบ Build, Packaging และ Windows Installer

> 🧭 **นำทางเอกสาร:** [← บทที่ 8: ชุดทดสอบอัตโนมัติ](./08_testing_suite.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 10: เอกสารและไปป์ไลน์รายงาน ปวช./ปวส. →](./10_docs_and_spvc_pipeline.md)

การนำโปรแกรม Python Desktop ไปใช้งานจริงบนเครื่องคอมพิวเตอร์ของเจ้าหน้าที่การเงินในวิทยาลัยฯ ไม่สามารถให้ผู้ใช้มานั่งเปิด Terminal ติดตั้ง Python และรัน `pip install` เองได้ บทนี้จะพาเจาะลึกกระบวนการ **Build → Package → Install** ของโปรเจค `CollegeFinanceGodApp` ตั้งแต่ Batch Launcher สำหรับรันจากซอร์สโค้ด ไปจนถึง One-Command Build Pipeline ด้วย **PyInstaller (`onedir`)** และ **Inno Setup 6**

---

## 9.1 Build Script และ Batch Launchers

### โครงสร้าง Single Source of Truth ของระบบ Build

โปรเจคนี้ยึดหลัก **Single Source of Truth** โดยรวมไฟล์ Build ทั้งหมดไว้ในโฟลเดอร์ `installer/` เพียงที่เดียว เพื่อไม่ให้เลขเวอร์ชันหรือพาธหลุดออกจากกัน:

| ไฟล์ | บทบาทหน้าที่ | หมายเหตุสำคัญ |
| :--- | :--- | :--- |
| `build.ps1` | **Thin Wrapper** ที่รากโปรเจค | ส่งต่ออาร์กิวเมนต์ทั้งหมด (`@args`) ไปยัง `installer\build.ps1` และส่งคืน `$LASTEXITCODE` |
| `installer/build.ps1` | **Build Pipeline หลัก (122 บรรทัด)** | ควบคุม 4 ขั้นตอนตั้งแต่ตรวจ Python, PyInstaller, ไปจนถึง Compile Inno Setup |
| `Start_App.bat` | **Batch Launcher (รันจากซอร์สโค้ด)** | ดับเบิลคลิกเปิดแอปบน Windows โดยไม่ค้างหน้าต่าง Console (ใช้ `pythonw`) |
| `Run_SPVC_Receipt.bat` | **Batch Launcher (ชื่อเดิม/สำรอง)** | เนื้อหาเหมือน `Start_App.bat` ทุกบรรทัด คงไว้เพื่อความเข้ากันได้ย้อนหลัง (Backward Compatibility) |

### การทำงานของ Batch Launchers (`Start_App.bat` / `Run_SPVC_Receipt.bat`)

```bat
@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw main.py
) else (
    python main.py
)
```

**จุดน่าสนใจเชิง Reverse Engineering:**
1. `chcp 65001 >nul` — บังคับให้ Command Prompt ใช้ UTF-8 ป้องกันปัญหาข้อความภาษาไทยเพี้ยนหาก Fallback ไปรัน `python main.py`
2. `cd /d "%~dp0"` — เปลี่ยน Working Directory (รวมถึงเปลี่ยนไดรฟ์ด้วย `/d`) ไปยังโฟลเดอร์ที่ไฟล์ `.bat` ตั้งอยู่ ทำให้ดับเบิลคลิกผ่าน Shortcut จาก Desktop ได้โดยไม่หลุดพาธ
3. `where pythonw` — หากเครื่องมี `pythonw.exe` จะเปิดด้วย `start "" pythonw main.py` เพื่อให้หน้าต่างดำ (CMD) ปิดตัวลงทันทีและเหลือเฉพาะหน้าต่าง GUI (ซึ่งสอดคล้องกับการที่ `main.py` ติดตั้ง `DummyStream` ไว้รองรับกรณี `sys.stdout` / `sys.stderr` เป็น `None` ในโหมดไม่มี Console)

### ไปป์ไลน์การ Build แบบคำสั่งเดียว (`installer/build.ps1`)

```mermaid
flowchart LR
    A["build.ps1 หรือ installer/build.ps1\n(-Version X.Y.Z, -InstallDeps, -SkipInstaller)"] --> B["ขั้น 1: ตรวจ Regex เวอร์ชัน\nและหา python ใน PATH"]
    B --> C["ขั้น 2: ตรวจ/ติดตั้ง\nrequirements.txt & PyInstaller"]
    C --> D["ขั้น 3: ลบ build/ & dist/\nตั้งค่า env:SPVC_VERSION\nรัน PyInstaller (onedir)"]
    D --> E{"เลือก -SkipInstaller\nหรือไม่มี ISCC.exe?"}
    E -- "ใช่" --> F["จบงาน: ได้โฟลเดอร์แอป\ndist/SPVC_Smart_Receipt/"]
    E -- "ไม่ใช่" --> G["ขั้น 4: รัน ISCC.exe\n/DMyAppVersion=X.Y.Z\ninstaller/setup.iss"]
    G --> H["ได้ตัวติดตั้ง Windows\ndist/installer/SPVC_SmartReceipt_Setup_vX.Y.Z.exe"]
```

พารามิเตอร์ที่รองรับใน `installer/build.ps1`:
- `-Version "2.0.0"` — กำหนดเลขเวอร์ชันรูปแบบ `X.Y.Z` (ตรวจด้วย Regex `^\d+\.\d+\.\d+$`) ค่านี้ถูกส่งต่อไป **2 ทางพร้อมกัน**:
  1. ผ่านตัวแปรสภาพแวดล้อม `$env:SPVC_VERSION` ให้ `CollegeFinanceGodApp.spec` นำไปเรนเดอร์ลง Win32 Version Resource ของ `.exe`
  2. ผ่านแฟล็ก `/DMyAppVersion=$Version` ให้ Inno Setup ใช้ตั้งชื่อไฟล์ติดตั้ง, เลขเวอร์ชันใน Add/Remove Programs และเช็ค Downgrade
- `-InstallDeps` — สั่ง `python -m pip install -r requirements.txt` ก่อน Build
- `-SkipInstaller` — ข้ามขั้น Inno Setup เพื่อสร้างเฉพาะโฟลเดอร์แอป `dist\SPVC_Smart_Receipt\`
- **การค้นหา `ISCC.exe` อัตโนมัติ**: สคริปต์ไล่หา `ISCC.exe` จาก `PATH`, `%LOCALAPPDATA%\Programs\Inno Setup 6\`, `Program Files (x86)` และ `Program Files` หากไม่พบจะไม่ Error แต่แสดงคำแนะนำ `winget install JRSoftware.InnoSetup` และคืน exit code `0` โดยที่โฟลเดอร์ `dist\SPVC_Smart_Receipt\` พร้อมใช้งานแบบพกพาแล้ว

---

## 9.2 PyInstaller Configuration (`CollegeFinanceGodApp.spec` & `version_info.txt`)

### ทำไมเลือกโหมด `onedir` แทน `onefile`?

ใน `installer/CollegeFinanceGodApp.spec` มีการตั้งค่า `EXE(..., exclude_binaries=True)` คู่กับ `COLLECT(...)` ซึ่งเป็นโหมด **`onedir`** (สร้างโฟลเดอร์ `dist/SPVC_Smart_Receipt/` ที่มี `SPVC_Smart_Receipt.exe` และ `_internal/`):

| เกณฑ์เปรียบเทียบ | `onedir` (ที่โปรเจคนี้เลือกใช้) | `onefile` |
| :--- | :--- | :--- |
| **ความเร็วตอนเปิดโปรแกรม** | เปิดทันที (ไม่ต้องแตกไฟล์ลง `%TEMP%`) | ช้ากว่ามาก (ต้องแตก Pillow, CustomTkinter, fpdf2 ทุกครั้ง) |
| **ปัญหา Antivirus False Positive** | ต่ำกว่ามาก | สูง (พฤติกรรมแตก `.exe`/`.dll` ลง `%TEMP%` มักถูกบล็อก) |
| **การใช้คู่กับ Inno Setup** | เหมาะสมที่สุด เพราะ Inno Setup บีบอัดทั้งโฟลเดอร์ด้วย `LZMA2 SolidCompression` ให้อยู่แล้ว | บีบอัดซ้ำซ้อนและแตกไฟล์ซ้ำตอนรัน |
| **โหมด Portable** | แค่วางไฟล์เปล่า `portable.flag` ไว้ข้าง `.exe` ได้เลย | จัดการพาธฐานข้อมูลข้าง `.exe` ซับซ้อนกว่า |

### การ Bundle Assets, Fonts และตราครุฑ (`datas`)

PyInstaller ไม่สามารถเดาไฟล์ที่ไม่ใช่โค้ด Python ได้เอง จึงต้องระบุในรายการ `datas` ของ `Analysis(...)`:

```python
datas=[
    (_p('ui', 'assets'), 'ui/assets'),
    (_p('data', 'fonts'), 'data/fonts'),
    (_p('data', 'garuda_emblem.png'), 'data'),
],
```

- `ui/assets` → ไอคอนแอป (`app_icon.ico`, `app_icon.png`) และไอคอนเวกเตอร์ PNG ของ Sidebar/Badge
- `data/fonts` → ฟอนต์ราชการไทย (`THSarabunNew.ttf`, `THSarabunNew Bold.ttf`, `THSarabun.ttf`, `THSarabun Bold.ttf`) ที่ `PdfReceiptExporter` และ `ReceiptImageExporter` ต้องโหลดใช้เรนเดอร์ภาษาไทย
- `data/garuda_emblem.png` → ตราครุฑสำหรับหัวใบเสร็จราชการ (เมื่อรันแบบ Frozen แอปจะเข้าถึงผ่าน `sys._MEIPASS` ตามที่อธิบายใน [บทที่ 1](./01_architecture_overview.md))

### รายการ `hiddenimports` และการตั้งค่า Executable

```python
hiddenimports=[
    'openpyxl',
    'docx',
    'fpdf',
    'customtkinter',
    'PIL',
    'PIL._tkinter_finder',
    'sqlite3',
    'psycopg2',
],
```

- **`PIL._tkinter_finder`**: สำคัญมากสำหรับแอป Tkinter/CustomTkinter ที่ใช้ `ImageTk.PhotoImage` (เช่น ใน `ReceiptGalleryView` และ `IconManager`) หากไม่ใส่ PyInstaller มักจะมองไม่เห็น dynamic import นี้และเกิด `ModuleNotFoundError` ตอนรัน `.exe`
- **`console=False`**: ปิดหน้าต่าง Command Prompt ตอนเปิด `.exe` (Windowed GUI mode)
- **`upx=True`**: เปิดใช้ UPX compression หากเครื่องที่ Build มี UPX ติดตั้งอยู่
- **`icon=_p('ui', 'assets', 'app_icon.ico')`**: ฝังไอคอนลงในตัวไฟล์ `SPVC_Smart_Receipt.exe`

### กลไกสร้าง Win32 Version Resource แบบไดนามิก (`_render_version_file`)

แทนที่จะต้องคอยแก้เลขเวอร์ชันหลายจุด `installer/version_info.txt` ถูกออกแบบให้เป็น **Template** ที่มีตัวแปร `@VERSION@` และ `@VERSION_TUPLE@`:

1. `CollegeFinanceGodApp.spec` อ่านค่า `os.environ.get('SPVC_VERSION', '2.0.0')`
2. แปลง `"2.0.0"` เป็น `tuple_str = "2, 0, 0, 0"`
3. แทนที่ `@VERSION_TUPLE@` ใน `filevers`/`prodvers` และ `@VERSION@` ใน `FileVersion`/`ProductVersion` แล้วเขียนเป็นไฟล์ชั่วคราว `build/version_info_rendered.txt` ส่งให้พารามิเตอร์ `version=` ของ `EXE(...)`
4. ผลลัพธ์คือเมื่อคลิกขวา `SPVC_Smart_Receipt.exe` → Properties → Details จะเห็น `CompanyName: Suphanburi Vocational College (SPVC)`, `ProductName: SPVC Smart Receipt Desktop System` และเลขเวอร์ชันตรงกับตัวติดตั้ง 100%

---

## 9.3 Inno Setup Installer (`installer/setup.iss` & `installer/assets/`)

ไฟล์ `installer/setup.iss` (169 บรรทัด) เป็นสคริปต์สร้างตัวติดตั้ง Windows ระดับ Production ที่จัดการรายละเอียดสำคัญของระบบปฏิบัติการ Windows ไว้อย่างครบถ้วน

### ตารางสรุปการตั้งค่าสำคัญใน `[Setup]`

| Directive | ค่าที่ตั้ง | ความหมายและเหตุผลเชิงวิศวกรรม |
| :--- | :--- | :--- |
| `AppId` | `{{8E4C9A1B-3F7D-4B2E-9A61-5D2C8E4F1B90}` | GUID เฉพาะของแอป ใช้ระบุตัวตนใน Windows Registry สำหรับการอัปเกรดทับเวอร์ชันเดิมและตรวจ Downgrade |
| `AppMutex` | `SPVC_SmartReceipt_Mutex` | **ต้องตรงกับ Mutex ใน `main.py`** — ทำให้ตัวติดตั้งรู้ว่าโปรแกรมกำลังเปิดอยู่และแจ้งให้ปิดก่อนอัปเกรดหรือ Uninstall |
| `MyAppUserModelID` | `spvc.collegefinance.godapp.2` | **ต้องตรงกับ `SetCurrentProcessExplicitAppUserModelID` ใน `main.py`/`ui/icon_manager.py`** — เพื่อให้ไอคอนบน Windows Taskbar จับกลุ่มถูกต้องกับ Shortcut |
| `PrivilegesRequired` | `lowest` (`OverridesAllowed=dialog commandline`) | ติดตั้งได้โดยไม่ต้องขอสิทธิ์ Admin (Per-User) แต่ยังอนุญาตให้กดเลือกติดตั้งทั้งเครื่อง (All Users) ได้หากต้องการ |
| `MinVersion` / `ArchitecturesAllowed` | `10.0` / `x64compatible` | รองรับ Windows 10/11 แบบ 64-bit |
| `Compression` | `lzma2` + `SolidCompression=yes` | บีบอัดขนาดไฟล์ตัวติดตั้งให้เล็กที่สุด |
| `CloseApplications` | `yes` (`RestartApplications=no`) | ใช้ Windows Restart Manager ช่วยปิดแอปที่ค้างอยู่ก่อนเขียนทับไฟล์ |

### ระบบ 2 ภาษา (ไทย / อังกฤษ) และ Optional Branding Assets

```ini
[Languages]
Name: "thai"; MessagesFile: "compiler:Languages\Thai.isl" ...
Name: "english"; MessagesFile: "compiler:Default.isl" ...
```

- ตั้งค่า `LanguageDetectionMethod=uilanguage` และ `ShowLanguageDialog=yes` เพื่อให้เลือกภาษาไทยหรืออังกฤษได้ตั้งแต่หน้าแรก
- ใช้ Preprocessor Macros (`HasAsset`, `OptFileParam`, `OptBmp`) ตรวจสอบไฟล์ใน `installer/assets/` ก่อนคอมไพล์ ทำให้ **ถ้าลบหรือขาดไฟล์ภาพ/License ก็ยังไม่ทำให้ Build พัง**:
  - `license_th.txt` / `license_en.txt` → แสดงข้อตกลงการใช้งานตามภาษาที่เลือก
  - `release_notes_th.txt` / `release_notes_en.txt` → แสดงบันทึกการเปลี่ยนแปลงก่อนติดตั้ง (`InfoBeforeFile`)
  - `wizard_large*.bmp` (164×314, 246×470, 328×628) และ `wizard_small*.bmp` (55×55, 83×83, 110×110) → ภาพแบรนด์เนอร์ 3 ระดับ DPI (100%, 150%, 200%) ที่สร้างแบบ Programmatic ด้วยสคริปต์ `installer/assets/make_wizard_images.py` (ใช้ Pillow 2x/4x supersampling + โทนสี `AppTheme` และฟอนต์ `THSarabunNew`)

### การติดตั้งฟอนต์ TH Sarabun ลงระบบ (`[Files]`)

```ini
Source: "..\data\fonts\THSarabunNew.ttf"; DestDir: "{autofonts}"; FontInstall: "TH Sarabun New"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabunNew Bold.ttf"; DestDir: "{autofonts}"; FontInstall: "TH Sarabun New Bold"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabun.ttf"; DestDir: "{autofonts}"; FontInstall: "TH SarabunPSK"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\data\fonts\THSarabun Bold.ttf"; DestDir: "{autofonts}"; FontInstall: "TH SarabunPSK Bold"; Flags: onlyifdoesntexist uninsneveruninstall
```

- ใช้ `{autofonts}` เพื่อให้รองรับทั้งโหมดติดตั้งแบบ Per-User (`%LOCALAPPDATA%\Microsoft\Windows\Fonts`) และ All-Users (`C:\Windows\Fonts`)
- ใส่แฟล็ก `onlyifdoesntexist` (ไม่ทับฟอนต์ที่มีอยู่แล้ว) และ **`uninsneveruninstall`** (ห้ามลบฟอนต์ออกตอน Uninstall เพราะโปรแกรมอื่นเช่น Microsoft Word บนเครื่องอาจใช้งานฟอนต์ราชการเหล่านี้อยู่)
- จำเป็นสำหรับการเปิดไฟล์ `.docx` ที่ส่งออกจาก `DocxReceiptExporter` ให้แสดงผลภาษาไทยตรงตามต้นฉบับใน Microsoft Word

### Pascal Script ใน `[Code]`: ป้องกัน Downgrade และปกป้องข้อมูลผู้ใช้ตอน Uninstall

ส่วน `[Code]` ของ `setup.iss` เขียนตรรกะป้องกันอุบัติเหตุ 2 เรื่องสำคัญไว้:

1. **ป้องกันการติดตั้งเวอร์ชันเก่าทับเวอร์ชันใหม่ (`InitializeSetup`)**:
   - ฟังก์ชัน `GetInstalledVersion()` ค้นหาค่า `DisplayVersion` จาก Registry Uninstall Key (`Software\Microsoft\Windows\CurrentVersion\Uninstall\{8E4C9A1B-...}_is1`) ครบทั้ง 3 Hive: `HKCU`, `HKLM64`, `HKLM32`
   - แปลงสตริงเวอร์ชันเป็นตัวเลข 64-bit ด้วย `StrToVersion()` แล้วเปรียบเทียบด้วย `ComparePackedVersion(InstalledVer, NewVer) > 0`
   - หากเครื่องมีเวอร์ชันใหม่กว่าติดตั้งอยู่แล้ว จะแสดงกล่องแจ้งเตือน `DowngradeBlocked` (ไทย/อังกฤษ) และคืนค่า `Result := False` เพื่อยกเลิกการติดตั้งทันที ป้องกันปัญหา Schema ของฐานข้อมูลพังจากการถอยเวอร์ชัน

2. **การจัดการข้อมูล `%LOCALAPPDATA%\CollegeFinanceGodApp` ตอน Uninstall (`CurUninstallStepChanged`)**:
   - ทำงานในจังหวะ `usPostUninstall` เฉพาะเมื่อไม่ได้รันแบบเงียบ (`not UninstallSilent`)
   - ตรวจสอบว่าโฟลเดอร์ `{localappdata}\CollegeFinanceGodApp` (ที่เก็บ `college_finance.db`, `config.json`, `backups/`, `evidence/`) มีอยู่จริงหรือไม่
   - แสดงกล่องยืนยัน 2 ภาษา (`DeleteUserDataPrompt`) โดยตั้ง **`MB_DEFBUTTON2`** (ให้ปุ่ม **"No / ไม่"** เป็นค่าเริ่มต้น!) เพื่อป้องกันผู้ใช้เผลอกด Enter รัว ๆ แล้วฐานข้อมูลใบเสร็จหายทั้งหมด จะลบด้วย `DelTree(UserDataDir, True, True, True)` ก็ต่อเมื่อผู้ใช้จงใจกด `IDYES` เท่านั้น

> 💡 **ข้อควรรู้เมื่อจะแก้โค้ด / Reverse Engineering Notes**
> - **3 ค่าที่ต้องตรงกันเสมอระหว่าง Python กับ Inno Setup**:
>   1. `APP_NAME` ใน `CollegeFinanceGodApp.spec` (`SPVC_Smart_Receipt`) ↔ `MyAppExeName` และ `DistDir` ใน `setup.iss`
>   2. Named Mutex `SPVC_SmartReceipt_Mutex` ใน `main.py` ↔ `MyAppMutex` ใน `setup.iss`
>   3. AppUserModelID `spvc.collegefinance.godapp.2` ใน `main.py` / `ui/icon_manager.py` ↔ `MyAppUserModelID` ใน `setup.iss`
> - **สังเกต `make_wizard_images.py` บรรทัด 281**: ข้อความ `"VERSION 2.0.0"` บนแบนเนอร์ `.bmp` ถูก Hardcode ไว้ในสคริปต์สร้างภาพ หากเปลี่ยนเวอร์ชันหลักเป็น `2.1.0` หรือ `3.0.0` ต้องแก้ไขในสคริปต์นี้แล้วรัน `python installer/assets/make_wizard_images.py` ใหม่ด้วย
> - **อย่าใส่ `psycopg2` หรือ Library ใหม่โดยลืมเช็ค `.spec`**: หากเพิ่มโมดูลที่โหลดแบบ dynamic ในอนาคต ต้องเพิ่มลงใน `hiddenimports` ของ `CollegeFinanceGodApp.spec` และทดสอบเปิด `.exe` จริงทุกครั้ง

---

> 🧭 **นำทางเอกสาร:** [← บทที่ 8: ชุดทดสอบอัตโนมัติ](./08_testing_suite.md) | [🏠 สารบัญหลัก](./README.md) | [บทที่ 10: เอกสารและไปป์ไลน์รายงาน ปวช./ปวส. →](./10_docs_and_spvc_pipeline.md)
