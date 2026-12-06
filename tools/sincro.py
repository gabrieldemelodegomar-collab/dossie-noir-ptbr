"""Sincroniza a dublagem com o tempo da fala original.

Os arquivos originais costumam ter silencio antes e (muito) depois da fala. A dublagem precisa:
- comecar quando o ator original comeca a falar;
- terminar quando ele termina (nunca invadir o silencio do fim, onde o jogo ja toca a proxima fala);
- manter o arquivo com o mesmo tamanho do original.

span(caminho)                -> (inicio_fala, fim_fala, duracao_arquivo) em segundos
posicionar(dub, ref, saida)  -> razao fala_dub/fala_original antes do encaixe (1.0 = perfeito)
Uso direto: python sincro.py <pasta_dub> [--relatorio]   (mede/encaixa todas as falas da pasta)
"""
import subprocess, sys, tempfile, os
from pathlib import Path
import numpy as np, soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pausas

FF = os.environ.get("DOSSIE_FFMPEG", "ffmpeg")
FR = 0.02
MAX_ACELERA = 1.15   # acima disso a voz soa apressada: melhor gerar de novo com o tempo certo


def mono(x):
    return x.mean(1) if x.ndim > 1 else x


def _span_arr(y, sr):
    h = int(FR * sr); n = len(y) // h
    if n < 2: return 0.0, len(y) / sr
    e = np.sqrt((y[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9
    db = 20 * np.log10(e); lim = max(db.max() - 35, -50)
    on = np.flatnonzero(db > lim)
    if not len(on): return 0.0, len(y) / sr
    return on[0] * FR, min((on[-1] + 1) * FR, len(y) / sr)


def span(p):
    y, sr = sf.read(str(p), dtype="float32"); y = mono(y)
    a, b = _span_arr(y, sr)
    return a, b, len(y) / sr


def _tempo(y, sr, fator):
    """Acelera/desacelera sem mudar o tom (ffmpeg atempo)."""
    if abs(fator - 1) < 0.01: return y
    with tempfile.TemporaryDirectory() as td:
        a, b = os.path.join(td, "a.wav"), os.path.join(td, "b.wav")
        sf.write(a, y, sr, subtype="FLOAT")
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", a, "-filter:a", f"atempo={fator:.4f}", b], check=True)
        z, _ = sf.read(b, dtype="float32")
    return mono(z)


def _resample(y, sr, sr2):
    if sr == sr2: return y
    return np.interp(np.linspace(0, len(y), int(len(y) * sr2 / sr), endpoint=False), np.arange(len(y)), y).astype(np.float32)


def posicionar(dub_p, ref_p, saida_p, permitir_acelerar=True):
    """Encaixa a fala dublada no intervalo de fala do original. Devolve a razao (fala dub / fala original)."""
    x, srx = sf.read(str(ref_p), dtype="float32"); x = mono(x)
    y, sry = sf.read(str(dub_p), dtype="float32"); y = _resample(mono(y), sry, srx); sr = srx
    on_o, off_o = _span_arr(x, sr); T = len(x) / sr; alvo = max(off_o - on_o, 0.2)
    on_d, off_d = _span_arr(y, sr)
    m = int(0.03 * sr)  # margem de 30 ms para nao cortar respiracao/consoante
    fala = y[max(0, int(on_d * sr) - m): min(len(y), int(off_d * sr) + m)]
    razao = (len(fala) / sr) / (alvo + 0.06)

    # dub curta: alonga as pausas internas para seguir as pausas do original (pausas.ajustar)
    if razao < 0.97:
        with tempfile.TemporaryDirectory() as td:
            pd, pr = Path(td) / "d.wav", Path(td) / "r.wav"
            sf.write(str(pd), fala, sr, subtype="FLOAT")
            sf.write(str(pr), x[max(0, int(on_o * sr) - m): int(off_o * sr) + m], sr, subtype="FLOAT")
            pausas.ajustar(pd, pr, folga=0.15)
            fala, _ = sf.read(str(pd), dtype="float32"); fala = mono(fala)
    # dub longa: acelera de leve (ate MAX_ACELERA)
    caber = alvo + 0.06
    if len(fala) / sr > caber * 1.02 and permitir_acelerar:
        fala = _tempo(fala, sr, min(len(fala) / sr / caber, MAX_ACELERA))

    ini = int(on_o * sr)
    if ini + len(fala) > len(x):            # ainda nao coube: adianta o inicio (nunca passa do fim do arquivo)
        ini = max(0, len(x) - len(fala))
    out = np.zeros(max(len(x), ini + len(fala)), np.float32)
    # ambiente leve do proprio original nas bordas (sem silencio digital)
    tom = pausas.ar(x, sr, pausas.gaps(x, sr))
    if np.abs(tom).max() > 1e-5:
        # nunca mais alto que o fundo do original (10% mais quietos dos trechos de 20 ms); senao vira chiado
        h = int(FR * sr); n = len(x) // h
        piso = np.percentile(np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)), 10) if n > 4 else 0.0
        rt = np.sqrt((tom ** 2).mean()) + 1e-9
        out[:] = pausas.preencher(tom * min(0.5, 0.8 * piso / rt), len(out), sr)
    fade = min(int(0.01 * sr), len(fala) // 4)
    if fade > 0:
        fala = fala.copy(); r = np.linspace(0, 1, fade)
        fala[:fade] *= r; fala[-fade:] *= r[::-1]
    out[ini:ini + len(fala)] += fala
    out = out[:len(x)]                       # mesmo tamanho do original
    sf.write(str(saida_p), np.clip(out, -1, 1), sr, subtype="PCM_16")
    return razao


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    for w in sorted(pasta.glob("*.wav")):
        r = pasta / "ref" / w.name
        if not r.exists(): continue
        a = span(r); b = span(w)
        print(w.stem[:40], "orig %.2f-%.2f/%.2f" % a, "dub %.2f-%.2f/%.2f" % b,
              "razao %.2f" % ((b[1] - b[0]) / max(a[1] - a[0], .2)))
