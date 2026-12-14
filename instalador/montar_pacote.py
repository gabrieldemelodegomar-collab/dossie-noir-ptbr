"""Monta o pacote do instalador do Dossiê Noir PT-BR.

Compara cada arquivo modificado com o original limpo (build 2382) e guarda só as
entradas que mudaram. O instalador refaz o arquivo no PC de quem instala a partir
do original da própria cópia do jogo, então nenhum arquivo inteiro do jogo vai no pacote.

Uso:
  python -I montar_pacote.py   (sem argumentos: tudo do projeto local -> pacote_instalador/pacote)
  python -I montar_pacote.py --origem-mod <pasta com os .pc modificados> [--origem-mod <outra, menor prioridade>]
                             --limpos <pasta> [--limpos <outra>] --saida <pasta do pacote>
                             [--versao 0.1] [--sem-audio] [--uso pessoal|publico]

--sem-audio  deixa de fora as falas (FSB4) e mantém só texto, fontes e texturas.
--uso        "pessoal" (padrão) faz o instalador avisar que o pacote não é para distribuir.
"""
import argparse, hashlib, json, os, struct, sys

ARQUIVOS = ['out.wad.pc', 'cases.big.pc', 'cases_1_1.big.pc',
            'dlc.dlc1.big.pc', 'dlc.dlc2.big.pc', 'dlc.dlc3.big.pc', 'dlc.dlc4.big.pc',
            'dlc.dlc5.big.pc', 'dlc.dlc6.big.pc', 'dlc.dlc8.big.pc', 'dlc.dlc9.big.pc',
            'ui_streamed_textures.big.pc', 'props.high.big.pc', 'props.big.pc', 'da.big.pc', 'movies.big.pc']
# Projeto local (C:\Mods\LANoire-PTBR): sem argumentos usa estas pastas.
# Modificados: buildudio (DLC com texto + falas) vem antes de build (so texto/texturas).
# Originais limpos: backup (out.wad, cases, cases_1_1, da) e backup\limpos (DLC, movies, props, ui).
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PADRAO_MOD = [os.path.join(PROJ, 'build', 'audio'), os.path.join(PROJ, 'build')]
PADRAO_LIMPOS = [os.path.join(PROJ, 'backup'), os.path.join(PROJ, 'backup', 'limpos')]
MB = 1 << 20


def assinatura(path):
    """Assinatura rápida: tamanho + SHA-256 dos primeiros e dos últimos 16 MB.
    O instalador calcula exatamente igual (Instalador.cs: Assinatura)."""
    h = hashlib.sha256()
    size = os.path.getsize(path)
    h.update(struct.pack('<Q', size))
    with open(path, 'rb') as f:
        h.update(f.read(16 * MB))
        f.seek(max(0, size - 16 * MB)); h.update(f.read(16 * MB))
    return h.hexdigest()


def big_tabela(f):
    f.seek(0, 2); fend = f.tell()
    f.seek(fend - 4); back = struct.unpack('<I', f.read(4))[0]
    tstart = fend - back
    f.seek(tstart)
    typ, n = struct.unpack('<2I', f.read(8))
    if typ != 3: raise ValueError('tipo de .big.pc nao suportado: %d' % typ)
    rows = [struct.unpack('<5I', f.read(20)) for _ in range(n)]
    return rows, tstart


def big_disk(row):
    _, _, s1, s2, s3 = row
    return s3 or (s1 + s2)


def wad_tabela(f):
    f.seek(0)
    if f.read(4) != b'WAD\x01': raise ValueError('nao e WAD')
    n = struct.unpack('<I', f.read(4))[0]
    ents = [struct.unpack('<3I', f.read(12)) for _ in range(n)]
    f.seek(max(o + s for _, o, s in ents))
    nomes = []
    for _ in range(n):
        l = struct.unpack('<H', f.read(2))[0]; nomes.append(f.read(l).decode('latin1'))
    return ents, nomes


