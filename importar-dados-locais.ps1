[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string]$Origem,
    [switch]$SomenteDadosDeTrabalho
)

$ErrorActionPreference = 'Stop'
$source = (Get-Item -LiteralPath $Origem).FullName
$target = (Get-Item -LiteralPath $PSScriptRoot).FullName
if ($source -eq $target -or $target.StartsWith($source.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Escolha uma pasta de origem separada deste repositório.'
}
foreach ($required in 'textos_dublagem.json', 'backup\cases.big.pc', 'pipeline\orquestrador.py') {
    if (!(Test-Path -LiteralPath (Join-Path $source $required) -PathType Leaf)) {
        throw "Origem incompleta. Falta $required."
    }
}

$directories = @('backup', 'extracted', 'fonte', 'traducao', 'tribo', 'texturas', 'vazio')
if (!$SomenteDadosDeTrabalho) {
    $directories += @('audio_orig', 'dub', 'pipeline\traduzir', 'build')
}
foreach ($relative in $directories) {
    $from = Join-Path $source $relative
    $to = Join-Path $target $relative
    if ((Test-Path -LiteralPath $from -PathType Container) -and $PSCmdlet.ShouldProcess($to, "Copiar os arquivos ausentes de $from")) {
        & robocopy.exe $from $to /E /XC /XN /XO /XJ /R:1 /W:1 /NJH /NJS /NFL /NDL
        if ($LASTEXITCODE -ge 8) { throw "Falha na cópia de $relative (robocopy $LASTEXITCODE)." }
    }
}

foreach ($relative in 'textos_dublagem.json', 'dub_sem_legenda_pt.json') {
    $from = Join-Path $source $relative
    $to = Join-Path $target $relative
    if ((Test-Path -LiteralPath $from -PathType Leaf) -and !(Test-Path -LiteralPath $to) -and $PSCmdlet.ShouldProcess($to, "Copiar $from")) {
        Copy-Item -LiteralPath $from -Destination $to
    }
}

$from = Join-Path $source 'pipeline\estado.json'
$to = Join-Path $target 'pipeline\estado.json'
if (!$SomenteDadosDeTrabalho -and (Test-Path -LiteralPath $from -PathType Leaf) -and !(Test-Path -LiteralPath $to) -and $PSCmdlet.ShouldProcess($to, 'Importar o progresso com a esteira pausada')) {
    $state = Get-Content -LiteralPath $from -Raw -Encoding UTF8 | ConvertFrom-Json
    $state.pausado = $true
    $state | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $to -Encoding utf8NoBOM
}
