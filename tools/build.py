"""Monta os arquivos do mod PT-BR a partir de backup/ + traducao/*.json.

traducao/*.json = {"CHAVE": "texto em portugues", ...}
Substitui o slot de ingles (o jogo continua configurado em English).
Uso: python -I build.py [--install]
"""
import sys, os, json, glob, struct, zlib, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import atbtext, bigpc, wad, fontpatch

GAME = os.environ.get("DOSSIE_JOGO", r"C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc")
BACKUP = os.path.join(ROOT, 'backup'); OUT = os.path.join(ROOT, 'build')
CHUNK = 0x20000

def load_translations():
    tr = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'traducao', '*.json'))):
        if os.path.basename(f) == 'fala_pronuncia.json': continue  # so para a voz, nao para a legenda
        tr.update(json.load(open(f, encoding='utf-8')))
    return {k: v for k, v in tr.items() if v}

def patch_atb(data, tr):
    # Grava o PT no slot ingles e no frances: em frances o jogo mostra a transcricao das pistas
    # (CLUE_TRANS_*, ex. o livro de armas do caso 1), que em ingles fica oculta.
    recs = atbtext.parse(data)
    hit = {r['key']: tr[r['key']] for r in recs if r['key'] in tr}
    if not hit: return data, 0
    for lang in ('en', 'fr'):
        data = atbtext.rebuild(data, atbtext.parse(data), hit, lang)
    return data, len(hit)

def make_segment(raw):
    chunks = []
    for i in range(0, len(raw), CHUNK):
        c = zlib.compressobj(9, zlib.DEFLATED, -15); comp = c.compress(raw[i:i+CHUNK]) + c.flush()
        comp += b'\x00' * (-len(comp) % 16)
        chunks.append(comp)
    hdr = b'sges' + struct.pack('<HHI', 7, len(chunks), 0)
    for comp in chunks:
        hdr += struct.pack('<HBB', len(comp) & 0xFFFF, 0x10, len(comp) >> 16)
    hdr += b'\x00' * (-len(hdr) % 16)
    return hdr + b''.join(chunks)

def repack_big(src, dst, tr):
    total = 0
    with open(src, 'rb') as f, open(dst, 'wb') as o:
        tab = bigpc.read_table(f); newtab = []
        f.seek(0, 2); fend = f.tell(); f.seek(fend - 4); tstart = fend - struct.unpack('<I', f.read(4))[0]
        nexts = [e['off'] for e in tab[1:]] + [tstart]
        for e, nxt in zip(tab, nexts):
            disk = e['s3'] or (e['s1'] + e['s2'])
            pos = o.tell(); assert pos % 16 == 0
            data, seg = bigpc.read_entry(f, e)
            new, n = patch_atb(data, tr) if data[:4] == b'ATB\x04' else (data, 0)
            if n:
                total += n
                blob = make_segment(new) if seg else new
                o.write(blob)
                row = (e['hash'], pos >> 4, len(new), 0, len(blob)) if seg else (e['hash'], pos >> 4, len(new), 0, 0)
            else:
                f.seek(e['off']); o.write(f.read(disk))
                row = (e['hash'], pos >> 4, e['s1'], e['s2'], e['s3'])
            f.seek(e['off'] + disk); o.write(f.read(nxt - e['off'] - disk))  # padding original ('X')
            if nxt != tstart: o.write(b'X' * (-o.tell() % 16))  # tabela final nao e alinhada
            newtab.append(row)
        tbl = struct.pack('<2I', 3, len(newtab)) + b''.join(struct.pack('<5I', *r) for r in newtab)
        o.write(tbl + struct.pack('<I', len(tbl) + 4))
    return total

