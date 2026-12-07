# Compila o Instalar.exe com o compilador C# que já vem no Windows (.NET Framework 4).
# Uso: powershell -ExecutionPolicy Bypass -File instalador\compilar.ps1 [-Saida <pasta>]
param([string]$Saida = (Join-Path $PSScriptRoot 'dist'))
$ErrorActionPreference = 'Stop'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw 'Não achei o csc.exe do .NET Framework 4.' }
New-Item -ItemType Directory -Force $Saida | Out-Null
$opcoes = @('/nologo', '/codepage:65001', '/optimize+', '/target:winexe', "/out:$(Join-Path $Saida 'Instalar.exe')",
          "/win32manifest:$(Join-Path $PSScriptRoot 'app.manifest')",
          '/r:System.Web.Extensions.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:Microsoft.CSharp.dll', '/r:System.Core.dll')
$ico = Join-Path $PSScriptRoot 'icone.ico'
if (Test-Path $ico) { $opcoes += "/win32icon:$ico" }
& $csc @args (Join-Path $PSScriptRoot 'Instalador.cs')
if ($LASTEXITCODE) { throw 'Falha na compilação.' }
Write-Output "Instalar.exe gerado em $Saida"
