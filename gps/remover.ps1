# Remove o GPS Dossie Noir.
$g='C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire'
Remove-Item "$g\dinput8.dll" -Force -ErrorAction SilentlyContinue
if (Test-Path "$g\dinput8.dll.gps-backup") { Move-Item "$g\dinput8.dll.gps-backup" "$g\dinput8.dll" }
Remove-Item "$g\gps_sonda.log" -ErrorAction SilentlyContinue
Write-Output 'GPS removido.'
