# Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-27
# One-off: enable unsigned CEP panels (PlayerDebugMode) and link the panel into the real CEP extensions folder.
$log = 'C:\Araclar\gece_panel\kurulum\kurulum_log.txt'
"=== $(Get-Date -Format s)" | Set-Content $log
foreach ($v in 11..14) {
  $k = "HKCU:\Software\Adobe\CSXS.$v"
  New-Item -Path $k -Force | Out-Null
  Set-ItemProperty -Path $k -Name PlayerDebugMode -Value '1' -Type String
  "CSXS.$v PlayerDebugMode=" + (Get-ItemProperty $k).PlayerDebugMode | Add-Content $log
}
$ext = Join-Path $env:APPDATA 'Adobe\CEP\extensions'
New-Item -ItemType Directory -Force $ext | Out-Null
$hedef = Join-Path $ext 'gece_vardiyasi'
if (-not (Test-Path $hedef)) { cmd /c mklink /J "$hedef" "C:\Araclar\gece_panel\panel" | Add-Content $log }
"junction: " + (Get-Item $hedef).LinkType + " -> " + ((Get-Item $hedef).Target -join ',') | Add-Content $log
"manifest gorunuyor: " + (Test-Path (Join-Path $hedef 'CSXS\manifest.xml')) | Add-Content $log
