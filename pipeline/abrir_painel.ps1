# Liga a Central de Dublagem (se ainda nao estiver ligada) e abre o painel numa janela propria.
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$url = 'http://127.0.0.1:8765'
try { Invoke-WebRequest "$url/estado" -UseBasicParsing -TimeoutSec 2 | Out-Null } catch {
    $pythonPath = if ($env:DOSSIE_PYTHON) { $env:DOSSIE_PYTHON } else { 'python.exe' }
    Start-Process -WindowStyle Hidden $pythonPath -ArgumentList "`"$aqui\orquestrador.py`"" -WorkingDirectory $aqui
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 1; try { Invoke-WebRequest "$url/estado" -UseBasicParsing -TimeoutSec 2 | Out-Null; break } catch {} }
}
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" }
Invoke-WebRequest "$url/estado" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop | Out-Null
if (Test-Path -LiteralPath $edge) { Start-Process $edge "--app=$url --window-size=1600,1000" }
else { Start-Process $url }
