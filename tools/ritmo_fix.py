"""Acerta o RITMO dentro da fala (boca do personagem x voz dublada).

O encaixe antigo (sincro.posicionar) so garante inicio e fim. Se o ator fala "frase A ... [pausa] ... frase B" e a
dublagem pausa em outro lugar, a boca mexe sem som. Aqui:
  1. acha os trechos falados do original (ilhas de voz separadas por pausas >= 0,25 s);
  2. divide o texto em PT no mesmo numero de pedacos (de preferencia em virgula/ponto, proporcional ao tempo);
  3. gera cada pedaco com a duracao do trecho original (mesma referencia de voz da versao C);
  4. coloca cada pedaco no instante em que o ator fala aquele trecho.
So troca a fala se o descompasso cair e o ouvido ainda entender o texto (>= 0,85).
Uso: python ritmo_fix.py <pasta_dub> [--todas] [arquivo ...]   (sem --todas: so as com descompasso grande)
"""
import json, re, shutil, sys, tempfile, os
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np, soundfile as sf

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import dublar, sincro, pausas, ritmo, numeros

FR = ritmo.FR


def ilhas(ref):
    """Trechos falados do original: [(ini, fim)] em segundos."""
    a = ritmo.ativo(ref); idx = np.flatnonzero(a)
    if not len(idx): return []
    out = []; ini = idx[0]; ant = idx[0]
    for j in idx[1:]:
        if (j - ant) * FR >= 0.25: out.append([ini * FR, (ant + 1) * FR]); ini = j
        ant = j
    out.append([ini * FR, (ant + 1) * FR])
    out = [o for o in out if o[1] - o[0] >= 0.12] or out
    while len(out) > 6:                                   # no maximo 6 pedacos: junta a menor pausa
        g = int(np.argmin([out[i + 1][0] - out[i][1] for i in range(len(out) - 1)]))
        out[g] = [out[g][0], out[g + 1][1]]; del out[g + 1]
    return out


def dividir(texto, pesos):
    """Divide o texto em len(pesos) pedacos, cortes proporcionais aos pesos, preferindo pontuacao."""
    pal = texto.split()
    n = len(pesos)
    if n <= 1 or len(pal) < n: return [texto]
    tot = sum(len(p) + 1 for p in pal); acum = np.cumsum([len(p) + 1 for p in pal])   # fim de cada palavra
    alvo = np.cumsum(pesos)[:-1] / sum(pesos) * tot
    cortes = []; ult = 0
    for i, t in enumerate(alvo):
        melhor = None
        for j in range(ult + 1, len(pal) - (n - 1 - i)):          # corte depois da palavra j-1
            dist = abs(acum[j - 1] - t) / tot
            pont = 0 if re.search(r"[,.;:!?…—-]$", pal[j - 1]) else 0.12
            s = dist + pont
            if melhor is None or s < melhor[0]: melhor = (s, j)
        if melhor is None: return [texto]                      # sem lugar para cortar: o chamador junta trechos
        cortes.append(melhor[1]); ult = melhor[1]
    partes = []; a = 0
    for c in cortes + [len(pal)]: partes.append(" ".join(pal[a:c])); a = c
    return partes


def _fala_util(y, sr):
    a, b = sincro._span_arr(y, sr); m = int(0.03 * sr)
    return y[max(0, int(a * sr) - m): min(len(y), int(b * sr) + m)]


