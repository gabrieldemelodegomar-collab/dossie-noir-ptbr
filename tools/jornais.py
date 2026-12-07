"""Jornais em PT-BR (ui_streamed_textures.big.pc, entradas 84..97, DDS DXT5 1024x512 de cabeca para baixo).

Refaz a manchete (2 linhas), a data e "DAILY, FIVE CENTS". Corpo do texto (latim falso) e fotos ficam.
jornais(f, tab) -> {indice: bytes_da_entrada}; chamado por titulos.py, que regrava o pacote.
Uso direto: python jornais.py  -> previas em build/jornais/
"""
import io, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FONTE = "C:/Windows/Fonts/bahnschrift.ttf"
MES = ["", "JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]
# indice: (manchete, linha de baixo, (dia da semana, dia, mes, ano))
J = {
    84: ("PSIQUIATRA AFIRMA:", "“A MENTE É A ÚLTIMA FRONTEIRA”", ("SEGUNDA-FEIRA", 23, 12, 1946)),
    85: ("DROGA INUNDA AS RUAS", "POLÍCIA CAÇA CONTRABANDO DE SOBRAS DE GUERRA", ("TERÇA-FEIRA", 17, 1, 1947)),
    86: ("MORFINA DESAPARECIDA", "POLÍCIA: CAPANGAS EM GUERRA PELA DROGA", ("SEGUNDA-FEIRA", 25, 8, 1947)),
    87: ("MICKEY COHEN", "O HERDEIRO DE BUGSY SIEGEL", ("QUARTA-FEIRA", 3, 9, 1947)),
    88: ("PSIQUIATRA DAS ESTRELAS", "PROMETE REVOLUÇÃO NA MENTE HUMANA", ("SEXTA-FEIRA", 10, 1, 1947)),
    89: ("ESCÂNDALO NOS COSTUMES", "PODE CHEGAR AO ALTO ESCALÃO DA POLÍCIA", ("TERÇA-FEIRA", 16, 9, 1947)),
    90: ("ALIENISTA FONTAINE", "AJUDA VETERANOS ABALADOS PELA GUERRA", ("TERÇA-FEIRA", 7, 1, 1947)),
    91: ("HERÓI DA POLÍCIA DESONRADO", "TROCA ESPOSA E FILHOS POR SEDUTORA ALEMÃ", ("TERÇA-FEIRA", 7, 1, 1947)),
    92: ("FAMÍLIA MORRE QUEIMADA", "POLÍCIA VÊ MORTES SUSPEITAS EM INCÊNDIO", ("SEGUNDA-FEIRA", 18, 8, 1947)),
    93: ("CONJUNTO HABITACIONAL EM CHAMAS", "EX-COMBATENTES REVOLTADOS COM CASAS DESTRUÍDAS", ("SEXTA-FEIRA", 19, 9, 1947)),
    94: ("REURBANIZAÇÃO DO SUBÚRBIO", "FUNDO PROMETE 10.000 CASAS NOVAS", ("QUARTA-FEIRA", 24, 9, 1947)),
    95: ("‘CRUZADA CONTRA A CORRUPÇÃO’", "PETERSEN PROMETE LIMPAR A POLÍCIA", ("SEGUNDA-FEIRA", 29, 9, 1947)),
    96: ("“A CARA DO PROGRESSO”", "DIZ O PREFEITO SOBRE O CONSTRUTOR LELAND MONROE", ("TERÇA-FEIRA", 30, 9, 1947)),
    97: ("ALIENISTA FONTAINE", "TRABALHA SEM DESCANSO PELOS ENFERMOS", ("SEGUNDA-FEIRA", 8, 9, 1947)),
}


def _fnt(px, var="Bold Condensed"):
    f = ImageFont.truetype(FONTE, px); f.set_variation_by_name(var); return f


def _linhas_tinta(g, y0, y1, x0, x1):
    """Faixas de linhas com tinta escura (texto) entre y0..y1."""
    tinta = (g[y0:y1, x0:x1] < 105).sum(1) > (x1 - x0) * 0.04
    faixas = []; ini = None
    for i, t in enumerate(list(tinta) + [False]):
        if t and ini is None: ini = i
        if not t and ini is not None:
            if i - ini >= 6: faixas.append((y0 + ini, y0 + i))
            ini = None
    return faixas


def _apagar(im, box, fino=False, papel=None):
    """Cobre o retangulo com papel. Manchete: interpola o papel de cima/baixo. Linha fina (entre filetes pretos):
    usa o tom claro do proprio trecho (o texto miudo e minoria)."""
    x0, y0, x1, y1 = box
    a = np.asarray(im).astype(np.float32)
    if papel is not None:                     # tom do papel ja medido fora das manchetes
        faixa = np.repeat(papel[None, x0:x1], y1 - y0, 0)
    elif fino:
        col = np.percentile(a[y0:y1, x0:x1], 90, axis=0)
        faixa = np.repeat(col[None], y1 - y0, 0)
    else:
        cima = np.percentile(a[max(0, y0 - 12):y0], 85, axis=0); baixo = np.percentile(a[y1:y1 + 12], 85, axis=0)   # ignora filetes pretos
        t = np.linspace(0, 1, y1 - y0)[:, None, None]
        faixa = cima[None, x0:x1] * (1 - t) + baixo[None, x0:x1] * t
    faixa = np.asarray(Image.fromarray(np.clip(faixa, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    rng = np.random.default_rng(x0 * 7 + y0); faixa[..., :3] += rng.normal(0, 4, faixa[..., :3].shape)
    a[y0:y1, x0:x1] = np.clip(faixa, 0, 255)
    return Image.fromarray(a.astype(np.uint8), im.mode)


def _escrever(im, box, txt, cor=(28, 26, 24, 255), var="Bold Condensed"):
    """Texto centralizado ocupando a altura da caixa; aperta na largura se precisar (como o tipografo fazia)."""
    x0, y0, x1, y1 = box
    if any(c in txt for c in "ÁÉÍÓÚÂÊÔÃÕÀ"):              # acento em maiuscula precisa de espaco em cima
        y0 += int((y1 - y0) * 0.14)
    W, H = x1 - x0, y1 - y0
    f = _fnt(100, var); hl, ht, hr, hb = f.getbbox("H")
    f = _fnt(max(4, int(100 * H / (hb - ht))), var)          # altura da MAIUSCULA = altura da linha original
    hl, ht, hr, hb = f.getbbox("H"); l, t, r, b = f.getbbox(txt)
    pad = 4; camada = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(camada).text((pad - l, pad - t), txt, font=f, fill=cor)
    topo_cap = pad + (ht - t)                                   # onde comeca a maiuscula dentro da camada
    if camada.width - 2 * pad > W:                              # aperta na largura, mantendo a altura
        k = W / (camada.width - 2 * pad); camada = camada.resize((int(camada.width * k), camada.height), Image.LANCZOS)
    ox = x0 + (W - camada.width) // 2; oy = y0 - topo_cap
    # tinta levemente irregular, como impressao de jornal
    al = np.asarray(camada).copy(); rng = np.random.default_rng(len(txt))
    al[..., 3] = np.clip(al[..., 3].astype(np.float32) * rng.uniform(0.82, 1.0, al.shape[:2]), 0, 255).astype(np.uint8)
    camada = Image.fromarray(al)
    im.alpha_composite(camada, (ox, max(0, oy)))
    return im


def jornal(img, idx):
    m1, m2, (sem, dia, mes, ano) = J[idx]
    im = img.convert("RGBA"); g = np.asarray(im.convert("L"))
    fx = _linhas_tinta(g, 86, 268, 175, 850)
    assert len(fx) >= 2, (idx, fx)
    (a0, a1), (b0, b1) = fx[0], fx[1]
    b1e = b1
    while b1e < b1 + 10 and (g[b1e, 300:724] < 105).mean() > 0.02: b1e += 1   # so para apagar o pe da linha original
    # largura real das linhas (para nao invadir as margens)
    def lados(y0, y1):
        col = np.flatnonzero((g[y0:y1, 150:874] < 105).sum(0) > 0) + 150
        return int(col[0]), int(col[-1]) + 1
    la, lb = lados(a0, a1), lados(b0, b1)
    arr = np.asarray(im).astype(np.float32)
    papel = np.maximum(np.percentile(arr[a0 - 12:a0 - 2], 85, axis=0), np.percentile(arr[b1 + 2:b1 + 12], 85, axis=0))   # papel e o mais claro (embaixo pode ter foto)
    im = _apagar(im, (la[0] - 4, a0 - 3, la[1] + 4, a1 + 3), papel=papel)
    im = _apagar(im, (lb[0] - 4, b0 - 3, lb[1] + 4, max(b1 + 4, b1e + 2)), papel=papel)
    larg = max(la[1] - la[0], lb[1] - lb[0], 560)
    cx = 512
    im = _escrever(im, (cx - larg // 2, a0, cx + larg // 2, a1), m1)
    im = _escrever(im, (cx - larg // 2, b0, cx + larg // 2, b1), m2)
    # data (linha fina sob o cabecalho) e preco
    im = _apagar(im, (360, 76, 664, 87), fino=True)
    im = _escrever(im, (380, 77, 644, 86), f"{sem}, {dia} DE {MES[mes]} DE {ano}", var="SemiBold Condensed")
    im = _apagar(im, (752, 76, 852, 87), fino=True)
    im = _escrever(im, (756, 77, 850, 86), "DIÁRIO, CINCO CENTAVOS", var="SemiBold Condensed")
    return im


def jornais(f, tab):
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import bigpc
    out = {}
    for idx in J:
        e = tab[idx]; orig, seg = bigpc.read_entry(f, e)
        assert seg and orig[0xc4:0xc8] == b"DXT5" and len(orig) == 0x70 + 128 + 1024 * 512, idx
        im = Image.open(io.BytesIO(orig[0x70:])).convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)
        novo = jornal(im, idx)
        pv = ROOT / "build" / "jornais"; pv.mkdir(parents=True, exist_ok=True); novo.convert("RGB").save(pv / f"{idx}.png")
        b = io.BytesIO(); novo.transpose(Image.FLIP_TOP_BOTTOM).save(b, "DDS", pixel_format="DXT5")
        out[idx] = orig[:0x70 + 128] + b.getvalue()[-(1024 * 512):]
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import bigpc
    f = open(ROOT / "backup" / "limpos" / "ui_streamed_textures.big.pc", "rb")
    print(len(jornais(f, bigpc.read_table(f))), "jornais")
