"""Adiciona ã õ Ã Õ as fontes BMFont (binario v3) do L.A. Noire.
Compoe o glifo base (a/o/A/O) com o til recortado do ñ/Ñ da propria fonte,
grava numa area livre da textura DDS (BGRA 32 bits sem mipmaps).
"""
import struct, io
from PIL import Image

ADD = {'ã': ('a', 'ñ', 'n'), 'õ': ('o', 'ñ', 'n'), 'Ã': ('A', 'Ñ', 'N'), 'Õ': ('O', 'Ñ', 'N')}

def parse_fnt(d):
    assert d[:4] == b'BMF\x03'
    blocks = []; p = 4
    while p < len(d):
        t, sz = d[p], struct.unpack_from('<I', d, p + 1)[0]
        blocks.append([t, bytearray(d[p + 5:p + 5 + sz])]); p += 5 + sz
    return blocks

def chars_of(block):
    out = {}
    for i in range(0, len(block), 20):
        c = struct.unpack_from('<IHHHHhhhBB', block, i)
        out[c[0]] = list(c)
    return out

def dds_to_img(d):
    h, w = struct.unpack_from('<II', d, 12)
    return Image.frombuffer('RGBA', (w, h), bytes(d[128:128 + w * h * 4]), 'raw', 'BGRA', 0, 1).copy(), d[:128]

def img_to_dds(img, header):
    r, g, b, a = img.split()
    return bytes(header) + Image.merge('RGBA', (b, g, r, a)).tobytes()

def extract_tilde(img, S, R):
    """Til = pixels do ñ que nao existem no n (alinhados pela linha de base).
    Retorna (imagem, dx do centro do til ao centro do n, dy do topo do til ao topo visivel do n)."""
    from PIL import ImageChops
    sx, sy = S[5], S[6]; rx, ry = R[5], R[6]
    x0, y0 = min(sx, rx), min(sy, ry)
    x1, y1 = max(sx + S[3], rx + R[3]), max(sy + S[4], ry + R[4])
    cs = Image.new('RGBA', (x1 - x0, y1 - y0)); cs.paste(img.crop((S[1], S[2], S[1] + S[3], S[2] + S[4])), (sx - x0, sy - y0))
    cr = Image.new('RGBA', (x1 - x0, y1 - y0)); cr.paste(img.crop((R[1], R[2], R[1] + R[3], R[2] + R[4])), (rx - x0, ry - y0))
    rb = cr.getbbox()
    if not rb:
        return None, 0, 0
    # so considera a regiao acima do topo visivel do n
    diff = ImageChops.subtract(cs.getchannel('A'), cr.getchannel('A')).point(lambda v: 255 if v > 60 else 0)
    diff = diff.crop((0, 0, diff.width, rb[1] + 1))
    tb = diff.getbbox()
    if not tb:
        return None, 0, 0
    # o til inclui o contorno: pega o ñ inteiro nessa faixa (linhas tb[1]..rb[1]-1)
    y_end = max(tb[3], rb[1])
    band = cs.crop((0, tb[1], cs.width, y_end))
    mask = cr.crop((0, tb[1], cr.width, y_end)).getchannel('A').point(lambda v: 0 if v > 60 else 255)
    clean = Image.new('RGBA', band.size); clean.paste(band, (0, 0), mask)
    bb = clean.getbbox()
    if not bb:
        return None, 0, 0
    clean = clean.crop(bb)
    t_top = y0 + tb[1] + bb[1]
    t_cx = x0 + bb[0] + clean.width / 2
    r_top = y0 + rb[1]; r_cx = x0 + (rb[0] + rb[2]) / 2
    return clean, t_cx - clean.width / 2 - r_cx, t_top - r_top

def free_spot(occ, W, H, w, h):
    for y in range(0, H - h):
        row = [r for r in occ if not (y + h <= r[1] or r[1] + r[3] <= y)]
        x = 0
        while x <= W - w:
            hit = [r for r in row if not (x + w <= r[0] or r[0] + r[2] <= x)]
            if not hit:
                return x, y
            x = max(r[0] + r[2] for r in hit)
    return None

def patch(fnt_bytes, dds_bytes):
    blocks = parse_fnt(fnt_bytes)
    cb = [b for b in blocks if b[0] == 4][0]
    ch = chars_of(cb[1])
    img, hdr = dds_to_img(dds_bytes)
    W, H = img.size
    occ = [(c[1] - 1, c[2] - 1, c[3] + 2, c[4] + 2) for c in ch.values()]
    added = []
    for tgt, (base, src, ref) in ADD.items():
        if ord(tgt) in ch or not all(ord(k) in ch for k in (base, src, ref)):
            continue
        B, S, R = ch[ord(base)], ch[ord(src)], ch[ord(ref)]
        def ctop(g):  # topo do conteudo visivel (ignora padding)
            bb = img.crop((g[1], g[2], g[1] + g[3], g[2] + g[4])).getbbox()
            return g[6] + (bb[1] if bb else 0)
        def ccenter(g):
            bb = img.crop((g[1], g[2], g[1] + g[3], g[2] + g[4])).getbbox()
            return g[5] + ((bb[0] + bb[2]) / 2 if bb else g[3] / 2)
        tilde, t_dx, t_dy = extract_tilde(img, S, R)
        if tilde is None or t_dy > -1:
            # Ñ com til dentro da altura da letra: usa o til do ñ minusculo
            tilde, t_dx, t_dy = extract_tilde(img, ch[ord('ñ')], ch[ord('n')])
            t_dy = min(t_dy, -tilde.height - max(1, round(B[4] * 0.06)))
        if tilde is None or B[8] != S[8]:
            continue
        cut = tilde.height
        base_img = img.crop((B[1], B[2], B[1] + B[3], B[2] + B[4]))
        bt, bc = ctop(B), ccenter(B)
        t_yoff = bt + t_dy
        t_xoff = round(bc + t_dx)
        S = [0, 0, 0, tilde.width]  # S[3] = largura do til para o calculo da caixa
        x0 = min(B[5], t_xoff); y0 = min(B[6], t_yoff)
        x1 = max(B[5] + B[3], t_xoff + S[3]); y1 = max(B[6] + B[4], t_yoff + cut)
        gw, gh = x1 - x0, y1 - y0
        canvas = Image.new('RGBA', (gw, gh), (0, 0, 0, 0))
        canvas.alpha_composite(base_img, (B[5] - x0, B[6] - y0))
        layer = Image.new('RGBA', (gw, gh), (0, 0, 0, 0)); layer.paste(tilde, (t_xoff - x0, t_yoff - y0))
        canvas = Image.fromarray if False else canvas
        # combina por maximo canal a canal (fontes podem usar canais separados)
        from PIL import ImageChops
        canvas = ImageChops.lighter(canvas, layer)
        spot = free_spot(occ, W, H, gw + 2, gh + 2)
        if not spot:
            raise RuntimeError('sem espaco livre na textura para ' + tgt)
        px, py = spot[0] + 1, spot[1] + 1
        img.paste(canvas, (px, py))
        occ.append((px - 1, py - 1, gw + 2, gh + 2))
        new = [ord(tgt), px, py, gw, gh, x0, y0, B[7], B[8], B[9]]
        cb[1] += struct.pack('<IHHHHhhhBB', *new)
        added.append(tgt)
    out = bytearray(b'BMF\x03')
    for t, b in blocks:
        out += bytes([t]) + struct.pack('<I', len(b)) + b
    return bytes(out), img_to_dds(img, hdr), added
