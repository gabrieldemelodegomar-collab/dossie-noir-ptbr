"""Ajusta pausas da dublagem para seguir as pausas longas do original, de forma organica.

- Acha pausas internas no original e na dublagem (envelope de 20 ms).
- Se a dublagem ficou curta, alonga as pausas dela (maiores primeiro, casando com as maiores do original),
  preenchendo com o "ar" da propria gravacao em loop com crossfade (nunca silencio digital).
- O que sobrar vai para o fim como respiro/ambiente.
Uso: python pausas.py <pasta_dub>   (processa todos os <hash>_*.wav usando ref/<mesmo nome>.wav)
"""
import sys
from pathlib import Path
import numpy as np, soundfile as sf

FR = 0.02

def mono(x):
    return x.mean(1) if x.ndim > 1 else x

def gaps(x, sr, minimo=0.15):
    h = int(FR * sr); n = len(x) // h
    if n < 3: return []
    e = np.abs(x[:n * h]).reshape(n, h).mean(1)
    fala = e > e.max() * 0.05
    idx = np.flatnonzero(fala)
    if len(idx) < 2: return []
    out = []; ini = None
    for i in range(idx[0], idx[-1] + 1):
        if not fala[i] and ini is None: ini = i
        if fala[i] and ini is not None:
            if (i - ini) * FR >= minimo: out.append(((ini + i) / 2 * h, (i - ini) * FR, ini * h, i * h))
            ini = None
    return out  # (centro_amostra, duracao_s, ini, fim)

def ar(x, sr, gl):
    """Pega o trecho mais silencioso da propria fala para servir de ambiente."""
    if gl:
        g = max(gl, key=lambda g: g[1]); a, b = int(g[2]), int(g[3])
        m = (b - a) // 4
        seg = x[a + m:b - m]
        if len(seg) > int(0.04 * sr): return seg
    w = int(0.08 * sr)
    if len(x) < w * 2: return np.zeros(w, np.float32)
    best = min(range(0, len(x) - w, w // 2), key=lambda i: np.abs(x[i:i + w]).mean())
    return x[best:best + w]

def preencher(tom, n, sr):
    """Loop do ambiente com crossfade de 30 ms e leve variacao de ganho (nao soa repetido)."""
    if n <= 0: return np.zeros(0, np.float32)
    if np.abs(tom).max() < 1e-5: return np.zeros(n, np.float32)
    cf = min(int(0.03 * sr), len(tom) // 3); out = np.zeros(0, np.float32); rng = np.random.default_rng(7)
    while len(out) < n + cf:
        p = tom[::-1] if rng.random() < .5 else tom
        p = p * (0.85 + 0.3 * rng.random())
        if len(out) == 0: out = p.copy(); continue
        r = np.linspace(0, 1, cf)
        out = np.concatenate([out[:-cf], out[-cf:] * (1 - r) + p[:cf] * r, p[cf:]])
    return out[:n].astype(np.float32)

def ajustar(dub_path, ref_path, folga=0.25):
    y, sr = sf.read(str(dub_path), dtype="float32"); y = mono(y)
    x, srx = sf.read(str(ref_path), dtype="float32"); x = mono(x)
    falta = len(x) / srx - len(y) / sr
    if falta < folga: return 0.0
    go = sorted(gaps(x, srx), key=lambda g: -g[1]); gd = gaps(y, sr)
    tom = ar(y, sr, gd)
    inserts = []  # (posicao_amostra, segundos)
    restante = falta
    for gdub, gorig in zip(sorted(gd, key=lambda g: -g[1]), go):
        add = min(max(gorig[1] - gdub[1], 0), restante)
        if add >= 0.05: inserts.append((int(gdub[0]), add)); restante -= add
    if restante > 0.05:
        # sem pausa correspondente: distribui entre as pausas existentes, senao respiro no fim
        if gd and not inserts:
            for g in gd:
                inserts.append((int(g[0]), restante / len(gd)))
            restante = 0
    partes = []; last = 0
    for pos, s in sorted(inserts):
        partes += [y[last:pos], preencher(tom, int(s * sr), sr)]; last = pos
    partes.append(y[last:])
    if restante > 0.05: partes.append(preencher(tom, int(restante * sr), sr))
    z = np.concatenate(partes)
    sf.write(str(dub_path), z, sr, subtype="PCM_16")
    return falta

if __name__ == "__main__":
    d = Path(sys.argv[1])
    for f in sorted(d.glob("*.wav")):
        r = d / "ref" / f.name
        if r.exists():
            a = ajustar(f, r)
            if a: print(f"{f.name[:45]:45} +{a:.2f}s", flush=True)
