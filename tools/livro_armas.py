"""Livro de encomendas da loja de armas (caso 1, "Pelo Reflexo") em PT-BR.

props.high.big.pc, entrada 740 (trM# com 3 DDS, guardados de cabeca para baixo):
  0 = capa azul "ORDERS" (512x256 DXT1)   1 = relevo da capa (512x256 DXT5)   2 = as duas paginas (1024x1024 DXT1)
Paginas: troca cabecalhos, coluna ITEM e datas (MM/DD/AA -> DD/MM/AA). Sobrenome, nome, endereco e numero de serie
ficam como estao (nomes proprios e pistas: Schroeder, 203 South Gless Street, S71893).
Uso: python livro_armas.py            -> previas em build/livro_armas/
     python livro_armas.py --pacote   -> tambem grava build/props.high.big.pc
"""
import io, sys, struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE)); import bigpc, build, titulos
SRC = ROOT / "backup" / "limpos" / "props.high.big.pc"; OUT = ROOT / "build" / "livro_armas"
ENTRADA = 740
MAO = "C:/Windows/Fonts/Inkfree.ttf"; SERIFA = "C:/Windows/Fonts/georgiab.ttf"
TINTA = (20, 24, 58)

COLS = [29, 140, 250, 495, 829, 920, 991]                     # linhas vermelhas verticais
CAB = [(29, 65), (541, 577)]                                   # faixa do cabecalho de cada pagina
AZUIS = [[65, 100, 132, 168, 204, 238, 274, 309, 344, 379, 413, 448, 484],
         [577, 612, 644, 680, 716, 750, 786, 821, 856, 891, 925, 961, 996]]
CABECALHO = ["SOBRENOME", "NOME", "ENDEREÇO", "ITEM", "DATA DO|PEDIDO", "Nº DE|SÉRIE"]
ITENS = ['25, níquel brilhante, cabo de nogueira', '25, níquel brilhante, cabo quadrado de nogueira',
         '14, clássico, aço azul, cabo quadrado de nogueira', '22 (1917), aço colorido, cabo quadrado',
         '17, aço oxidado, cabo quadrado de nogueira', '25, cano de 6½", aço oxidado, cabo de nogueira',
         '24, níquel, cabo xadrez de jacarandá', '18, aço oxidado, cabo de nogueira',
         '18, cano de 4", aço oxidado, cabo de nogueira', '19-5, níquel polido, cabo especial de nogueira',
         '27, níquel, cabo xadrez de nogueira', '21, cano de 4", aço oxidado, cabo Altamont',
         '14, clássico, níquel polido, cabo de marfim', '25, aço azul, cabo de serviço xadrez',
         '21, aço temperado, cabo de nogueira', '21, cano de 4", aço temperado, cabo Altamont',
         '27, cano de 4", níquel polido, cabo de madrepérola', '24, aço oxidado, cabo de nogueira gravado',
         '21, níquel brilhante, cabo de serviço redondo', '14, clássico, níquel brilhante, cabo quadrado',
         '25, cano de 6½", níquel, cabo de jacarandá']
DATAS_US = ["04/04/44", "05/16/44", "06/11/44", "06/22/44", "06/24/44", "08/17/44", "08/30/44", "09/20/44", "10/28/44",
            "10/30/44", "01/30/45", "03/15/45", "06/18/45", "08/10/45", "09/22/45", "01/23/46", "02/04/46", "04/30/46",
            "05/29/46", "07/11/46", "07/13/46"]
DATAS = ["/".join((d[3:5], d[0:2], d[6:8])) for d in DATAS_US]


def fnt(caminho, px): return ImageFont.truetype(caminho, max(6, int(px)))


# ---------------- paginas ----------------
def limpar(a, molde, x0, x1, y0, y1):
    """Apaga a tinta do retangulo copiando papel limpo (mesmas colunas) de uma linha vazia do fim da pagina 2."""
    my0, my1 = molde
    for y in range(y0, y1):
        a[y, x0:x1] = molde_px(a, molde, y - y0, x0, x1)


def molde_px(a, molde, dy, x0, x1):
    my0, my1 = molde; h = my1 - my0
    return a[my0 + dy % h, x0:x1]


def limpar_linha(a, y, x0, x1, ref_y):
    """Na linha de pauta (azul ou vermelha), troca so a tinta (azul-marinho escuro) pela mesma linha de um trecho limpo."""
    for dy in range(-3, 4):
        seg = a[y + dy, x0:x1].astype(int); lum = seg[:, :3].mean(1)
        tinta = (lum < 125) & (seg[:, 2] > seg[:, 0] + 8)
        a[y + dy, x0:x1][tinta] = a[ref_y + dy, x0:x1][tinta]


ESC = 3   # desenha em 3x e reduz: traco mais grosso e liso, parecido com a caneta do original

