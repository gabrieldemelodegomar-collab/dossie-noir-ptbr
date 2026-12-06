# Instala o GPS Dossie Noir (copia dinput8.dll para a pasta do jogo). Desfazer: gps\remover.ps1
$g='C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire'
# so guarda backup de um dinput8.dll que NAO seja o nosso
if ((Test-Path "$g\dinput8.dll") -and -not (Test-Path "$g\dinput8.dll.gps-backup") -and -not (Select-String -Path "$g\dinput8.dll" -Pattern 'Dossie' -SimpleMatch -Quiet)) { Copy-Item "$g\dinput8.dll" "$g\dinput8.dll.gps-backup" }
Copy-Item "$PSScriptRoot\bin\dinput8.dll" "$g\dinput8.dll" -Force
Write-Output 'GPS instalado.'
