"""Gera a cena de demonstração do site com vozes sintéticas desenhadas (sem clonar ninguém).

Usa o motor de voz local (tools/motor_voz.py, porta 3902) com 'instruct' (desenho de voz do OmniVoice),
sem áudio de referência. Saída: campanha/midia/cena/NN_personagem.mp3 + cena-completa.mp3 + cena.json.
Uso: python -I gerar_cena.py   (motor de voz ligado; FFmpeg em DOSSIE_FFMPEG ou no PATH)
"""
import json, os, subprocess, sys, tempfile, urllib.request, uuid, wave
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI.parent / "midia" / "cena"
MOTOR = os.environ.get("DOSSIE_MOTOR", "http://127.0.0.1:3902") + "/generate"
FF = os.environ.get("DOSSIE_FFMPEG", "ffmpeg")

VOZES = {
    "Detetive Moreira": "male, middle-aged, low pitch",
    "Sra. Albuquerque": "female, young adult, moderate pitch",
    "Parceiro Lino": "male, elderly, moderate pitch",
}
# (personagem, fala, pausa antes em segundos)
CENA = [
    ("Detetive Moreira", "O porteiro jura que a senhora desceu às onze. O elevador diz meia-noite.", 0.0),
    ("Sra. Albuquerque", "Elevadores não falam, detetive.", 0.7),
    ("Detetive Moreira", "Este fala. Tem um ponteiro de bronze que trava quando alguém para entre os andares.", 0.9),
    ("Parceiro Lino", "Travou no terceiro, chefe. Bem na altura do trezentos e doze.", 0.6),
    ("Sra. Albuquerque", "Eu estava procurando a minha chave. Só isso.", 1.1),
    ("Detetive Moreira", "A sua chave estava no bolso do morto.", 0.8),
    ("Sra. Albuquerque", "Então alguém colocou ela lá.", 1.8),
    ("Parceiro Lino", "Ou alguém esqueceu de tirar.", 0.9),
]


def gerar(texto, instruct, semente):
    b = uuid.uuid4().hex
    campos = dict(text=texto, language="pt", instruct=instruct, num_step="48", denoise="true",
                  postprocess_output="true", wav_bits="16", seed=str(semente))
    corpo = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8") for k, v in campos.items())
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(MOTOR, data=corpo, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return urllib.request.urlopen(req, timeout=300).read()


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    falas, partes, t = [], [], 0.0
    for i, (quem, texto, pausa) in enumerate(CENA, 1):
        wav = tmp / f"{i:02d}.wav"
        if not wav.exists():
            wav.write_bytes(gerar(texto, VOZES[quem], 1947 + list(VOZES).index(quem)))
        with wave.open(str(wav)) as w: dur = w.getnframes() / w.getframerate()
        slug = quem.split()[-1].lower()
        mp3 = SAIDA / f"{i:02d}_{slug}.mp3"
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-b:a", "128k", str(mp3)], check=True)
        t += pausa
        falas.append(dict(quem=quem, texto=texto, arquivo=f"midia/cena/{mp3.name}", inicio=round(t, 2), duracao=round(dur, 2)))
        partes.append((wav, pausa)); t += dur
        print(f"{i:02d} {quem:18} {dur:4.1f}s  {texto}", flush=True)
    # cena completa: silêncio + falas, com um leve ruído de sala para colar
    filtros, entradas = [], []
    for k, (wav, pausa) in enumerate(partes):
        entradas += ["-i", str(wav)]
        filtros.append(f"[{k}:a]aresample=24000,adelay={int(pausa * 1000)}:all=1[a{k}]")
    filtros.append("".join(f"[a{k}]" for k in range(len(partes))) + f"concat=n={len(partes)}:v=0:a=1[voz]")
    filtros.append(f"anoisesrc=d={t + 1.5:.2f}:c=brown:a=0.004:r=24000[sala]")
    filtros.append("[voz]apad=pad_dur=1.5[vp];[vp][sala]amix=inputs=2:duration=shortest:normalize=0,aformat=channel_layouts=mono[out]")
    subprocess.run([FF, "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros), "-map", "[out]",
                    "-b:a", "128k", str(SAIDA / "cena-completa.mp3")], check=True)
    (SAIDA / "cena.json").write_text(json.dumps(dict(titulo="A chave do quarto 312", duracao=round(t + 1.5, 2), falas=falas),
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    print("pronto:", SAIDA)


if __name__ == "__main__":
    main()
