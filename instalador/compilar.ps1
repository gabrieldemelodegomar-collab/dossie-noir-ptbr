# Compila o Instalar.exe com o compilador C# que já vem no Windows (.NET Framework 4).
# Uso: .\instalador\compilar.ps1 [-Saida <pasta>]
param([string]$Saida = (Join-Path $PSScriptRoot 'dist'))
$ErrorActionPreference = 'Stop'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw 'Não achei o csc.exe do .NET Framework 4.' }
New-Item -ItemType Directory -Force $Saida | Out-Null
$opcoes = @('/nologo', '/codepage:65001', '/optimize+', '/target:winexe', "/out:$(Join-Path $Saida 'Instalar.exe')",
          "/win32manifest:$(Join-Path $PSScriptRoot 'app.manifest')",
          "/win32icon:$(Join-Path $PSScriptRoot 'icone.ico')",
          "/resource:$(Join-Path $PSScriptRoot 'logo.png'),DossieNoir.Logo",
          "/resource:$(Join-Path $PSScriptRoot 'microfone.jpg'),DossieNoir.Microfone",
          '/r:System.Web.Extensions.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:Microsoft.CSharp.dll')
& $csc @opcoes (Join-Path $PSScriptRoot 'Instalador.cs') (Join-Path $PSScriptRoot 'Instalacao.cs')
if ($LASTEXITCODE) { throw 'Falha na compilação.' }
Write-Output "Instalar.exe gerado em $Saida"
