"""Dublagem PT-BR com OmniVoice (VoiceStudio :3900).
Referencia de voz = a propria fala original em ingles (copia timbre E emocao daquela fala).
Duracao-alvo = duracao da fala original (cabe na animacao facial).

Uso: python dublar.py <pasta_audio_orig> <traducao.json> <saida> [nome ...]
Rodar com o Python do projeto (DOSSIE_PYTHON) (numpy, soundfile).
"""
import os
import json, re, sys, subprocess, uuid, urllib.request, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parent)); import pausas, numeros, sincro, sotaque
from refs_pt import falante

API = "http://127.0.0.1:3900"
OUVIDO = "http://127.0.0.1:3901"  # tools/ouvido.py (Parakeet na CPU): escuta sem ocupar a GPU

MOTOR = "http://127.0.0.1:3902"   # tools/motor_voz.py (OmniVoice em lote): varias falas por passada na GPU

def _vivo(url):
    try:
        urllib.request.urlopen(url, timeout=2); return True
    except Exception:
        return False

def _base(path):
    if path.startswith("/v1/audio/transcriptions"):
        if _vivo(OUVIDO): return OUVIDO
    elif path.startswith("/generate"):
        if _vivo(MOTOR): return MOTOR
    return API
FF = os.environ.get("DOSSIE_FFMPEG", "ffmpeg")
NV = 4  # variantes por fala
ROOT = Path(__file__).resolve().parent.parent