def diff_big(orig, mod, pasta, nome, sem_audio):
    out = []; pulados = 0
    with open(orig, 'rb') as fo, open(mod, 'rb') as fm:
        ro, _ = big_tabela(fo); rm, _ = big_tabela(fm)
        if len(ro) != len(rm) or any(a[0] != b[0] for a, b in zip(ro, rm)):
            raise SystemExit('%s: tabela diferente do original (outra versao do jogo?)' % nome)
        for i, (a, b) in enumerate(zip(ro, rm)):
            da, db = big_disk(a), big_disk(b)
            if a[2:] == b[2:]:
                fo.seek(a[1] << 4); fm.seek(b[1] << 4)
                if fo.read(da) == fm.read(db): continue
            fm.seek(b[1] << 4); dados = fm.read(db)
            if sem_audio and dados[:4] == b'FSB4':
                pulados += 1; continue
            rel = '%s/%05d_%08x.bin' % (nome, i, b[0])
            os.makedirs(os.path.join(pasta, nome), exist_ok=True)
            with open(os.path.join(pasta, rel), 'wb') as o: o.write(dados)
            out.append({'i': i, 'hash': b[0], 's1': b[2], 's2': b[3], 's3': b[4], 'dados': rel})
    return out, pulados


def diff_wad(orig, mod, pasta, nome):
    out = []
    with open(orig, 'rb') as fo, open(mod, 'rb') as fm:
        eo, no = wad_tabela(fo); em, nm = wad_tabela(fm)
        if no != nm: raise SystemExit('%s: lista de arquivos diferente do original' % nome)
        for i, ((h1, o1, s1), (h2, o2, s2)) in enumerate(zip(eo, em)):
            fo.seek(o1); fm.seek(o2)
            a = fo.read(s1); b = fm.read(s2)
            if a == b: continue
            rel = '%s/%05d.bin' % (nome, i)
            os.makedirs(os.path.join(pasta, nome), exist_ok=True)
            with open(os.path.join(pasta, rel), 'wb') as o: o.write(b)
            out.append({'i': i, 'nome': nm[i], 'dados': rel})
    return out


# --- refazer (mesmo algoritmo do instalador) para conferir o pacote ---------------------------

def refazer_big(orig, entradas, pasta, h):
    rep = {e['i']: e for e in entradas}
    tam = 0
    def w(b):
        nonlocal tam; h.update(b); tam += len(b)
    with open(orig, 'rb') as f:
        rows, tstart = big_tabela(f)
        nexts = [r[1] << 4 for r in rows[1:]] + [tstart]
        nova = []
        for i, (r, nxt) in enumerate(zip(rows, nexts)):
            off = r[1] << 4; disk = big_disk(r); pos = tam
            if i in rep:
                e = rep[i]
                w(open(os.path.join(pasta, e['dados']), 'rb').read())
                nova.append((r[0], pos >> 4, e['s1'], e['s2'], e['s3']))
            else:
                f.seek(off); w(f.read(disk)); nova.append((r[0], pos >> 4, r[2], r[3], r[4]))
            f.seek(off + disk); w(f.read(nxt - off - disk))
            if nxt != tstart: w(b'X' * (-tam % 16))
        tbl = struct.pack('<2I', 3, len(nova)) + b''.join(struct.pack('<5I', *x) for x in nova)
        w(tbl + struct.pack('<I', len(tbl) + 4))
    return tam


