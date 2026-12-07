# Le o texto de cada imagem com o OCR do proprio Windows (Windows.Media.Ocr). Saida: uma linha JSON por imagem.
# Uso: powershell -File ocr_windows.ps1 <pasta_png> <saida.jsonl>
param([string]$Pasta, [string]$Saida)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$linhas = New-Object System.Collections.Generic.List[string]
foreach ($arq in Get-ChildItem -Path $Pasta -Filter *.png) {
    try {
        $f = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($arq.FullName)) ([Windows.Storage.StorageFile])
        $s = Esperar ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $dec = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Esperar ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $r = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $linhas.Add((@{ arq = $arq.Name; texto = $r.Text } | ConvertTo-Json -Compress))
        $s.Dispose()
    } catch { $linhas.Add((@{ arq = $arq.Name; erro = "$_" } | ConvertTo-Json -Compress)) }
}
[System.IO.File]::WriteAllLines($Saida, $linhas, [System.Text.UTF8Encoding]::new($false))
"lidas: $($linhas.Count)"
