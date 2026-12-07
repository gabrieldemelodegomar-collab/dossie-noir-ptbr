"""Catalogo de TODAS as imagens dos pacotes de objetos (cada entrada trM# pode ter varias DDS).
Saida: build/catalogo/<pac>_<entrada>_<k>_<w>x<h>.jpg (miniaturas) + catalogo.json com posicao de cada DDS.
Uso: python catalogo_docs.py props.high  |  props
"""
import io, json, struct, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE)); import bigpc
pac = sys.argv[1]; src = ROOT / "backup" / "limpos" / f"{pac}.big.pc"; out = ROOT / "build" / "catalogo"; out.mkdir(parents=True, exist_ok=True)
tag = "h" if pac == "props.high" else "p"
f = open(src, "rb"); tab = bigpc.read_table(f); cat = []
for i, e in enumerate(tab):
    try: d, seg = bigpc.read_entry(f, e)
    except Exception: continue
    p = 0; k = 0
    while (p := d.find(b"DDS ", p)) >= 0:
        try:
            h, w = struct.unpack_from("<II", d, p + 12); fmt = d[p + 84:p + 88].decode("latin1")
            if w * h >= 256 * 256 and fmt in ("DXT1", "DXT5", "DXT3"):
                im = Image.open(io.BytesIO(d[p:])).convert("RGB").transpose(Image.FLIP_TOP_BOTTOM); im.thumbnail((256, 256))
                nome = f"{tag}_{i:05d}_{k}_{w}x{h}.jpg"; im.save(out / nome, quality=80)
                cat.append(dict(pac=pac, entrada=i, k=k, pos=p, w=w, h=h, fmt=fmt, arq=nome))
        except Exception: pass
        p += 4; k += 1
(out / f"catalogo_{tag}.json").write_text(json.dumps(cat, indent=0), encoding="utf-8")
print(pac, len(tab), "entradas,", len(cat), "imagens")
