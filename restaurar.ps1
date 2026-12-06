# Volta o L.A. Noire aos arquivos originais (desfaz o mod).
# Uso: powershell -ExecutionPolicy Bypass -File D:\Mods\LANoire-PTBR\restaurar.ps1
$root = $PSScriptRoot
$game = if ($env:DOSSIE_JOGO) { $env:DOSSIE_JOGO } else { 'C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc' }
foreach ($f in 'out.wad.pc', 'cases.big.pc', 'cases_1_1.big.pc') {
  if (Test-Path "$root\backup\$f") { Copy-Item "$root\backup\$f" "$game\$f" -Force; Write-Output "restaurado: $f" }
}
Write-Output 'Jogo voltou ao original. (Alternativa: Steam > Propriedades > Verificar integridade dos arquivos.)'
