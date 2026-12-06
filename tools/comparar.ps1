# Monta MP3: original -> dublada, fala por fala.  Uso: comparar.ps1 <saida.mp3> <trecho1> <trecho2> ...
param([string]$saida, [Parameter(ValueFromRemainingArguments=$true)][string[]]$nomes)
$ff = 'F:\Producao-Reels\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe'; $d = 'D:\Mods\LANoire-PTBR\dub\pt006'
$list = @()
foreach ($n in $nomes) {
  $g = Get-ChildItem $d -Filter "*$n*.wav" | Select-Object -First 1
  $r = Get-ChildItem "$d\ref" -Filter "*$n*.wav" | Select-Object -First 1
  if ($g -and $r) { $list += $r.FullName; $list += $g.FullName } else { Write-Output "faltando: $n" }
}
$a = @('-y', '-loglevel', 'error'); foreach ($f in $list) { $a += '-i'; $a += $f }
$fc = ''
for ($i = 0; $i -lt $list.Count; $i++) { $p = if ($i % 2) { 1.2 } else { 0.5 }; $fc += "[$i]aresample=24000,aformat=channel_layouts=mono,loudnorm=I=-18,apad=pad_dur=$p[a$i];" }
for ($i = 0; $i -lt $list.Count; $i++) { $fc += "[a$i]" }
$fc += "concat=n=$($list.Count):v=0:a=1[o]"
& $ff @a -filter_complex $fc -map '[o]' -b:a 160k $saida
Write-Output "ok: $($list.Count / 2) falas"
