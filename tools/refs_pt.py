"""Referencias de voz EM PORTUGUES por personagem (escolha do Gabriel no teste de pronuncia: versao C).

O OmniVoice copia o jeito de falar da referencia. Com a fala original em ingles, o portugues sai "de gringo".
Usando como referencia uma fala do proprio personagem ja dublada em portugues, o timbre fica e o ingles sai.
Escolhe, de todos os dub/*/relatorio.json, a melhor fala de cada personagem (acerto >= 0,97, 3,5-9 s de voz)
e grava so o trecho falado em dub/_refs_pt/<personagem>.wav + refs.json {personagem: {wav, texto, origem}}.
Uso: python refs_pt.py   (rodar com o Python do projeto)
"""
import json, re, sys
from pathlib import Path
import soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parent)); import sincro

ROOT = Path(__file__).resolve().parent.parent; DUB = ROOT / "dub"; OUT = DUB / "_refs_pt"


def falante(nome):
    """'93c422a3_pt006_01_15_phelps_smith' -> 'phelps'; 'global_patrolmandunn_partner' -> 'patrolmandunn'."""
    n = re.sub(r"^[0-9a-f]{8}_", "", Path(nome).stem.lower())
    t = n.split("_")
    if t[0] == "global": return t[1] if len(t) > 1 else None
    return t[3] if len(t) > 3 else None


def main(lote=None):
    """lote=None: biblioteca geral (dub/_refs_pt). lote='pt006': so as falas daquele lote, gravadas em dub/pt006/ref_pt
    (mesmo caso = mesma gravacao do ator; tem prioridade no dublar.py)."""
    out = DUB / lote / "ref_pt" if lote else OUT
    out.mkdir(exist_ok=True); melhor = {}
    fontes = [DUB / lote / "relatorio.json"] if lote else DUB.glob("*/relatorio.json")
    for rp in fontes:
        if rp.parent.name.startswith("_"): continue
        for arq, v in json.loads(rp.read_text(encoding="utf-8")).items():
            quem = falante(arq); acc = (v.get("escolhida") or {}).get("acerto")
            if not quem or acc is None or acc < 0.97: continue
            d = v.get("dur_orig") or 0
            if not 3.5 <= d <= 9: continue
            wav = rp.parent / (Path(arq).stem + ".wav")
            if not wav.exists(): continue
            nota = acc - abs(d - 6) / 20                                  # bem entendida e perto de 6 s de voz
            if quem not in melhor or nota > melhor[quem][0]:
                melhor[quem] = (nota, wav, v["texto"])
    refs = {}
    for quem, (nota, wav, texto) in sorted(melhor.items()):
        x, sr = sf.read(str(wav), dtype="float32")
        if x.ndim > 1: x = x.mean(1)
        a, b, _ = sincro.span(wav)
        dst = out / f"{quem}.wav"; sf.write(str(dst), x[max(0, int((a - 0.05) * sr)):int((b + 0.15) * sr)], sr, subtype="PCM_16")
        refs[quem] = dict(wav=str(dst), texto=texto, origem=str(wav.relative_to(ROOT)))
    (out / "refs.json").write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(refs), "personagens com referencia em portugues")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--lote") + 1] if "--lote" in sys.argv else None)
