# Instala o mod PT-BR (legendas + fontes + dublagem) no L.A. Noire.
# Uso: powershell -ExecutionPolicy Bypass -File D:\Mods\LANoire-PTBR\instalar.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$py = if ($env:DOSSIE_PYTHON) { $env:DOSSIE_PYTHON } else { 'python.exe' }
$game = if ($env:DOSSIE_JOGO) { $env:DOSSIE_JOGO } else { 'C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc' }

foreach ($f in 'out.wad.pc', 'cases.big.pc', 'cases_1_1.big.pc') {
  if (-not (Test-Path "$root\backup\$f")) { throw "Falta o backup de $f em $root\backup - abortado." }
}
$env:DOSSIE_JOGO = $game
if (!(Test-Path -LiteralPath "$root\dub" -PathType Container)) { throw 'Importe as vozes antes de instalar.' }
Write-Output '1/3 Ajustando pausas da dublagem...'
foreach ($d in Get-ChildItem "$root\dub" -Directory) { & $py -I "$root\tools\pausas.py" $d.FullName; if ($LASTEXITCODE) { throw "Falha ao processar $($d.Name)." } }
Write-Output '2/3 Legendas e fontes...'
& $py -I "$root\tools\build.py" --install
if ($LASTEXITCODE) { throw "Falha ao preparar os textos." }
Write-Output '3/3 Audio dublado (arquivo de 5,5 GB, demora um pouco)...'
$pastas = (Get-ChildItem "$root\dub" -Directory).FullName
& $py -I "$root\tools\audiopack.py" @pastas --install
if ($LASTEXITCODE) { throw "Falha ao instalar o áudio." }
Write-Output 'Pronto. No launcher, use Français para ver a transcrição das pistas.'