def post(path, fields, files):
    b = uuid.uuid4().hex; body = b""
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, (fn, data) in files.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + data + b"\r\n"
    body += f"--{b}--\r\n".encode()
    req = urllib.request.Request(_base(path) + path, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return urllib.request.urlopen(req, timeout=900).read()

def limpa(t):  # tira marcas de tempo [3s], [BR], {audioonly}
    t = re.sub(r"\[[0-9.]+s\]", " ", t); t = t.replace("[BR]", " ")
    t = re.sub(r"\[[^\]]*\]", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def norm(t):
    t = unicodedata.normalize("NFD", t.lower()); t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t).split()

def mp3_to_wav(src, dst):
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", "24000", str(dst)], check=True)

def ouvir(p):
    r = json.loads(post("/v1/audio/transcriptions", {"language": "pt", "response_format": "json"}, {"file": (p.name, p.read_bytes())}))
    return r.get("text", "")

def chave_completa(nome30, chaves):
    n = nome30.lower()
    c = [k for k in chaves if k.lower().startswith(n)]
    if c: return min(c, key=len)
    c = [k for k in chaves if n.startswith(k.lower())]  # nome com sufixo extra (ex.: "-mp3te")
    return max(c, key=len) if c else None

def segmentos(t):
    """'[3s]abc [0.5s][2s]def' -> [('fala',3,'abc'),('pausa',0.5,''),('fala',2,'def')]"""
    toks = re.split(r"(\[[0-9.]+s\])", t.replace("[BR]", " ")); out = []; pend = None
    for tk in toks:
        m = re.fullmatch(r"\[([0-9.]+)s\]", tk)
        if m:
            if pend is not None: out.append(("pausa", pend, ""))
            pend = float(m.group(1))
        elif tk.strip():
            out.append(("fala", pend or 0, re.sub(r"\s+", " ", tk).strip())); pend = None
    return out

def ref_pt(out, nome):
    """Referencia em portugues do personagem (versao C, escolhida pelo Gabriel): primeiro a do proprio lote
    (dub/<lote>/ref_pt), senao a da biblioteca geral (dub/_refs_pt). None = usa o original em ingles."""
    quem = falante(nome)
    for rj in (out / "ref_pt" / "refs.json", ROOT / "dub" / "_refs_pt" / "refs.json"):
        if quem and rj.exists():
            r = json.loads(rj.read_text(encoding="utf-8")).get(quem)
            if r and Path(r["wav"]).exists(): return r
    return None

def gerar_em_partes(texto_pt_bruto, texto_en_bruto, ref, f, rp=None):
    """Fala longa: gera trecho a trecho com a fatia correspondente do original como referencia
    (ou, com rp, sempre a referencia em portugues do personagem)."""
    sp, se = segmentos(texto_pt_bruto), segmentos(texto_en_bruto)
    fp = [s for s in sp if s[0] == "fala"]; fe = [s for s in se if s[0] == "fala"]
    if len(fp) != len(fe) or len(fp) < 2 or any(s[1] <= 0 for s in fe):
        return False
    x, sr = sf.read(str(ref), dtype="float32"); t = 0.0; partes = []; i = 0
    for kind, d, _ in se:
        if kind == "pausa":
            partes.append(np.zeros(int(d * sr), np.float32)); t += d; continue
        a, b = int(t * sr), int(min(len(x), (t + d) * sr)); t += d
        fat = f.with_name(f.stem + f"_ref{i}.wav"); sf.write(str(fat), x[a:b], sr)
        if rp: fat = Path(rp["wav"])
        tmp = f.with_name(f.stem + f"_p{i}.wav")
        if not tmp.exists():
            tmp.write_bytes(post("/generate", dict(text=numeros.falar(fp[i][2]), language="pt", ref_text=rp["texto"] if rp else fe[i][2], num_step=48,
                                 duration=round(d, 2), seed=4200, denoise="true", postprocess_output="true", wav_bits="16"),
                                 {"ref_audio": (fat.name, fat.read_bytes())}))
        y, sr2 = sf.read(str(tmp), dtype="float32")
        if y.ndim > 1: y = y.mean(1)
        if sr2 != sr:
            y = np.interp(np.linspace(0, len(y), int(len(y) * sr / sr2), endpoint=False), np.arange(len(y)), y).astype(np.float32)
        partes.append(y); i += 1
    sf.write(str(f), np.concatenate(partes), sr, subtype="PCM_16")
    return True

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; rapido = "--rapido" in sys.argv
    orig, trj, out = Path(args[0]), Path(args[1]), Path(args[2]); pick = set(args[3:])
    pt = json.loads(trj.read_text(encoding="utf-8"))
    ov_p = ROOT / "traducao" / "fala_pronuncia.json"  # texto so para a voz (numeros por extenso etc.)
    fala = json.loads(ov_p.read_text(encoding="utf-8")) if ov_p.exists() else {}
    from mapear_asr import textos_en   # root.atb + cases.big.pc original + fonte/*.json
    en = textos_en()
    idx = json.loads((orig / "index.json").read_text(encoding="utf-8"))
    (out / "ref").mkdir(parents=True, exist_ok=True); (out / "var").mkdir(exist_ok=True)
    rep_p = out / "relatorio.json"; rep = json.loads(rep_p.read_text(encoding="utf-8")) if rep_p.exists() else {}
    for it in idx:
        key = it.get("key") or chave_completa(it["name"], list(pt))
        if key not in pt: continue
        if not key or (pick and it["name"] not in pick and key not in pick):
            continue
        feito = (out / (it["file"][:-4] + ".wav")).exists()
        conferido = rep.get(it["file"], {}).get("escolhida", {}).get("acerto") is not None
        if feito and not pick and (rapido or conferido):
            continue  # ja dublada (e conferida, no modo normal)
        texto = numeros.falar(limpa(fala[key]) if key in fala else limpa(pt[key])); ref_txt = limpa(en.get(key, ""))
        if not texto or not ref_txt:
            continue
        voz = texto   # versao C: texto normal (a troca "sempri/nomi" fazia o motor ler em ingles); o sotaque sai da referencia em PT
        rp = None if "--ref-en" in sys.argv else ref_pt(out, it["file"])
        ref = out / "ref" / (it["file"][:-4] + ".wav")
        if not ref.exists(): mp3_to_wav(orig / it["file"], ref)
        dur = sf.info(str(ref)).duration                     # tamanho do arquivo original
        on_o, off_o, _ = sincro.span(ref); alvo = max(off_o - on_o, 0.3)   # so o trecho em que o ator fala
        res = []
        for k in range(1 if rapido else NV):
            d = round(alvo * (1.0, 0.95, 1.05, 1.0)[k], 2)   # fala do tamanho da fala original, nao do arquivo
            f = out / "var" / f"{it['file'][:-4]}-{k+1}.wav"
            if not f.exists() and dur > 15 and gerar_em_partes(pt[key] if key not in fala else fala[key], en.get(key, ""), ref, f, rp):
                pass
            if not f.exists():
                campos = dict(text=voz, language="pt", num_step=48, duration=d,
                              seed=4200 + 71 * k, denoise="true", postprocess_output="true", wav_bits="16")
                if rp:
                    campos["ref_text"] = rp["texto"]; ref_voz = Path(rp["wav"])
                else:
                    ref_voz = ref
                    if dur <= 19.5:
                        campos["ref_text"] = ref_txt  # acima de 20 s o VoiceStudio escolhe o melhor trecho sozinho
                try:
                    f.write_bytes(post("/generate", campos, {"ref_audio": (ref_voz.name, ref_voz.read_bytes())}))
                except Exception as ex:
                    print("ERRO", it["name"], ex, flush=True); continue
            sv = sincro.span(f); real = sv[1] - sv[0]
            if rapido:  # so gera; o crivo roda depois, de uma vez
                res.append(dict(k=k+1, dur=round(real, 2), acerto=None, ouviu=None)); print(it["name"], "gerada", round(real, 2), "/", round(alvo, 2), flush=True)
                break
            hyp = ouvir(f); acc = SequenceMatcher(None, norm(texto), norm(hyp)).ratio()
            res.append(dict(k=k+1, dur=round(real, 2), acerto=round(acc, 3), ouviu=hyp))
            print(it["name"], k+1, round(acc, 3), round(real, 2), "/", round(alvo, 2), flush=True)
            cabe = alvo * 0.8 - 0.2 <= real <= alvo * sincro.MAX_ACELERA + 0.1   # o encaixe resolve o resto
            if acc >= .90 and cabe:  # medido em 7.574 falas: acima de 0,90 as outras tentativas quase nunca ganham (media +0,004)
                break
        if not res:
            continue
        best = res[0] if rapido else max(res, key=lambda r: r["acerto"] - abs(r["dur"] - alvo) / max(alvo, 1))
        final = out / (it["file"][:-4] + ".wav")
        # encaixa no tempo do original: comeca quando o ator comeca, termina quando ele termina, mesmo tamanho de arquivo
        best["razao"] = round(sincro.posicionar(out / "var" / f"{it['file'][:-4]}-{best['k']}.wav", ref, final), 3)
        rep[it["file"]] = dict(chave=key, texto=texto, voz=voz, sotaque="C", ref_voz=(rp or {}).get("origem", "original em ingles"), original=ref_txt, dur_orig=round(alvo, 2), arquivo=round(dur, 2),
                               fala_orig=[round(on_o, 2), round(off_o, 2)], sincro=1, escolhida=best, variantes=res)
        rep_p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("FIM")

if __name__ == "__main__":
    main()
