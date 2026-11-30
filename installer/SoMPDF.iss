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
SetupMutex={#AppId}Setup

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
Root: HKLM; Subkey: "{#SettingsKey}"; ValueType: string; ValueName: "language"; ValueData: "{language}"; Flags: uninsdeletevalue uninsdeletekeyifempty; Check: IsAdminInstallMode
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

#ifndef TestBuild
[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
#endif

[Code]
var
  OfferedLanguage: String;     { język zaproponowany w oknie wyboru języka }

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

{ Wywoływane po oknie wyboru języka. UsePreviousLanguage: przy aktualizacji kreator proponuje język
  poprzedniej instalacji (zapisany w kluczu odinstalowania, w tym samym trybie – HKA). }
function InitializeSetup(): Boolean;
begin
  if not RegQueryStringValue(HKA, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{' + '{#AppGuid}' + '}_is1',
                             'Inno Setup: Language', OfferedLanguage) then
    OfferedLanguage := '';
  if OfferedLanguage = '' then
    OfferedLanguage := WindowsLanguageName();
  Result := True;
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

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WritesAsOriginalUser() and LanguageChosenDeliberately() then
    WriteLanguageAsOriginalUser();
end;