def refazer_wad(orig, entradas, pasta, h):
    rep = {e['i']: e for e in entradas}
    with open(orig, 'rb') as f:
        ents, _ = wad_tabela(f)
        f.seek(0, 2); fsize = f.tell()
        nstart = max(o + s for _, o, s in ents)
        first = min(o for _, o, _ in ents)
        f.seek(0); head = bytearray(f.read(first))
        corpo = []; tam = first; prev = first; novas = [None] * len(ents)
        for i in sorted(range(len(ents)), key=lambda k: ents[k][1]):
            hh, o, s = ents[i]
            f.seek(prev); gap = f.read(o - prev)
            if i in rep: dados = open(os.path.join(pasta, rep[i]['dados']), 'rb').read()
            else: f.seek(o); dados = f.read(s)
            corpo.append(gap); tam += len(gap)
            novas[i] = (hh, tam, len(dados)); corpo.append(dados); tam += len(dados)
            prev = o + s
        for i, x in enumerate(novas): struct.pack_into('<3I', head, 8 + 12 * i, *x)
        f.seek(nstart); nomes = f.read(fsize - nstart)
    h.update(head)
    for c in corpo: h.update(c)
    h.update(nomes)
    return len(head) + sum(len(c) for c in corpo) + len(nomes)


def sha_arquivo(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(8 * MB), b''): h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--origem-mod', action='append')
    ap.add_argument('--limpos', action='append')
    ap.add_argument('--saida', default=os.path.join(PROJ, 'pacote_instalador', 'pacote'))
    ap.add_argument('--versao', default='0.4')
    ap.add_argument('--uso', default='pessoal', choices=['pessoal', 'publico'])
    ap.add_argument('--sem-audio', action='store_true')
    ap.add_argument('--so', action='append', help='montar so estes arquivos (teste)')
    a = ap.parse_args()
    a.origem_mod = a.origem_mod or PADRAO_MOD
    a.limpos = a.limpos or PADRAO_LIMPOS

    os.makedirs(a.saida, exist_ok=True)
    manifesto = {'nome': 'Dossiê Noir PT-BR', 'versao': a.versao, 'jogo': 'L.A. Noire (Steam, build 2382)',
                 'steam_appid': 110800, 'uso': a.uso, 'idioma_launcher': 'french', 'arquivos': []}
    for nome in (a.so or ARQUIVOS):
        mod = next((os.path.join(d, nome) for d in a.origem_mod if os.path.exists(os.path.join(d, nome))), '')
        orig = next((os.path.join(d, nome) for d in a.limpos if os.path.exists(os.path.join(d, nome))), None)
        if not os.path.exists(mod) or not orig: continue
        if os.path.getsize(mod) == os.path.getsize(orig) and sha_arquivo(mod) == sha_arquivo(orig):
            print('%-28s igual ao original, fica de fora' % nome); continue
        print('%-28s comparando...' % nome, flush=True)
        if nome.endswith('.wad.pc'):
            ents = diff_wad(orig, mod, a.saida, nome); pulados = 0; tipo = 'wad'
        else:
            ents, pulados = diff_big(orig, mod, a.saida, nome, a.sem_audio); tipo = 'big'
        if not ents:
            print('%-28s nada a instalar' % nome); continue
        h = hashlib.sha256()
        tam = (refazer_wad if tipo == 'wad' else refazer_big)(orig, ents, a.saida, h)
        if not a.sem_audio:
            if tam != os.path.getsize(mod) or h.hexdigest() != sha_arquivo(mod):
                raise SystemExit('%s: o arquivo refeito NAO bate com o modificado - abortado' % nome)
        manifesto['arquivos'].append({'alvo': 'final/pc/' + nome, 'tipo': tipo,
                                      'original_assinatura': assinatura(orig), 'original_tamanho': os.path.getsize(orig),
                                      'novo_tamanho': tam, 'novo_sha256': h.hexdigest(), 'entradas': ents})
        peso = sum(os.path.getsize(os.path.join(a.saida, e['dados'])) for e in ents)
        print('%-28s %6d entradas, %7.1f MB no pacote%s' % (nome, len(ents), peso / MB,
              (', %d falas deixadas de fora' % pulados) if pulados else ''), flush=True)
    with open(os.path.join(a.saida, 'manifesto.json'), 'w', encoding='utf-8') as o:
        json.dump(manifesto, o, ensure_ascii=False, indent=1)
    print('pacote pronto em', a.saida)


if __name__ == '__main__':
    main()
