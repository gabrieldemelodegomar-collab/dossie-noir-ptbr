"""Titulos dos casos em PT-BR (cartela "UPON REFLECTION" que aparece ao abrir cada caso).

Ficam em ui_streamed_textures.big.pc, entradas 874..899 (DDS DXT5 1024x512, guardadas de cabeca para baixo).
Refaz cada uma no mesmo estilo (letra condensada branca, relevo cinza, inclinada) e troca SO esses bytes
numa copia do pacote original (mesmo tamanho -> tabela do pacote intacta). Nunca usa o pacote da Tribo.

Uso: python titulos.py [--previa]   -> build/ui_streamed_textures.big.pc (+ previas em build/titulos/)
"""
import io, json, struct, sys, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent)); import bigpc

ROOT = Path(__file__).resolve().parent.parent
LIMPO = ROOT / "backup" / "limpos" / "ui_streamed_textures.big.pc"
SAIDA = ROOT / "build" / "ui_streamed_textures.big.pc"
FONTE = "C:/Windows/Fonts/bahnschrift.ttf"
CASOS = ["AA001", "AA002", "AA003", "AA004", "AA005", "AA006", "AH001", "AH002", "AH003", "AH004", "AH005", "AH006",
         "AT001", "AT002", "AT003", "AT004", "AT005", "AV001", "AV002", "AV003", "AV004", "AV005",
         "PT003", "PT005", "PT006", "PT007"]          # na ordem das entradas 874..899 (conferido nas imagens)
PRIMEIRA = 874
S = 2                                               # desenha em 2x e reduz (bordas suaves)


def nomes():
    n = {}
    for arq in ("00_tribo_root.json", "ui_menus.json"):      # ui_menus (meus ajustes) tem prioridade
        p = ROOT / "traducao" / arq
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            n.update({k[:-10]: v.strip() for k, v in d.items() if k.endswith("_CASE_NAME")})
    return n


def linhas(txt, fnt, larg_max):
    w = txt.split()
    if fnt.getlength(txt) <= larg_max or len(w) == 1: return [txt]
    melhor = min(range(1, len(w)), key=lambda i: max(fnt.getlength(" ".join(w[:i])), fnt.getlength(" ".join(w[i:]))))
    return [" ".join(w[:melhor]), " ".join(w[melhor:])]


