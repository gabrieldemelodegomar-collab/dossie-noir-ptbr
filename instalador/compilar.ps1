# Compila o Instalar.exe com o compilador C# que já vem no Windows (.NET Framework 4).
# Uso: .\instalador\compilar.ps1 [-Saida <pasta>]
param([string]$Saida = (Join-Path $PSScriptRoot 'dist'))
$ErrorActionPreference = 'Stop'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw 'Não achei o csc.exe do .NET Framework 4.' }
New-Item -ItemType Directory -Force $Saida | Out-Null
$opcoes = @('/nologo', '/codepage:65001', '/optimize+', '/target:winexe',
          "/win32icon:$(Join-Path $PSScriptRoot 'icone.ico')",
          "/resource:$(Join-Path $PSScriptRoot 'logo.png'),DossieNoir.Logo",
          "/resource:$(Join-Path $PSScriptRoot 'microfone.jpg'),DossieNoir.Microfone",
          '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll',
          '/r:System.Web.Extensions.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:Microsoft.CSharp.dll')
$fontes = 'Instalador.cs', 'Instalacao.cs', 'Atualizador.cs', 'PatchGitHub.cs' | ForEach-Object { Join-Path $PSScriptRoot $_ }
$temp = Join-Path ([IO.Path]::GetTempPath()) ('DossieNoir-build-' + [guid]::NewGuid())
New-Item -ItemType Directory $temp | Out-Null
try {
    $launcher = Join-Path $temp 'Jogar Dossie Noir.exe'
    & $csc @opcoes '/main:DossieNoir.Atualizador' "/out:$launcher" @fontes
    if ($LASTEXITCODE) { throw 'Falha na compilação do inicializador.' }
    $recursos = @("/win32manifest:$(Join-Path $PSScriptRoot 'app.manifest')", "/resource:$launcher,DossieNoir.Inicializador")
    & $csc @opcoes @recursos '/main:DossieNoir.Janela' "/out:$(Join-Path $Saida 'Instalar.exe')" @fontes
    if ($LASTEXITCODE) { throw 'Falha na compilação do instalador.' }
}
finally {
    Remove-Item -LiteralPath $launcher -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $temp -ErrorAction SilentlyContinue
}
Write-Output "Instalar.exe gerado em $Saida"
