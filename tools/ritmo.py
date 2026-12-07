"""Mede o descompasso DENTRO da fala: quadros de 20 ms em que o ator original fala e a dublagem esta calada
(boca mexendo sem som) ou o contrario (som com a boca parada). Inicio/fim certos nao bastam.
Uso: python ritmo.py <pasta_dub> [...]  -> lista as piores e grava <pasta>/ritmo.json {arquivo: descompasso_em_segundos}
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parent)); import sincro

FR = 0.02

def ativo(p):
    y, sr = sf.read(str(p), dtype="float32"); y = sincro.mono(y)
    h = int(FR * sr); n = len(y) // h
    e = 20 * np.log10(np.sqrt((y[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
    a = e > max(e.max() - 30, -45)
    # pausas de ate 120 ms contam como fala (respiracao entre palavras)
    k = int(0.12 / FR); idx = np.flatnonzero(a)
    for i, j in zip(idx[:-1], idx[1:]):
        if 1 < j - i <= k: a[i:j] = True
    return a

def descompasso(dub, ref):
    a, b = ativo(ref), ativo(dub); n = min(len(a), len(b)); a, b = a[:n], b[:n]
    return float((a & ~b).sum() * FR), float((~a & b).sum() * FR), float(a.sum() * FR)

if __name__ == "__main__":
    for pasta in map(Path, sys.argv[1:]):
        res = {}
        for w in sorted(pasta.glob("*.wav")):
            r = pasta / "ref" / w.name
            if r.exists():
                mudo, sobra, fala = descompasso(w, r); res[w.name] = dict(mudo=round(mudo, 2), sobra=round(sobra, 2), fala=round(fala, 2))
        (pasta / "ritmo.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        piores = sorted(res.items(), key=lambda kv: -(kv[1]["mudo"] + kv[1]["sobra"]))
        ruins = [k for k, v in res.items() if v["mudo"] + v["sobra"] > max(0.6, 0.25 * v["fala"])]
        print(pasta.name, len(res), "falas;", len(ruins), "com descompasso grande")
        for k, v in piores[:15]: print("  ", k[-40:], v)
