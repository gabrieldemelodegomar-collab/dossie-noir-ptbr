"""Passa a sincronizacao nas falas ja dubladas antes do sincro.py.

Para cada fala de dub/<lote>:
- se a voz escolhida cabe no tempo de fala do original (acelerando no maximo 15%): so encaixa (CPU, rapido);
- se nao cabe (foi gerada esticada para o arquivo inteiro): apaga as tentativas para o dublar gerar de novo
  com o tempo certo.
Uso: python ressincronizar.py <pasta_dub> [...]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sincro

for pasta in map(Path, sys.argv[1:]):
    rep_p = pasta / "relatorio.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8")) if rep_p.exists() else {}
    enc = refaz = 0
    for w in sorted(pasta.glob("*.wav")):
        nome = w.name; ref = pasta / "ref" / nome
        if not ref.exists(): continue
        r = rep.get(nome, {})
        if r.get("sincro"): continue
        k = (r.get("escolhida") or {}).get("k", 1)
        var = pasta / "var" / f"{w.stem}-{k}.wav"
        if not var.exists(): var = pasta / "var" / f"{w.stem}-1.wav"
        if not var.exists(): continue
        on_o, off_o, _ = sincro.span(ref); alvo = max(off_o - on_o, 0.2)
        a, b, _ = sincro.span(var); razao = (b - a) / (alvo + 0.06)
        if razao <= sincro.MAX_ACELERA + 0.03:
            sincro.posicionar(var, ref, w)
            if r:
                r["sincro"] = 1; r["fala_orig"] = [round(on_o, 2), round(off_o, 2)]
                r.setdefault("escolhida", {})["razao"] = round(razao, 3)
            enc += 1
        else:
            for v in pasta.glob(f"var/{w.stem}-*.wav"): v.unlink()
            for v in pasta.glob(f"var/{w.stem}_*.wav"): v.unlink()   # trechos de falas longas
            w.unlink(); rep.pop(nome, None); refaz += 1
    rep_p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(pasta.name, "encaixadas", enc, "para gerar de novo", refaz, flush=True)
