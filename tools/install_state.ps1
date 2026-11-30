# Migawka stanu instalacji SoM PDF (skróty z hashami, klucze języka, klasy, klucze odinstalowania, procesy).
# Użycie: powershell -NoProfile -ExecutionPolicy Bypass -File tools\install_state.ps1 > przed.txt  (po teście: > po.txt, porównać)
$ErrorActionPreference = 'SilentlyContinue'
$sh = New-Object -ComObject WScript.Shell
$out = @()
foreach ($d in @("$env:USERPROFILE\Desktop", "$env:PUBLIC\Desktop", "$env:APPDATA\Microsoft\Windows\SendTo",
                 "$env:APPDATA\Microsoft\Windows\Start Menu\Programs", "$env:ProgramData\Microsoft\Windows\Start Menu\Programs",
                 "$env:APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar",
                 "$env:APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\StartMenu")) {
  Get-ChildItem -LiteralPath $d -Filter 'SoM*.lnk' | ForEach-Object {
    $h = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.Substring(0, 12)
    $out += 'LNK {0} -> {1} [{2}]' -f $_.FullName, $sh.CreateShortcut($_.FullName).TargetPath, $h
  }
}
foreach ($k in @('HKCU:\Software\SoM\SoMPDF', 'HKLM:\Software\SoM\SoMPDF', 'HKCU:\Software\SoM\SoMPDF-Test', 'HKLM:\Software\SoM\SoMPDF-Test')) {
  if (Test-Path $k) { $out += 'KEY {0} language=[{1}]' -f $k, (Get-ItemProperty $k).language } else { $out += "KEY $k (brak)" }
}
$out += 'HKCU Classes ProgId: ' + (Test-Path 'HKCU:\Software\Classes\SoM.SoMPDF.Document')
$out += 'HKCU Applications\SoMPDF.exe: ' + (Test-Path 'HKCU:\Software\Classes\Applications\SoMPDF.exe')
$out += 'HKLM Classes ProgId: ' + (Test-Path 'HKLM:\Software\Classes\SoM.SoMPDF.Document')
$u = Get-ItemProperty 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{CD424A57-BF12-4774-9C80-0D62A38AD581}_is1'
$out += 'REAL install: ' + $u.DisplayVersion + ' ' + $u.InstallLocation + ' lang=' + $u.'Inno Setup: Language'
$t = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{0F7E6B7A-5D1C-4C55-9E21-7A1B2C3D4E5F}_is1'
$out += 'TEST install: ' + $t.DisplayName + ' | ' + $t.InstallLocation + ' | lang=' + $t.'Inno Setup: Language'
$out += 'SoMPDF procesy: ' + ((Get-CimInstance Win32_Process -Filter "Name='SoMPDF.exe'" | ForEach-Object { "$($_.ProcessId):$($_.ExecutablePath)" }) -join '; ')
$out
