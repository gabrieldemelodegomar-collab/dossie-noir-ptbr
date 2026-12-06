"""Monta duas amostras privadas a partir dos WAVs e dos MP3 locais do projeto."""
import base64
from html import escape
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
PROJECT = Path(os.environ.get("DOSSIE_DADOS", str(ROOT)))
OUT = ROOT / "preview"
SITE = ROOT / "campanha"
FFMPEG = os.environ.get("DOSSIE_FFMPEG", "ffmpeg")
RATE = 48000
FRAMES = [
    ("pt006", "Reflexo", "Phelps e Schroeder", [
        ("124c883b", "Phelps"), ("49f65b42", "Schroeder"),
        ("c2c5d4ca", "Phelps"), ("3e945ef3", "Schroeder"),
    ]),
    ("pt007", "Sem Garantia", "Phelps e Clovis", [
        ("8c326097", "Clovis"), ("0fc78724", "Phelps"),
        ("b2acf6d2", "Clovis"), ("6fb8ee86", "Phelps"),
    ]),
]


def run(*args):
    return subprocess.check_output([str(FFMPEG), "-hide_banner", "-loglevel", "error", *map(str, args)])


def base64file(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def assemble(lot, takes):
    dub = PROJECT / "dub" / lot
    original = PROJECT / "audio_orig" / lot
    report = json.loads((dub / "relatorio.json").read_text(encoding="utf-8"))
    clips = {"pt": [], "en": []}
    lines = []
    gap = b"\0" * (round(.22 * RATE) * 2)
    for file_id, speaker in takes:
        keys = [name for name in report if name.startswith(file_id)]
        pt, = dub.glob(f"{file_id}_*.wav")
        en, = original.glob(f"{file_id}_*.mp3")
        for lang, path in [("pt", pt), ("en", en)]:
            audio = run("-i", path, "-ac", 1, "-ar", RATE, "-f", "s16le", "-")
            assert audio
            clips[lang].append(audio + gap)
        lines.append((speaker, report[keys[0]]["texto"], len(clips["pt"][-1]) / (2 * RATE)))
    for lang, audio in clips.items():
        raw = WORK / f"{lot}-{lang}.pcm"
        raw.write_bytes(b"".join(audio))
        run("-y", "-f", "s16le", "-ar", RATE, "-ac", 1, "-i", raw, "-b:a", "128k", WORK / f"{lot}-{lang}.mp3")
    return lines


def player(lot, lang, title):
    encoded = base64file(WORK / f"{lot}-{lang}.mp3")
    return f'<div class="take"><h3 id="{lot}-{lang}">{title}</h3><audio controls preload="metadata" aria-labelledby="{lot}-{lang}" src="data:audio/mpeg;base64,{encoded}"></audio></div>'


def page(scenes):
    sections = []
    for lot, name, description, lines in scenes:
        text = "".join(f"<p><b>{escape(speaker)}</b> {escape(line)}</p>" for speaker, line, _ in lines)
        sections.append(f'''<section class="band">
          <div class="wrap demo">
            <div><p class="label">{escape(description)}</p><h2>{escape(name)}</h2>
              <details><summary>Ler a transcrição em PT-BR</summary><div class="transcript">{text}</div></details>
            </div>
            <div class="players">{player(lot, "pt", "Dublagem PT-BR")}{player(lot, "en", "Áudio original em inglês")}</div>
          </div>
        </section>''')
    css = (SITE / "estilo.css").read_text(encoding="utf-8")
    img = base64file(SITE / "midia/capa.webp")
    html = f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dossiê Noir PT-BR · Prévia privada das vozes</title><style>{css}.take audio {{ margin-top: .55rem; }}</style></head>
<body><main>
<section class="hero wrap"><div class="hero-text"><p class="label">PRÉVIA PRIVADA · ÁUDIO DO PROTÓTIPO</p>
<h1>Ouça as vozes<br><em>do projeto.</em></h1>
<p class="intro">Dois trechos montados com as falas que já foram geradas para L.A. Noire. Compare a dublagem com as mesmas falas em inglês.</p>
<a href="#trechos" class="button primary">Ouvir os trechos</a></div>
<img class="hero-art" src="data:image/webp;base64,{img}" alt="" width="1500" height="1000"></section>
<div id="trechos">{"".join(sections)}</div>
<footer class="wrap foot"><p>Montagem de escuta para uso pessoal. Os intervalos entre arquivos foram montados para esta prévia.</p></footer>
</main><script>
const players = document.querySelectorAll("audio");
for (const player of players) player.addEventListener("play", () => {{
  for (const other of players) if (other !== player) other.pause();
}});
</script></body></html>'''
    (OUT / "previa-privada-vozes-dossie-noir.html").write_text(html, encoding="utf-8")


def video(scenes):
    size = (1080, 1920)
    cover = Image.open(SITE / "midia/capa.webp").convert("RGB")
    photo = ImageOps.fit(cover, size, centering=(.73, .5))
    shaded = Image.blend(photo, Image.new("RGB", size, "#101918"), .46)
    card_layer = Image.new("RGBA", size)
    overlay = ImageDraw.Draw(card_layer)
    overlay.rectangle((0, 0, size[0], 480), fill=(13, 21, 20, 224))
    overlay.rectangle((0, 1080, size[0], size[1]), fill=(13, 21, 20, 235))
    background = Image.alpha_composite(shaded.convert("RGBA"), card_layer).convert("RGB")
    golden = "#f1bd70"
    white = "#f4ebd8"
    fonts = Path("C:/Windows/Fonts")
    mono = ImageFont.truetype(str(fonts / "bahnschrift.ttf"), 37)
    title = ImageFont.truetype(str(fonts / "georgia.ttf"), 88)
    subtitle = ImageFont.truetype(str(fonts / "seguisb.ttf"), 58)
    consecutive = []
    audio = []
    for lot, name, _, lines in scenes:
        intro = 1.25
        consecutive.append((name, "", "", intro))
        consecutive.extend((name, speaker, line, length) for speaker, line, length in lines)
        audio.extend([b"\0" * (round(intro * RATE) * 2), (WORK / f"{lot}-pt.pcm").read_bytes()])
    track = WORK / "teaser.pcm"
    track.write_bytes(b"".join(audio))
    pictures = []
    for index, (name, speaker, line, seconds) in enumerate(consecutive):
        image = background.copy()
        draw = ImageDraw.Draw(image)
        draw.text((86, 170), "PRÉVIA PRIVADA · DOSSIÊ NOIR PT-BR", font=mono, fill=golden)
        draw.text((82, 234), name, font=title, fill=white)
        if speaker:
            draw.text((86, 1160), speaker.upper(), font=mono, fill=golden)
            wrapped = []
            current = ""
            for word in line.split():
                candidate = f"{current} {word}".strip()
                if draw.textlength(candidate, font=subtitle) > 865:
                    wrapped.append(current)
                    current = word
                else:
                    current = candidate
            wrapped.append(current)
            draw.multiline_text((84, 1230), "\n".join(wrapped), font=subtitle, fill=white, spacing=12)
        else:
            draw.text((86, 1160), "FALAS GERADAS PARA O PROTÓTIPO", font=mono, fill=golden)
        filename = f"take-{index}.jpg"
        image.save(WORK / filename, quality=90)
        pictures.extend([f"file '{filename}'", f"duration {seconds:.6f}"])
    pictures.append(f"file 'take-{len(consecutive) - 1}.jpg'")
    manifest = WORK / "video.txt"
    manifest.write_text("\n".join(pictures) + "\n", encoding="ascii")
    run("-y", "-f", "concat", "-safe", "0", "-i", manifest,
        "-f", "s16le", "-ar", RATE, "-ac", 1, "-i", track, "-shortest",
        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", 20,
        "-c:a", "aac", "-b:a", "144k", "-movflags", "+faststart",
        OUT / "teaser-privado-vozes-do-mod.mp4")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="previa-", dir=OUT) as staging:
        WORK = Path(staging)
        scenes = [(lot, name, description, assemble(lot, takes)) for lot, name, description, takes in FRAMES]
        page(scenes)
        video(scenes)
    print(f"Prévia privada disponível em {OUT}")