def montar(ref, pedacos, saida):
    """pedacos: [(ini, fim, audio, sr)] -> arquivo do tamanho do original, cada pedaco no seu lugar."""
    x, sr = sf.read(str(ref), dtype="float32"); x = sincro.mono(x)
    out = np.zeros(len(x), np.float32)
    tom = pausas.ar(x, sr, pausas.gaps(x, sr))
    if np.abs(tom).max() > 1e-5:
        h = int(FR * sr); n = len(x) // h
        piso = np.percentile(np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)), 10) if n > 4 else 0.0
        rt = np.sqrt((tom ** 2).mean()) + 1e-9
        out[:] = pausas.preencher(tom * min(0.5, 0.8 * piso / rt), len(out), sr)
    fim_ant = 0
    for k, (ini, fim, y, sry) in enumerate(pedacos):
        y = sincro._resample(sincro.mono(y), sry, sr); y = _fala_util(y, sr)
        caber = (fim - ini) + 0.06
        fator = len(y) / sr / caber
        if abs(fator - 1) > 0.02: y = sincro._tempo(y, sr, float(np.clip(fator, 0.8, 1.2)))
        p = max(int((ini - 0.03) * sr), fim_ant)
        if k == len(pedacos) - 1 and p + len(y) > len(x): p = max(fim_ant, len(x) - len(y))
        f = min(int(0.01 * sr), len(y) // 4)
        if f > 0:
            y = y.copy(); r = np.linspace(0, 1, f); y[:f] *= r; y[-f:] *= r[::-1]
        y = y[:max(0, len(x) - p)]
        out[p:p + len(y)] += y; fim_ant = p + len(y)
    sf.write(str(saida), np.clip(out, -1, 1), sr, subtype="PCM_16")


def corrigir(pasta, arq, info, seed=5100):
    nome = Path(arq).stem; ref = pasta / "ref" / (nome + ".wav"); atual = pasta / (nome + ".wav")
    texto = info.get("voz") or info["texto"]
    rp = dublar.ref_pt(pasta, arq)
    if rp: ref_voz, ref_txt = Path(rp["wav"]), rp["texto"]
    else: ref_voz, ref_txt = ref, info.get("original", "")
    O = ilhas(ref)
    if not O: return None
    while True:
        partes = dividir(texto, [b - a for a, b in O])
        curto = len(partes) < len(O) or any(len(p.split()) < 3 or len(p) < 12 for p in partes)
        if len(O) == 1 or not curto: break
        # pedaco de 1-2 palavras sai mal falado: junta o trecho mais curto com o vizinho de menor pausa
        i = int(np.argmin([b - a for a, b in O]))
        if i == 0: j = 0
        elif i == len(O) - 1: j = i - 1
        else: j = i - 1 if O[i][0] - O[i - 1][1] <= O[i + 1][0] - O[i][1] else i
        O[j] = [O[j][0], O[j + 1][1]]; del O[j + 1]
    if len(partes) < len(O): O = [[O[0][0], O[-1][1]]]; partes = [texto]
    td = pasta / "var" / "ritmo"; td.mkdir(parents=True, exist_ok=True)
    pedacos = []
    for i, ((a, b), t) in enumerate(zip(O, partes)):
        import hashlib
        f = td / f"{nome}_r{i}_{hashlib.md5(f'{t}|{max(b - a, 0.3, len(t) / 15):.2f}|{seed}'.encode()).hexdigest()[:8]}.wav"
        if not f.exists():
            campos = dict(text=t, language="pt", num_step=48, duration=round(max(b - a, 0.3, len(t) / 15), 2), seed=seed + i,
                          denoise="true", postprocess_output="true", wav_bits="16", ref_text=ref_txt)
            f.write_bytes(dublar.post("/generate", campos, {"ref_audio": (ref_voz.name, ref_voz.read_bytes())}))
        y, sr = sf.read(str(f), dtype="float32"); pedacos.append((a, b, y, sr))
    novo = td / f"{nome}_novo.wav"; montar(ref, pedacos, novo)
    ouviu = dublar.ouvir(novo); acc = SequenceMatcher(None, dublar.norm(texto), dublar.norm(numeros.falar(ouviu))).ratio()
    m0, s0, fala = ritmo.descompasso(atual, ref); m1, s1, _ = ritmo.descompasso(novo, ref)
    return dict(novo=novo, acerto=round(acc, 3), ouviu=ouviu, antes=round(m0 + s0, 2), depois=round(m1 + s1, 2),
                fala=round(fala, 2), pedacos=partes)


def ruim(v):
    return v["mudo"] + v["sobra"] > max(0.6, 0.25 * v["fala"])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pasta = Path(args[0]); pick = set(args[1:])
    rep_p = pasta / "relatorio.json"; rep = json.loads(rep_p.read_text(encoding="utf-8"))
    rit = {}
    for w in sorted(pasta.glob("*.wav")):
        r = pasta / "ref" / w.name
        if r.exists():
            m, s, f = ritmo.descompasso(w, r); rit[w.name] = dict(mudo=m, sobra=s, fala=f)
    bk = pasta / "var" / "antes_ritmo"; bk.mkdir(parents=True, exist_ok=True)
    trocadas = 0; alvo = 0
    for arq, info in rep.items():
        w = Path(arq).stem + ".wav"
        if w not in rit: continue
        if pick and w not in pick and arq not in pick: continue
        if not pick and "--todas" not in sys.argv and not ruim(rit[w]): continue
        alvo += 1
        try:
            r = corrigir(pasta, arq, info)
        except Exception as ex:
            print("ERRO", w, ex, flush=True); continue
        if not r: continue
        antes_acc = (info.get("escolhida") or {}).get("acerto") or 1.0
        ok = r["acerto"] >= min(0.85, antes_acc - 0.03) and r["depois"] < r["antes"] - 0.15
        print(("TROCA " if ok else "mantem"), w[-40:], "descompasso", r["antes"], "->", r["depois"], "acerto", r["acerto"],
              "|", " / ".join(r["pedacos"]), "| ouviu:", r["ouviu"], flush=True)
        if ok:
            if not (bk / w).exists(): shutil.copyfile(pasta / w, bk / w)
            shutil.copyfile(r["novo"], pasta / w); trocadas += 1
            info["ritmo"] = dict(antes=r["antes"], depois=r["depois"], acerto=r["acerto"], pedacos=r["pedacos"])
            rep_p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("FIM", pasta.name, "corrigidas", trocadas, "de", alvo)


if __name__ == "__main__":
    main()