def _dds_como(original, img):
    """Recodifica img (PIL) no mesmo formato/tamanho/mipmaps do DDS original do jogo."""
    import io
    from PIL import Image
    h, w = struct.unpack_from('<II', original, 12)
    mips = max(1, struct.unpack_from('<I', original, 28)[0]); cc = original[84:88]
    if cc not in (b'DXT1', b'DXT5'): return None   # formato que nao sei recodificar: deixa o original
    img = img.convert('RGBA')
    if img.size != (w, h): img = img.resize((w, h), Image.LANCZOS)
    bs = 8 if cc == b'DXT1' else 16; blocos = b''
    for m in range(mips):
        im = img if m == 0 else img.resize((max(1, w >> m), max(1, h >> m)), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, 'DDS', pixel_format=cc.decode()); d = b.getvalue()
        blocos += d[-(max(1, (im.width + 3) // 4) * max(1, (im.height + 3) // 4) * bs):]
    novo = original[:128] + blocos
    return novo if len(novo) == len(original) else None

def tex_overrides(f, ents):
    """Texturas traduzidas (tribo/out/ui + nosso logo) DENTRO do out.wad.pc: o jogo ignora os arquivos soltos."""
    import io
    from PIL import Image
    by = {e['name']: e for e in ents}; out = {}
    src = os.path.join(ROOT, 'tribo', 'out', 'ui')
    for base, _, files in os.walk(src):
        for fn in files:
            nome = 'out/ui/' + os.path.relpath(os.path.join(base, fn), src).replace(os.sep, '/')
            if nome not in by: continue
            meu = os.path.join(ROOT, 'texturas', fn)
            d = bytearray(open(meu if fn == 'la_noire_logo.dds' and os.path.exists(meu) else os.path.join(base, fn), 'rb').read())
            if d[:4] == b'DDS ' and struct.unpack_from('<I', d, 4)[0] != 124: struct.pack_into('<I', d, 4, 124)
            e = by[nome]; f.seek(e['off']); orig = f.read(e['size'])
            try: novo = _dds_como(orig, Image.open(io.BytesIO(bytes(d))))
            except Exception as ex: print('textura ignorada', nome, ex); novo = None
            if novo: out[nome] = novo
            else: print('textura sem recodificar', nome, orig[84:88])
    print('texturas dentro do pacote:', len(out))
    return out

def font_overrides(f, ents):
    by = {e['name']: e for e in ents}; out = {}
    for name, e in by.items():
        if not name.startswith('out/fonts/') or not name.endswith('.fnt') or 'japanese' in name or 'debug' in name:
            continue
        dname = name[:-4] + '_0.dds'
        if dname not in by: continue
        f.seek(e['off']); fnt = f.read(e['size'])
        d = by[dname]; f.seek(d['off']); dds = f.read(d['size'])
        nf, nd, added = fontpatch.patch(fnt, dds)
        if added: out[name] = nf; out[dname] = nd
    return out

def repack_wad(src, dst, tr):
    f, ents = wad.read_wad(src)
    over = font_overrides(f, ents); over.update(tex_overrides(f, ents))
    f.seek(0, 2); fsize = f.tell()
    names_start = max(e['off'] + e['size'] for e in ents)
    f.seek(names_start); names_blob = f.read(fsize - names_start)
    first = min(e['off'] for e in ents)
    f.seek(0); head = bytearray(f.read(first))  # cabecalho + tabela (+ padding)
    body = bytearray(); total = 0; newoffs = []
    order = sorted(range(len(ents)), key=lambda i: ents[i]['off'])
    prev_end = first; delta = 0; new_entries = [None] * len(ents)
    for i in order:
        e = ents[i]
        f.seek(prev_end); gap = f.read(e['off'] - prev_end)  # preserva padding original
        f.seek(e['off']); data = f.read(e['size'])
        if e['name'] in over:
            data = over[e['name']]
        elif e['name'].endswith('.atb.pc'):
            data, n = patch_atb(data, tr); total += n
        body += gap
        new_entries[i] = (e['hash'], first + len(body), len(data))
        body += data
        prev_end = e['off'] + e['size']
    for i, (h, off, sz) in enumerate(new_entries):
        struct.pack_into('<3I', head, 8 + 12 * i, h, off, sz)
    with open(dst, 'wb') as o:
        o.write(head); o.write(body); o.write(names_blob)
    return total

def texturas():
    """Texturas soltas de menu/carimbos (Tribo, cabecalho DDS corrigido) + nosso logo, em <jogo>/out/ui."""
    src = os.path.join(ROOT, 'tribo', 'out', 'ui'); dst = os.path.join(GAME, 'out', 'ui'); n = 0
    for base, _, files in os.walk(src):
        for fn in files:
            d = bytearray(open(os.path.join(base, fn), 'rb').read())
            if d[:4] == b'DDS ' and struct.unpack_from('<I', d, 4)[0] != 124:
                struct.pack_into('<I', d, 4, 124)
            meu = os.path.join(ROOT, 'texturas', fn)
            if fn == 'la_noire_logo.dds' and os.path.exists(meu): d = open(meu, 'rb').read()
            alvo = os.path.join(dst, os.path.relpath(base, src)); os.makedirs(alvo, exist_ok=True)
            open(os.path.join(alvo, fn), 'wb').write(d); n += 1
    print('texturas soltas:', n)

if __name__ == '__main__':
    tr = load_translations(); print('traducoes carregadas:', len(tr))
    os.makedirs(OUT, exist_ok=True)
    n1 = repack_wad(os.path.join(BACKUP, 'out.wad.pc'), os.path.join(OUT, 'out.wad.pc'), tr)
    n2 = repack_big(os.path.join(BACKUP, 'cases.big.pc'), os.path.join(OUT, 'cases.big.pc'), tr)
    print(f'out.wad.pc: {n1} textos | cases.big.pc: {n2} textos')
    arqs = ['out.wad.pc', 'cases.big.pc']
    for n in (1, 2, 3, 4, 5, 6, 8, 9):   # DLCs (originais limpos em backup/limpos)
        fn = f'dlc.dlc{n}.big.pc'; src = os.path.join(BACKUP, 'limpos', fn)
        if not os.path.exists(src): continue
        k = repack_big(src, os.path.join(OUT, fn), tr); print(f'{fn}: {k} textos')
        if k: arqs.append(fn)
    if '--install' in sys.argv:
        for fn in arqs:
            shutil.copyfile(os.path.join(OUT, fn), os.path.join(GAME, fn))
        texturas()
        print('instalado em', GAME)
