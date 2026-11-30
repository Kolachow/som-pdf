; Instalator SoM PDF (Inno Setup 6). Budowany przez build_exe.py, który przekazuje wartości /D…
; (wersja, ścieżki, grafiki kreatora). Ręcznie:  ISCC.exe /DDistDir=…\dist\SoMPDF installer\SoMPDF.iss
;
; Wersja instalowana startuje szybciej od przenośnej: program leży w folderze, więc przy uruchomieniu
; nic nie jest rozpakowywane. Domyślnie instalacja tylko dla bieżącego użytkownika (bez uprawnień
; administratora, %LOCALAPPDATA%\Programs\SoM PDF); w oknie wyboru można zainstalować dla wszystkich.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef AppName
  #define AppName "SoM PDF"
#endif
#ifndef AppId
  #define AppId "SoMPDF"
#endif
#ifndef AppPublisher
  #define AppPublisher "SoM"
#endif
#ifndef AppUserModelID
  #define AppUserModelID "SoM.SoMPDF.1"
#endif
#ifndef DistDir
  #define DistDir "..\dist\SoMPDF"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif
#ifndef OutputName
  #define OutputName "SoMPDF-Setup"
#endif
#ifndef SetupIcon
  #define SetupIcon "..\assets\icon.ico"
#endif
#ifndef AppUrl
  #define AppUrl "https://github.com/Kolachow/som-pdf"
#endif
#ifndef AppCopyright
  #define AppCopyright "© 2026 " + AppName + " – AGPL-3.0-or-later"
#endif

; Sprawdzanie nowszej wersji na początku instalacji działa tylko z kluczami wydań (sekcja [ISSigKeys] w pliku
; /DIssigKeys=…, który build_exe.py tworzy z spinacz/update/trust.py). Bez kluczy instalator nigdzie się nie łączy.
#ifndef UpdateLatestUrl
  #define UpdateLatestUrl AppUrl + "/releases/latest/download/latest.txt"
#endif
; pliki wydania: UpdateFilesUrl + "v1.2.3/" + nazwa pliku
#ifndef UpdateFilesUrl
  #define UpdateFilesUrl AppUrl + "/releases/download/"
#endif
#ifndef TestBuild
  #if UpdateLatestUrl != AppUrl + "/releases/latest/download/latest.txt" || UpdateFilesUrl != AppUrl + "/releases/download/"
    #error Inny adres wydań wolno ustawić tylko w kopii testowej
  #endif
#endif

; Kopia testowa (/DTestBuild, build_exe.py --test-installer): osobny identyfikator i folder, nazwa „… TEST”
; (inne skróty w menu Start, na pulpicie i w „Wyślij do”, inny AppUserModelID – deinstalacja kopii nie odepnie
; prawdziwego programu z paska zadań), język zapisywany w osobnym kluczu ustawień, bez „Otwórz za pomocą” (klucz
; Applications\SoMPDF.exe jest wspólny) i bez uruchamiania programu na końcu – instalator kopii niczego
; z prawdziwej instalacji ani z ustawień programu nie zmienia. Uwaga: zainstalowany program TEST to ten sam
; SoMPDF.exe, który czyta i zapisuje zwykłe ustawienia (HKCU\Software\SoM\SoMPDF) – nie uruchamiać go;
; język z kreatora sprawdza się w HKCU\Software\SoM\SoMPDF-Test.
#ifdef TestBuild
  #ifndef AppGuid
    #define AppGuid "0F7E6B7A-5D1C-4C55-9E21-7A1B2C3D4E5F"
  #endif
  #define AppName AppName + " TEST"
  #define AppUserModelID AppUserModelID + ".Test"
  #define SettingsKey 'Software\' + AppPublisher + '\' + AppId + '-Test'
#else
  #define SettingsKey 'Software\' + AppPublisher + '\' + AppId
#endif

#define AppExe AppId + ".exe"
#ifdef TestBuild
  #define Mutex AppId + "SetupTest"
#else
  #define Mutex AppId + "Setup"
#endif
#define ProgId AppPublisher + "." + AppId + ".Document"
; zapis języka w HKCU użytkownika przy instalacji dla wszystkich ([Code]); test komunikatu o błędzie:
; /DRegExe={sys}\brak.exe
#ifndef RegExe
  #define RegExe "{sys}\reg.exe"