def escrever(im, caixa, txt, px, grande=1.0, iniciais=True, alinhar="centro", base_frac=0.80, traco=3):
    """Letra de mao em maiusculas (versalete). Numeros em tamanho grande; com iniciais=True a 1a letra de cada palavra tambem."""
    x0, y0, x1, y1 = caixa; W = x1 - x0
    pedacos = []
    for palavra in txt.split(" "):
        for j, ch in enumerate(palavra):
            maior = (j == 0 and iniciais) or ch.isdigit()
            pedacos.append((ch.upper(), px * ESC * (grande if maior else 1.0)))
        pedacos.append((" ", px * ESC))
    pedacos = pedacos[:-1]
    larg = sum(fnt(MAO, s).getlength(c) for c, s in pedacos) + 2 * traco * len(pedacos)
    alto = int(px * ESC * grande * 2.2)
    cam = Image.new("RGBA", (int(larg) + 8 * ESC, alto), (0, 0, 0, 0)); d = ImageDraw.Draw(cam)
    x = 4 * ESC; base = int(alto * 0.72)
    for c, s in pedacos:
        f = fnt(MAO, s); d.text((x, base), c, font=f, fill=TINTA + (255,), anchor="ls", stroke_width=traco, stroke_fill=TINTA + (255,))
        x += f.getlength(c) + traco * 0.6
    caixa_txt = cam.getbbox(); cam = cam.crop((caixa_txt[0], 0, caixa_txt[2], alto))
    cam = cam.resize((max(1, cam.width // ESC), max(1, alto // ESC)), Image.LANCZOS); base //= ESC
    if cam.width > W - 8:
        cam = cam.resize((W - 8, cam.height), Image.LANCZOS)
    al = np.asarray(cam).copy(); rng = np.random.default_rng(len(txt) * 31 + int(px))
    al[..., 3] = (al[..., 3] * rng.uniform(0.85, 1.0, al.shape[:2])).astype(np.uint8)
    cam = Image.fromarray(al)
    ox = x0 + (W - cam.width) // 2 if alinhar == "centro" else x0 + 6
    oy = int(y0 + (y1 - y0) * base_frac) - base
    im.alpha_composite(cam, (ox, oy))


def paginas(img):
    a = np.asarray(img.convert("RGBA")).copy()
    molde = (928, 959)                       # faixa vazia (sem linha azul) no fim da pagina 2
    # cabecalhos (todas as colunas)
    for (h0, h1) in CAB:
        for c0, c1 in zip(COLS, COLS[1:]):
            limpar(a, molde, c0 + 3, c1 - 2, h0 + 3, h1 - 2)
    # coluna ITEM e coluna DATA, linhas usadas
    n = 0
    for p, linhas_az in enumerate(AZUIS):
        usadas = 12 if p == 0 else 9
        for r in range(usadas):
            y0, y1 = linhas_az[r], linhas_az[r + 1]
            for c in (3, 4):
                limpar(a, molde, COLS[c] + 3, COLS[c + 1] - 2, y0 + 2, y1 - 1)
                limpar_linha(a, y1, COLS[c] + 3, COLS[c + 1] - 2, 996 if y1 in (484, 996) else 961)
            n += 1
    im = Image.fromarray(a)
    for (h0, h1) in CAB:
        for k, (c0, c1) in enumerate(zip(COLS, COLS[1:])):
            t = CABECALHO[k]
            if "|" in t:
                l1, l2 = t.split("|"); m = (h0 + h1) // 2
                escrever(im, (c0, h0, c1, m + 1), l1, 11, grande=1.3, base_frac=0.98)
                escrever(im, (c0, m - 1, c1, h1), l2, 11, grande=1.3, base_frac=0.92)
            else:
                escrever(im, (c0, h0, c1, h1), t, 14, grande=1.3, base_frac=0.80)
    i = 0
    for p, linhas_az in enumerate(AZUIS):
        usadas = 12 if p == 0 else 9
        for r in range(usadas):
            y0, y1 = linhas_az[r], linhas_az[r + 1]
            escrever(im, (COLS[3], y0, COLS[4], y1), ITENS[i], 12.5, grande=1.6, iniciais=False, alinhar="esq", base_frac=0.80)
            escrever(im, (COLS[4], y0, COLS[5], y1), DATAS[i], 18, base_frac=0.80)
            i += 1
    return im


# ---------------- capa ----------------
PLACA = (176, 112, 310, 145)       # parte de dentro da plaqueta dourada (x0, y0, x1, y1) na capa 512x256

def capa(img, relevo=False):
    im = img.convert("RGBA"); a = np.asarray(im).astype(np.float32)
    x0, y0, x1, y1 = PLACA
    # fundo da plaqueta: mediana de cada coluna nas bordas de cima/baixo da parte interna, interpolada e com grao
    cima = np.median(a[y0:y0 + 4, x0:x1], 0); baixo = np.median(a[y1 - 4:y1, x0:x1], 0)
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    faixa = cima[None] * (1 - t) + baixo[None] * t
    faixa = np.asarray(Image.fromarray(np.clip(faixa, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)
    rng = np.random.default_rng(7); faixa[..., :3] += rng.normal(0, 3, faixa[..., :3].shape)
    a[y0:y1, x0:x1] = np.clip(faixa, 0, 255)
    im = Image.fromarray(a.astype(np.uint8))
    W, H = x1 - x0 - 8, y1 - y0
    f = fnt(SERIFA, 30); l, t_, r, b = f.getbbox("ENCOMENDAS")
    cam = Image.new("L", (r - l + 8, b - t_ + 8), 0); ImageDraw.Draw(cam).text((4 - l, 4 - t_), "ENCOMENDAS", font=f, fill=255)
    k = min(1.0, W / cam.width); alt = 21
    cam = cam.resize((int(cam.width * k), alt), Image.LANCZOS)
    ox = x0 + (x1 - x0 - cam.width) // 2; oy = y0 + (H - alt) // 2 + 1
    if relevo:   # mapa de relevo cinza: letra clara com sombra embaixo/direita, como o "ORDERS" original
        claro = Image.new("RGBA", cam.size, (215, 215, 215, 255)); escuro = Image.new("RGBA", cam.size, (70, 70, 70, 255))
        im.paste(escuro, (ox + 1, oy + 1), cam); im.paste(claro, (ox - 1, oy - 1), cam)
        im.paste(Image.new("RGBA", cam.size, (150, 150, 150, 255)), (ox, oy), cam)
    else:
        im.paste(Image.new("RGBA", cam.size, (28, 48, 112, 255)), (ox, oy), cam.filter(ImageFilter.GaussianBlur(0.4)))
    return im


# ---------------- pacote ----------------
def dds_tam(d, p):
    h, w = struct.unpack_from("<II", d, p + 12); mips = max(1, struct.unpack_from("<I", d, p + 28)[0])
    bs = 8 if d[p + 84:p + 88] == b"DXT1" else 16
    return 128 + sum(max(1, ((w >> m) + 3) // 4) * max(1, ((h >> m) + 3) // 4) * bs for m in range(mips))


def manter_blocos(orig, enc, img_orig, img_novo):
    """So os blocos 4x4 que mudaram ficam com a codificacao nova; o resto volta a ser o original, byte a byte.
    Assim a entrada compacta quase do mesmo tamanho e cabe no lugar dela sem empurrar o resto do pacote."""
    h, w = struct.unpack_from("<II", orig, 12); mips = max(1, struct.unpack_from("<I", orig, 28)[0])
    bs = 8 if orig[84:88] == b"DXT1" else 16
    a = np.asarray(img_orig.convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)).astype(int)
    b = np.asarray(img_novo.convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)).astype(int)
    if a.shape != b.shape: return enc
    muda = np.abs(a - b).max(2) > 0                                # pixels que desenhamos (orientacao do arquivo)
    out = bytearray(orig); p = 128
    for m in range(mips):
        bw, bh = max(1, ((w >> m) + 3) // 4), max(1, ((h >> m) + 3) // 4); lado = 4 << m
        for by in range(bh):
            linha = muda[by * lado:(by + 1) * lado]
            if not linha.any(): continue
            col = linha.any(0)
            for bx in range(bw):
                if col[bx * lado:(bx + 1) * lado].any():
                    q = p + (by * bw + bx) * bs; out[q:q + bs] = enc[q:q + bs]
        p += bw * bh * bs
    return bytes(out)


def novo_blob(d):
    d = bytearray(d); ps = []; p = 0
    while (p := d.find(b"DDS ", p)) >= 0: ps.append(p); p += 4
    assert len(ps) == 3, ps
    feitos = []
    for k, p in enumerate(ps):
        L = dds_tam(d, p); orig = bytes(d[p:p + L])
        img = Image.open(io.BytesIO(orig)).convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)
        novo_img = capa(img) if k == 0 else capa(img, relevo=True) if k == 1 else paginas(img)
        novo_img.convert("RGB").save(OUT / f"{k}_{['capa', 'relevo', 'paginas'][k]}.png")
        enc = build._dds_como(orig, novo_img.transpose(Image.FLIP_TOP_BOTTOM))
        assert enc and len(enc) == L, (k, L)
        enc = manter_blocos(orig, enc, img, novo_img)
        d[p:p + L] = enc; feitos.append(k)
    return bytes(d)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    f = open(SRC, "rb"); tab = bigpc.read_table(f)
    dado, seg = bigpc.read_entry(f, tab[ENTRADA]); assert dado[:4] == b"trM#"
    novo = novo_blob(dado); assert len(novo) == len(dado)
    print("previas em", OUT)
    if "--pacote" in sys.argv:
        f.close(); titulos.reempacotar(SRC, ROOT / "build" / "props.high.big.pc", {ENTRADA: novo})
        print("gravado build/props.high.big.pc")