def cartela(titulo):
    W, H = 1024 * S, 512 * S
    tam = 190 * S
    fnt = ImageFont.truetype(FONTE, tam); fnt.set_variation_by_name("Bold Condensed")
    ls = linhas(titulo, fnt, 760 * S)
    ls[0] = "\u201c" + ls[0]; ls[-1] = ls[-1] + "\u201d"
    alt = int(tam * 0.98)
    lw = [fnt.getlength(l) for l in ls]
    big = Image.new("RGBA", (int(max(lw)) + 80 * S, alt * len(ls) + 120 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    prof = 9 * S                                      # relevo cinza para baixo/direita
    for i, l in enumerate(ls):
        x = (big.width - lw[i]) / 2; y = 30 * S + i * alt
        for k in range(prof, 0, -1):
            c = int(70 + 50 * (1 - k / prof))
            d.text((x + k * 0.55, y + k), l, font=fnt, fill=(c, c, c, 255))
        d.text((x, y), l, font=fnt, fill=(236, 236, 234, 255))
    # inclinacao do original: linha de base sobe ~0,18 para a direita, verticais pendem ~0,07 para a direita
    a, b = 0.0, -0.18
    M = np.array([[1, -a, 0], [b, 1, 0], [0, 0, 1]], float)      # entrada -> saida
    w0, h0 = big.size
    cantos = M @ np.array([[0, 0, 1], [w0, 0, 1], [0, h0, 1], [w0, h0, 1]], float).T
    mn = cantos[:2].min(1); mx = cantos[:2].max(1)
    M[:2, 2] = -mn; ow, oh = (mx - mn).astype(int) + 1
    inv = np.linalg.inv(M)
    sk = big.transform((ow, oh), Image.AFFINE, tuple(inv[:2].ravel()), Image.BICUBIC)
    sk = sk.crop(sk.getbbox())
    esc = min((W - 120 * S) / sk.width, (H - 70 * S) / sk.height, 1.35)
    sk = sk.resize((int(sk.width * esc), int(sk.height * esc)), Image.LANCZOS)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(sk, ((W - sk.width) // 2, (H - sk.height) // 2))
    return out.resize((1024, 512), Image.LANCZOS)


def dxt5(im, cab):
    b = io.BytesIO(); im.save(b, "DDS", pixel_format="DXT5")
    dados = b.getvalue()[-(1024 * 512):]              # so os blocos comprimidos (sem mipmaps)
    return cab + dados


def main():
    previa = "--previa" in sys.argv
    nm = nomes(); pv = ROOT / "build" / "titulos"; pv.mkdir(parents=True, exist_ok=True)
    f = open(LIMPO, "rb"); tab = bigpc.read_table(f); trocas = []
    for j, caso in enumerate(CASOS):
        e = tab[PRIMEIRA + j]; orig, seg = bigpc.read_entry(f, e)
        assert seg and e["s1"] == 0x70 and orig[0xc4:0xc8] == b"DXT5" and len(orig) == 0x70 + 128 + 1024 * 512, caso
        im = cartela(nm[caso].upper())
        fundo = Image.new("RGBA", im.size, (28, 52, 80, 255)); fundo.alpha_composite(im)
        fundo.convert("RGB").save(pv / f"{caso}.png")
        novo = dxt5(im.transpose(Image.FLIP_TOP_BOTTOM), orig[:0x70 + 128])
        assert len(novo) == len(orig)
        trocas.append((e["off"], novo)); print(caso, nm[caso])
    import jornais; jn = jornais.jornais(f, tab); print("jornais:", len(jn))
    f.close()
    if previa: return
    novos = {PRIMEIRA + j: novo for j, (_, novo) in enumerate(trocas)}; novos.update(jn)
    reempacotar(LIMPO, SAIDA, novos)
    print("ok ->", SAIDA)


def segmento(raw, s1):
    """Igual ao original: envelope (s1 bytes) num bloco com marca 0x10, imagem em blocos de 128 KB com 0x11."""
    partes = [(raw[:s1], 0x10)] + [(raw[i:i + 0x20000], 0x11) for i in range(s1, len(raw), 0x20000)]
    blocos = []
    for dado, fl in partes:
        c = zlib.compressobj(9, zlib.DEFLATED, -15); comp = c.compress(dado) + c.flush()
        blocos.append((comp + b"\x00" * (-len(comp) % 16), fl))
    cab = b"sges" + struct.pack("<HHI", 7, len(blocos), 0)
    for comp, fl in blocos:
        cab += struct.pack("<HBB", len(comp) & 0xFFFF, fl, len(comp) >> 16)
    cab += b"\x00" * (-len(cab) % 16)
    return cab + b"".join(c for c, _ in blocos)


def reempacotar(src, dst, novos):
    with open(src, "rb") as f, open(dst, "wb") as o:
        tab = bigpc.read_table(f); nt = []
        f.seek(0, 2); fim = f.tell(); f.seek(fim - 4); tini = fim - struct.unpack("<I", f.read(4))[0]
        prox = [e["off"] for e in tab[1:]] + [tini]
        for i, (e, nx) in enumerate(zip(tab, prox)):
            disco = e["s3"] or (e["s1"] + e["s2"]); pos = o.tell(); assert pos % 16 == 0
            if i in novos:
                blob = segmento(novos[i], e["s1"]); o.write(blob)
                nt.append((e["hash"], pos >> 4, e["s1"], len(novos[i]) - e["s1"], len(blob)))
            else:
                f.seek(e["off"]); o.write(f.read(disco)); nt.append((e["hash"], pos >> 4, e["s1"], e["s2"], e["s3"]))
                f.seek(e["off"] + disco); o.write(f.read(nx - e["off"] - disco))
            if nx != tini: o.write(b"X" * (-o.tell() % 16))
        tb = struct.pack("<2I", 3, len(nt)) + b"".join(struct.pack("<5I", *r) for r in nt)
        o.write(tb + struct.pack("<I", len(tb) + 4))
    # confere: tudo le de volta e as entradas nao trocadas sao identicas
    with open(src, "rb") as a, open(dst, "rb") as b:
        ta, tb2 = bigpc.read_table(a), bigpc.read_table(b); assert len(ta) == len(tb2)
        for i, (x, y) in enumerate(zip(ta, tb2)):
            da, db = bigpc.read_entry(a, x)[0], bigpc.read_entry(b, y)[0]
            assert (db == novos[i]) if i in novos else (da == db), i


if __name__ == "__main__":
    main()