#endif
; stały identyfikator – kolejne wersje aktualizują tę samą instalację (klucz odinstalowania: {GUID}_is1)
#ifndef AppGuid
  #define AppGuid "CD424A57-BF12-4774-9C80-0D62A38AD581"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppComments=Split or Merge PDF
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup
VersionInfoCompany={#AppPublisher}
VersionInfoCopyright={#AppCopyright}
VersionInfoOriginalFileName={#OutputName}.exe
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases
#ifdef SignName
; podpis instalatora i deinstalatora: ISCC /S<nazwa>=<polecenie> /DSignName=<nazwa>
SignTool={#SignName}
SignedUninstaller=yes
#endif
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UsedUserAreasWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern dynamic
#ifdef WizardImages
WizardImageFile={#WizardImages}
WizardSmallImageFile={#WizardSmallImages}
; ciemny motyw Windows („modern dynamic”) ma osobne obrazki – bez nich pokazałby domyślne pudełko Inno
WizardImageFileDynamicDark={#WizardImages}
WizardSmallImageFileDynamicDark={#WizardSmallImages}
WizardImageAlphaFormat=premultiplied
#endif
SetupIconFile={#SetupIcon}
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
OutputDir={#OutputDir}
OutputBaseFilename={#OutputName}
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
; okno wyboru języka zawsze; zaproponowany jest język poprzedniej instalacji, a przy pierwszej – język Windows
ShowLanguageDialog=yes
UsePreviousLanguage=yes
CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes
; blokada drugiego instalatora: [Code] (InitializeSetup) – nie SetupMutex, bo instalator nowszej wersji
; uruchamiany jest przez ten, który ją pobrał i czeka na jej koniec

#ifdef IssigKeys
#include IssigKeys
#endif

; pierwszy = domyślny, gdy języka systemu nie ma na liście (jak w programie: angielski)
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.AppComment=Split or merge PDF files
pl.AppComment=Łączenie i dzielenie plików PDF
de.AppComment=PDFs zusammenführen und teilen
es.AppComment=Combinar y dividir archivos PDF
it.AppComment=Unione e divisione di file PDF
uk.AppComment=Об’єднання й розділення PDF
ru.AppComment=Объединение и разделение PDF

en.GroupExplorer=File Explorer integration:
pl.GroupExplorer=Integracja z Eksploratorem plików:
de.GroupExplorer=Integration in den Datei-Explorer:
es.GroupExplorer=Integración con el Explorador de archivos:
it.GroupExplorer=Integrazione con Esplora file:
uk.GroupExplorer=Інтеграція з Провідником:
ru.GroupExplorer=Интеграция с Проводником:

en.TaskSendTo=Add {#AppName} to the “Send to” menu (handy for merging several files at once)
pl.TaskSendTo=Dodaj {#AppName} do menu „Wyślij do” (wygodne przy łączeniu kilku plików naraz)
de.TaskSendTo={#AppName} zum Menü „Senden an“ hinzufügen (praktisch, um mehrere Dateien auf einmal zusammenzuführen)
es.TaskSendTo=Añadir {#AppName} al menú «Enviar a» (práctico para combinar varios archivos a la vez)
it.TaskSendTo=Aggiungi {#AppName} al menu «Invia a» (comodo per unire più file insieme)
uk.TaskSendTo=Додати {#AppName} до меню «Надіслати» (зручно, щоб об’єднати кілька файлів одразу)
ru.TaskSendTo=Добавить {#AppName} в меню «Отправить» (удобно, чтобы объединить несколько файлов сразу)

en.TaskOpenWith=Show {#AppName} in “Open with” for PDF files and images
pl.TaskOpenWith=Pokazuj {#AppName} w menu „Otwórz za pomocą” dla plików PDF i obrazów
de.TaskOpenWith={#AppName} unter „Öffnen mit“ für PDF-Dateien und Bilder anzeigen
es.TaskOpenWith=Mostrar {#AppName} en «Abrir con» para archivos PDF e imágenes
it.TaskOpenWith=Mostra {#AppName} in «Apri con» per file PDF e immagini
uk.TaskOpenWith=Показувати {#AppName} у меню «Відкрити за допомогою» для файлів PDF і зображень
ru.TaskOpenWith=Показывать {#AppName} в меню «Открыть с помощью» для файлов PDF и изображений

en.LangNotSaved=The program language could not be set for your account. Change it with the language switcher in the program.
pl.LangNotSaved=Nie udało się ustawić języka programu dla Twojego konta. Zmień go przełącznikiem języka w programie.
de.LangNotSaved=Die Programmsprache konnte für Ihr Konto nicht festgelegt werden. Ändern Sie sie mit der Sprachauswahl im Programm.
es.LangNotSaved=No se pudo establecer el idioma del programa para su cuenta. Cámbielo con el selector de idioma del programa.
it.LangNotSaved=Non è stato possibile impostare la lingua del programma per il tuo account. Cambiala con il selettore della lingua nel programma.
uk.LangNotSaved=Не вдалося встановити мову програми для вашого облікового запису. Змініть її перемикачем мови в програмі.
ru.LangNotSaved=Не удалось установить язык программы для вашей учётной записи. Измените его переключателем языка в программе.

en.CheckTitle=Checking for updates
pl.CheckTitle=Sprawdzanie aktualizacji
de.CheckTitle=Suche nach Updates
es.CheckTitle=Buscando actualizaciones
it.CheckTitle=Ricerca aggiornamenti
uk.CheckTitle=Перевірка оновлень
ru.CheckTitle=Проверка обновлений

en.CheckDesc=Setup is checking whether a newer version of {#AppName} is available.
pl.CheckDesc=Instalator sprawdza, czy jest nowsza wersja {#AppName}.
de.CheckDesc=Das Setup prüft, ob eine neuere Version von {#AppName} verfügbar ist.
es.CheckDesc=El instalador comprueba si hay una versión más reciente de {#AppName}.
it.CheckDesc=L’installazione verifica se è disponibile una versione più recente di {#AppName}.
uk.CheckDesc=Інсталятор перевіряє, чи є новіша версія {#AppName}.
ru.CheckDesc=Установщик проверяет, есть ли более новая версия {#AppName}.

en.CheckLabel=Connecting to GitHub…
pl.CheckLabel=Łączenie z GitHub…
de.CheckLabel=Verbindung mit GitHub…
es.CheckLabel=Conectando con GitHub…
it.CheckLabel=Connessione a GitHub…
uk.CheckLabel=З’єднання з GitHub…
ru.CheckLabel=Подключение к GitHub…

en.NewerTitle=Downloading the newer version
pl.NewerTitle=Pobieranie nowszej wersji
de.NewerTitle=Neuere Version wird heruntergeladen
es.NewerTitle=Descargando la versión más reciente
it.NewerTitle=Download della versione più recente
uk.NewerTitle=Завантаження новішої версії
ru.NewerTitle=Загрузка более новой версии

en.NewerDesc=Version %1 is newer than the one in this installer (%2). It will be installed after the download.
pl.NewerDesc=Wersja %1 jest nowsza niż w tym instalatorze (%2). Po pobraniu zostanie zainstalowana.
de.NewerDesc=Version %1 ist neuer als die in diesem Installationsprogramm (%2). Sie wird nach dem Herunterladen installiert.
es.NewerDesc=La versión %1 es más reciente que la de este instalador (%2). Se instalará después de la descarga.
it.NewerDesc=La versione %1 è più recente di quella in questo programma di installazione (%2). Verrà installata dopo il download.
uk.NewerDesc=Версія %1 новіша, ніж у цьому інсталяторі (%2). Після завантаження її буде встановлено.
ru.NewerDesc=Версия %1 новее, чем в этом установщике (%2). После загрузки она будет установлена.

en.NewerBad=The downloaded newer version is not valid. Version %1 from this installer will be installed.
pl.NewerBad=Pobrany plik nowszej wersji jest nieprawidłowy. Zostanie zainstalowana wersja %1 z tego instalatora.
de.NewerBad=Die heruntergeladene neuere Version ist ungültig. Es wird Version %1 aus diesem Installationsprogramm installiert.
es.NewerBad=El archivo descargado de la versión más reciente no es válido. Se instalará la versión %1 de este instalador.
it.NewerBad=Il file scaricato della versione più recente non è valido. Verrà installata la versione %1 di questo programma di installazione.
uk.NewerBad=Завантажений файл новішої версії недійсний. Буде встановлено версію %1 з цього інсталятора.
ru.NewerBad=Загруженный файл более новой версии недействителен. Будет установлена версия %1 из этого установщика.

en.Downgrade=A newer version is already installed: %1. Install the older version %2?
pl.Downgrade=Zainstalowana jest nowsza wersja: %1. Zainstalować starszą wersję %2?
de.Downgrade=Es ist bereits eine neuere Version installiert: %1. Ältere Version %2 installieren?
es.Downgrade=Ya está instalada una versión más reciente: %1. ¿Instalar la versión anterior %2?
it.Downgrade=È già installata una versione più recente: %1. Installare la versione precedente %2?
uk.Downgrade=Уже встановлено новішу версію: %1. Установити старішу версію %2?
ru.Downgrade=Уже установлена более новая версия: %1. Установить более старую версию %2?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "sendto"; Description: "{cm:TaskSendTo}"; GroupDescription: "{cm:GroupExplorer}"
#ifndef TestBuild
Name: "openwith"; Description: "{cm:TaskOpenWith}"; GroupDescription: "{cm:GroupExplorer}"
#endif

[InstallDelete]
; biblioteki poprzedniej wersji – żeby w folderze programu nie zostały nieużywane pliki
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef TestFailInstall
; próba nieudanej instalacji (kopia testowa): przed nią utworzyć folder {app}\zablokowany.bin
Source: "{#SetupIcon}"; DestDir: "{app}"; DestName: "zablokowany.bin"; Flags: ignoreversion
#endif

[INI]
; po tym pliku program poznaje, że jest zainstalowany (a nie przenośny) i w jakim trybie ma się aktualizować
Filename: "{app}\install.ini"; Section: "install"; Key: "mode"; String: "{code:InstallModeName}"

[UninstallDelete]
Type: files; Name: "{app}\install.ini"
Type: files; Name: "{app}\{#AppExe}.old"
Type: filesandordirs; Name: "{app}\_internal.old"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:AppComment}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:AppComment}"; AppUserModelID: "{#AppUserModelID}"; Tasks: desktopicon
Name: "{usersendto}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:AppComment}"; Tasks: sendto

[Registry]
; Język programu = język wybrany w kreatorze (zasady w [Code]):
;  * tylko dla mnie (HKCU): zapis, gdy język nie był jeszcze ustawiony albo w oknie wyboru wskazano inny niż
;    zaproponowany – samo potwierdzenie propozycji nie zmienia języka wybranego wcześniej w programie,
;  * dla wszystkich (HKLM): domyślny język każdego użytkownika, który nie wybrał innego w programie (QSettings
;    czyta HKLM jako ustawienie zapasowe); świadomy wybór w kreatorze trafia też do HKCU osoby, która uruchomiła
;    instalator – zapisuje go [Code] jako ten użytkownik (po UAC z hasłem innego konta HKCU tego procesu należy
;    do administratora, nie do instalującego). Nie dotyczy „Uruchom jako administrator”: wtedy instalator od
;    początku działa na koncie administratora i tam trafia też ten zapis.
Root: HKCU; Subkey: "{#SettingsKey}"; ValueType: string; ValueName: "language"; ValueData: "{language}"; Check: ShouldWriteUserLanguage
Root: HKLM; Subkey: "Software\{#AppPublisher}"; Flags: uninsdeletekeyifempty; Check: IsAdminInstallMode
Root: HKLM; Subkey: "{#SettingsKey}"; ValueType: string; ValueName: "language"; ValueData: "{language}"; Flags: uninsdeletevalue uninsdeletekeyifempty; Check: ShouldWriteMachineLanguage
#ifndef TestBuild
; „Otwórz za pomocą” – bez przejmowania domyślnego programu do plików PDF
Root: HKA; Subkey: "Software\Classes\{#ProgId}"; ValueType: string; ValueName: ""; ValueData: "{#AppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\{#ProgId}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"",0"; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\{#ProgId}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#AppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"",0"; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: openwith
#define Ext(E) \
  'Root: HKA; Subkey: "Software\Classes\.' + E + '\OpenWithProgids"; ValueType: string; ValueName: "' + ProgId + '"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith' + NewLine + \
  'Root: HKA; Subkey: "Software\Classes\Applications\' + AppExe + '\SupportedTypes"; ValueType: string; ValueName: ".' + E + '"; ValueData: ""; Tasks: openwith' + NewLine
#emit Ext("pdf")
#emit Ext("jpg")
#emit Ext("jpeg")
#emit Ext("png")
#emit Ext("bmp")
#emit Ext("gif")
#emit Ext("tif")
#emit Ext("tiff")
#endif

[Run]
#ifndef TestBuild
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent; Check: not IsElevatedChild
; aktualizacja uruchomiona z programu: po instalacji program otwiera się ponownie
Filename: "{app}\{#AppExe}"; Parameters: "--updated"; Flags: nowait runasoriginaluser; Check: RelaunchRequested
#else
Filename: "{sys}\reg.exe"; Parameters: "add ""HKCU\{#SettingsKey}"" /v relaunched /t REG_SZ /d {#AppVersion} /f"; Flags: runhidden runasoriginaluser; Check: RelaunchRequested
#endif

[Code]
const
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{' + '{#AppGuid}' + '}_is1';
#ifdef IssigKeys
  CheckTick = 40;              { odstęp sprawdzania odpowiedzi, ms }
  CheckLimit = 5000;           { najdłuższe sprawdzanie nowszej wersji, ms }
  MaxText = 2500;
#endif

var
  OfferedLanguage: String;     { język zaproponowany w oknie wyboru języka }
  Installed: Boolean;          { instalacja doszła do końca }
  BackupMade: Boolean;         { poprzednia wersja odłożona na czas kopiowania }
  AppDir: String;
  ForceClose: Boolean;         { zamknięcie kreatora bez pytania }
#ifdef IssigKeys
  CheckPage: TWizardPage;
  DownloadPage: TDownloadWizardPage;
  CheckTimer: LongWord;
  CheckStarted: DWORD;
  CheckStage: Integer;         { 0 – nie zaczęte, 1 – opis wydania, 2 – podpis opisu, 3 – koniec }
  CheckHttp: Variant;
  LatestText: AnsiString;
#endif

#ifdef IssigKeys
function SetTimer(hWnd, nIDEvent, uElapse, lpTimerFunc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd, nIDEvent: LongWord): LongWord;
  external 'KillTimer@user32.dll stdcall';
function GetTickCount(): DWORD;
  external 'GetTickCount@kernel32.dll stdcall';
#endif

function ParamOn(const Name: String): Boolean;
begin
  Result := ExpandConstant('{param:' + Name + '|0}') = '1';
end;

{ aktualizacja uruchomiona z programu }
function IsUpdate(): Boolean;
begin
  Result := ParamOn('UPDATE');
end;

{ instalator nowszej wersji uruchomiony przez starszy instalator, który czeka na jego koniec }
function IsChild(): Boolean;
begin
  Result := ParamOn('CHILD');
end;

{ Uruchomiony przez instalator z uprawnieniami administratora, nie przez użytkownika: nie zna „pierwotnego
  użytkownika” – program i zapis języka uruchamia ten, który go pobrał (RunNewer). }
function IsElevatedChild(): Boolean;
begin
  Result := IsChild() and IsAdminInstallMode();
end;

function RelaunchRequested(): Boolean;
begin
  Result := WizardSilent() and ParamOn('RELAUNCH');
end;

function InstallModeName(Param: String): String;
begin
  if IsAdminInstallMode() then
    Result := 'admin'
  else
    Result := 'user';
end;

{ Odpowiednik wykrywania języka przez kreator (LanguageDetectionMethod=uilanguage): język interfejsu Windows
  dopasowany po języku podstawowym; bez dopasowania – pierwszy język z [Languages] (angielski). }
function WindowsLanguageName(): String;
begin
  case GetUILanguage() and $3FF of
    $15: Result := 'pl';
    $07: Result := 'de';
    $0A: Result := 'es';
    $10: Result := 'it';
    $22: Result := 'uk';
    $19: Result := 'ru';
  else
    Result := 'en';
  end;
end;

function VersionOf(const Text: String; var Packed: Int64): Boolean;
begin
  Result := StrToVersion(Text + '.0', Packed);
end;

{ Zainstalowana jest nowsza wersja niż w tym instalatorze – pyta; cicha instalacja niczego nie cofa. }
function DowngradeRefused(): Boolean;
var
  Text: String;
  Current, Own: Int64;
begin
  Result := False;
  if RegQueryStringValue(HKA, UninstallKey, 'DisplayVersion', Text) and VersionOf(Text, Current) and
     VersionOf('{#AppVersion}', Own) and (ComparePackedVersion(Current, Own) > 0) then
    Result := SuppressibleMsgBox(FmtMessage(CustomMessage('Downgrade'), [Text, '{#AppVersion}']), mbConfirmation,
                                 MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES;
end;

#ifdef IssigKeys
function ChecksForNewer(): Boolean;
begin
  Result := not (WizardSilent() or IsChild() or IsUpdate());
end;
#endif

{ Wywoływane po oknie wyboru języka. UsePreviousLanguage: przy aktualizacji kreator proponuje język
  poprzedniej instalacji (zapisany w kluczu odinstalowania, w tym samym trybie – HKA). }
function InitializeSetup(): Boolean;
begin
  Result := False;
  while not IsChild() and CheckForMutexes('{#Mutex}') do
    if SuppressibleMsgBox(SetupMessage(msgSetupAlreadyRunning), mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then
      Exit;
  { znaki dla programu (spinacz/update/engine.py): trwa aktualizacja – stara wersja się wtedy nie otwiera }
  if IsUpdate() then begin
    CreateMutex('{#Mutex}Update-{#AppVersion}');
    CreateMutex('{#Mutex}Update');
  end;
  { na ten znak czeka program, który uruchomił aktualizację }
  CreateMutex('{#Mutex}');
  if not RegQueryStringValue(HKA, UninstallKey, 'Inno Setup: Language', OfferedLanguage) then
    OfferedLanguage := '';
  if OfferedLanguage = '' then
    OfferedLanguage := WindowsLanguageName();
#ifdef IssigKeys
  if ChecksForNewer() then
    Result := True
  else
#endif
    Result := not DowngradeRefused();
end;

function LanguageChosenDeliberately(): Boolean;
begin
  Result := CompareText(ActiveLanguage(), OfferedLanguage) <> 0;
end;

{ Instalacja dla wszystkich: HKCU procesu instalatora należy do konta, które zatwierdziło UAC – język zapisuje
  ten sam proces, ale jako użytkownik, który uruchomił instalator. /DTestOriginalUser: ta sama ścieżka także
  w instalacji „tylko dla mnie” (do sprawdzenia bez UAC). }
function WritesAsOriginalUser(): Boolean;
begin
#ifdef TestOriginalUser
  Result := True;
#else
  Result := IsAdminInstallMode();
#endif
end;

{ [Registry] HKCU – tylko instalacja „tylko dla mnie” }
function ShouldWriteUserLanguage(): Boolean;
begin
  if WritesAsOriginalUser() then
    Result := False
  else
    Result := LanguageChosenDeliberately() or
              not RegValueExists(HKCU, '{#SettingsKey}', 'language');
end;

{ [Registry] HKLM – aktualizacja z programu nie zmienia języka domyślnego ustawionego przy instalacji }
function ShouldWriteMachineLanguage(): Boolean;
begin
  Result := IsAdminInstallMode() and not (IsUpdate() and RegValueExists(HKLM, '{#SettingsKey}', 'language'));
end;

{ Zapis przez reg.exe – może go zablokować zasada firmowa (DisableRegistryTools, AppLocker). Wtedy język
  domyślny w HKLM i tak jest ustawiony; jeśli użytkownik wybrał wcześniej inny w programie, dostaje wskazówkę. }
procedure WriteLanguageAsOriginalUser();
var
  ResultCode: Integer;
begin
  { nazwa języka pochodzi z [Languages] (same litery) – bezpieczna w wierszu poleceń }
  if ExecAsOriginalUser(ExpandConstant('{#RegExe}'),
       'add "HKCU\{#SettingsKey}" /v language /t REG_SZ /d ' + ActiveLanguage() + ' /f',
       '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0) then
    Log('Język programu zapisany dla użytkownika, który uruchomił instalator: ' + ActiveLanguage())
  else begin
    Log('Nie udało się zapisać języka programu dla użytkownika (reg.exe, kod ' + IntToStr(ResultCode) + ')');
    if not WizardSilent() then
      SuppressibleMsgBox(CustomMessage('LangNotSaved'), mbInformation, MB_OK, IDOK);
  end;
end;

{ Na czas kopiowania poprzednia wersja jest odkładana: nieudana aktualizacja nie może zostawić komputera bez
  działającego programu. }
procedure BackUpPrevious();
begin
  AppDir := ExpandConstant('{app}');
  DelTree(AppDir + '\_internal.old', True, True, True);
  DeleteFile(AppDir + '\{#AppExe}.old');
  if not (DirExists(AppDir + '\_internal') and FileExists(AppDir + '\{#AppExe}')) then
    Exit;
  if FileCopy(AppDir + '\{#AppExe}', AppDir + '\{#AppExe}.old', False) then
    BackupMade := RenameFile(AppDir + '\_internal', AppDir + '\_internal.old');
  if not BackupMade then begin
    Log('Nie udało się odłożyć poprzedniej wersji');
    DeleteFile(AppDir + '\{#AppExe}.old');
    { pliki są w użyciu – aktualizacja z programu niczego nie rusza }
    if IsUpdate() then
      Abort;
  end;
end;

procedure RemoveBackup();
begin
  DelTree(AppDir + '\_internal.old', True, True, True);
  DeleteFile(AppDir + '\{#AppExe}.old');
end;

procedure RestorePrevious();
begin
  Log('Przywracanie poprzedniej wersji');
  DelTree(AppDir + '\_internal', True, True, True);
  if RenameFile(AppDir + '\_internal.old', AppDir + '\_internal') and
     FileCopy(AppDir + '\{#AppExe}.old', AppDir + '\{#AppExe}', False) then
    DeleteFile(AppDir + '\{#AppExe}.old')
  else
    Log('Nie udało się przywrócić poprzedniej wersji');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    BackUpPrevious();
  if CurStep = ssPostInstall then begin
    Installed := True;
    if BackupMade then
      RemoveBackup();
    if WritesAsOriginalUser() and LanguageChosenDeliberately() and not IsElevatedChild() then
      WriteLanguageAsOriginalUser();
  end;
end;

{ Aktualizacja z programu: program właśnie się zamyka – krótkie czekanie, żeby nie trzeba było go zamykać. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  I: Integer;
  F: TFileStream;
begin
  Result := '';
  if IsUpdate() then
    for I := 1 to 50 do begin
      if not FileExists(ExpandConstant('{app}\{#AppExe}')) then
        Break;
      try
        F := TFileStream.Create(ExpandConstant('{app}\{#AppExe}'), fmOpenReadWrite or fmShareExclusive);
        F.Free;
        Break;
      except
        Sleep(200);
      end;
    end;
end;

{ Uruchamia zainstalowany program jako użytkownik, który uruchomił instalator. }
procedure StartProgram(const Params: String);
var
  Dir: String;
  ResultCode: Integer;
begin
  if RegQueryStringValue(HKA, UninstallKey, 'InstallLocation', Dir) and (Dir <> '') and
     FileExists(AddBackslash(Dir) + '{#AppExe}') then
#ifdef TestBuild
    ExecAsOriginalUser(ExpandConstant('{sys}\reg.exe'), 'add "HKCU\{#SettingsKey}" /v started /t REG_SZ /d "' +
                       AddBackslash(Dir) + '{#AppExe} ' + Params + '" /f', '', SW_HIDE, ewNoWait, ResultCode);
#else
    ExecAsOriginalUser(AddBackslash(Dir) + '{#AppExe}', Params, '', SW_SHOWNORMAL, ewNoWait, ResultCode);
#endif
end;

{ Aktualizacja z programu się nie powiodła: program zdążył się zamknąć, więc otwiera się poprzednia wersja. }
procedure DeinitializeSetup();
begin
  if BackupMade and not Installed then
    RestorePrevious();
  if RelaunchRequested() and not Installed then
    StartProgram('--update-failed');
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if ForceClose then
    Confirm := False;
end;

procedure CloseWizard();
begin
  ForceClose := True;
  { kreator zamyka się tylko widoczny i z czynnym „Anuluj” – pokazany poza ekranem nie mignie }
  if not WizardForm.Visible then begin
    WizardForm.Left := -32000;
    WizardForm.Show;
  end;
  WizardForm.CancelButton.Visible := True;
  WizardForm.CancelButton.Enabled := True;
  WizardForm.Close;
end;

#ifdef IssigKeys
{ ---------------- nowsza wersja na początku instalacji ----------------
  Opis wydania (latest.txt) i jego podpis pobierane są z GitHub w tle, najdłużej CheckLimit. Brak Internetu,
  błąd albo brak nowszej wersji = zwykła instalacja wersji z tego instalatora, bez komunikatu. Plik nowszej
  wersji uruchamiany jest dopiero po sprawdzeniu podpisu kluczem z [ISSigKeys] i trzymany do końca otwarty
  (bez możliwości podmiany). }

function LineValue(const Lines: TStringList; Index: Integer; const Name: String; var Value: String): Boolean;
begin
  Result := (Index < Lines.Count) and (Pos(Name + '=', Lines[Index]) = 1);
  if Result then
    Value := Copy(Lines[Index], Length(Name) + 2, MaxText);
end;

{ Numer nowszej wersji ze sprawdzonego opisu albo pusty tekst. }
function NewerVersion(): String;
var
  Lines: TStringList;
  Ver, FileName, MinBuild: String;
  Latest, Own: Int64;
  Win: TWindowsVersion;
begin
  Result := '';
  Lines := TStringList.Create;
  try
    Lines.Text := String(LatestText);
    if (Lines.Count >= 7) and (Lines[0] = '{#AppId}-release 1') and LineValue(Lines, 1, 'version', Ver) and
       LineValue(Lines, 2, 'file', FileName) and LineValue(Lines, 5, 'minbuild', MinBuild) and
       VersionOf(Ver, Latest) and VersionOf('{#AppVersion}', Own) and
       (VersionToStr(Latest) = Ver + '.0') and (FileName = '{#AppId}-Setup-' + Ver + '.exe') then begin
      GetWindowsVersionEx(Win);
      if (ComparePackedVersion(Latest, Own) > 0) and (StrToIntDef(MinBuild, 2147483647) <= Win.Build) then
        Result := Ver;
    end;
  finally
    Lines.Free;
  end;
end;

{ Pobiera, sprawdza i uruchamia instalator nowszej wersji. True = nowsza wersja przejęła instalację. }
function RunNewer(const Ver: String): Boolean;
var
  Path, Url, Params, Got: String;
  Lock: TFileStream;
  ResultCode: Integer;
  Ok: Boolean;
begin
  Result := False;
  Ok := False;
  Path := ExpandConstant('{tmp}\{#AppId}-Setup-') + Ver + '.exe';
  Url := '{#UpdateFilesUrl}v' + Ver + '/{#AppId}-Setup-' + Ver + '.exe';
  DownloadPage.Description := FmtMessage(CustomMessage('NewerDesc'), [Ver, '{#AppVersion}']);
  DownloadPage.Clear;
  DownloadPage.Add(Url, ExtractFileName(Path), '');
  DownloadPage.Add(Url + '.issig', ExtractFileName(Path) + '.issig', '');
  DownloadPage.Show;
  try
    try
      DownloadPage.Download;
      Ok := True;
    except
      Log('Nowsza wersja nie została pobrana: ' + GetExceptionMessage());
    end;
  finally
    DownloadPage.Hide;
  end;
  if not Ok then
    Exit;
  try
    Lock := ISSigVerify(nil, Path, True, True);
  except
    Log('Nowsza wersja nie przeszła sprawdzenia: ' + GetExceptionMessage());
    Ok := False;
  end;
  if Ok and not (GetVersionNumbersString(Path, Got) and (Got = Ver + '.0')) then begin
    Log('Nowsza wersja ma zły numer: ' + Got);
    Lock.Free;
    Ok := False;
  end;
  if not Ok then begin
    DeleteFile(Path);
    SuppressibleMsgBox(FmtMessage(CustomMessage('NewerBad'), ['{#AppVersion}']), mbError, MB_OK, IDOK);
    Exit;
  end;
  try
    Params := '/SP- /CHILD=1 /LANG=' + ActiveLanguage();
    if IsAdminInstallMode() then
      Params := Params + ' /ALLUSERS'
    else
      Params := Params + ' /CURRENTUSER';
    if (ExpandConstant('{param:DIR}') <> '') and (Pos('"', ExpandConstant('{param:DIR}')) = 0) then
      Params := Params + ' /DIR="' + ExpandConstant('{param:DIR}') + '"';
    WizardForm.Hide;
    { kod 1 = nowszy instalator się nie rozpoczął; inny wynik (także rezygnacja użytkownika) kończy instalację }
    Result := Exec(Path, Params, '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) and (ResultCode <> 1);
    Log('Instalator nowszej wersji: ' + IntToStr(ResultCode));
    if Result and (ResultCode = 0) and IsAdminInstallMode() then begin
      if LanguageChosenDeliberately() then
        WriteLanguageAsOriginalUser();
      StartProgram('');
    end;
    if not Result then
      WizardForm.Show;
  finally
    Lock.Free;
  end;
end;

procedure StartRequest(const Url: String);
begin
  CheckHttp := CreateOleObject('WinHttp.WinHttpRequest.5.1');
  CheckHttp.Open('GET', Url, True);
  CheckHttp.SetTimeouts(2000, 2000, 2000, 3000);
  CheckHttp.SetRequestHeader('User-Agent', '{#AppId}-Setup');
  CheckHttp.SetRequestHeader('Cache-Control', 'no-cache');
  CheckHttp.Send('');
end;

{ Koniec sprawdzania: nowsza wersja albo zwykły kreator. }
procedure FinishCheck();
var
  Ver: String;
begin
  KillTimer(0, CheckTimer);
  CheckStage := 3;
  CheckHttp := Unassigned;
  Ver := '';
  if LatestText <> '' then
    Ver := NewerVersion();
  if (Ver <> '') and RunNewer(Ver) then
    CloseWizard()
  else if DowngradeRefused() then
    CloseWizard()
  else begin
    WizardForm.CancelButton.Enabled := True;
    WizardForm.NextButton.Visible := True;
    WizardForm.NextButton.OnClick(WizardForm.NextButton);     { strona sprawdzania znika sama }
  end;
end;

{ Odpowiedź serwera. Zwraca False, dopóki trwa; błąd zgłasza wyjątkiem. }
function ResponseReady(var Text: AnsiString): Boolean;
begin
  Result := CheckHttp.WaitForResponse(0);
  if Result then begin
    if CheckHttp.Status <> 200 then
      RaiseException('HTTP ' + IntToStr(CheckHttp.Status));
    Text := AnsiString(CheckHttp.ResponseText);
    if (Length(Text) = 0) or (Length(Text) > MaxText) then
      RaiseException('rozmiar odpowiedzi');
  end;
end;

procedure CheckTimerProc(Arg1, Arg2, Arg3, Arg4: LongWord);
var
  Text: AnsiString;
  Path: String;
begin
  if (CheckStage < 1) or (CheckStage > 2) then
    Exit;
  try
    if GetTickCount() - CheckStarted > CheckLimit then
      RaiseException('za długo');
    if not ResponseReady(Text) then
      Exit;
    Path := ExpandConstant('{tmp}\latest.txt');
    if CheckStage = 1 then begin
      if not SaveStringToFile(Path, Text, False) then
        RaiseException('zapis');
      LatestText := Text;
      CheckStage := 2;
      StartRequest('{#UpdateLatestUrl}.issig');
      Exit;
    end;
    if not SaveStringToFile(Path + '.issig', Text, False) then
      RaiseException('zapis');
    ISSigVerify(nil, Path, True, False);
  except
    Log('Sprawdzanie nowszej wersji: ' + GetExceptionMessage());
    LatestText := '';
  end;
  FinishCheck();
end;

procedure InitializeWizard();
var
  Bar: TNewProgressBar;
  Text: TNewStaticText;
begin
  if not ChecksForNewer() then
    Exit;
  CheckPage := CreateCustomPage(wpWelcome, CustomMessage('CheckTitle'), CustomMessage('CheckDesc'));
  Text := TNewStaticText.Create(CheckPage);
  Text.Caption := CustomMessage('CheckLabel');
  Text.Parent := CheckPage.Surface;
  Bar := TNewProgressBar.Create(CheckPage);
  Bar.Top := Text.Top + Text.Height + ScaleY(8);
  Bar.Width := CheckPage.SurfaceWidth;
  Bar.Height := ScaleY(20);
  Bar.Anchors := [akLeft, akTop, akRight];
  Bar.Style := npbstMarquee;
  Bar.Parent := CheckPage.Surface;
  DownloadPage := CreateDownloadPage(CustomMessage('NewerTitle'), ' ', nil);
  DownloadPage.ShowBaseNameInsteadOfUrl := True;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (CheckPage <> nil) and (PageID = CheckPage.ID) and (CheckStage <> 0);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CheckPage = nil) or (CurPageID <> CheckPage.ID) or (CheckStage <> 0) then
    Exit;
  WizardForm.BackButton.Visible := False;
  WizardForm.NextButton.Visible := False;
  WizardForm.CancelButton.Enabled := False;
  CheckStage := 1;
  CheckStarted := GetTickCount();
  CheckTimer := SetTimer(0, 0, CheckTick, CreateCallback(@CheckTimerProc));
  try
    StartRequest('{#UpdateLatestUrl}');
  except
    Log('Sprawdzanie nowszej wersji: ' + GetExceptionMessage());
    CheckStarted := GetTickCount() - CheckLimit - 1;     { zakończy je pierwszy sygnał zegara }
  end;
end;
#endif
