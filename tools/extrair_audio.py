"""Inventario e extracao das falas (FSB4 com 1 MP3 cada) de qualquer .big.pc do jogo.

  inventario(arq)            -> [{hash, name, samples, n_in_fsb}]   (le so os cabecalhos)
  extrair(arq, hashes, pasta) -> grava <hash>_<nome>.mp3 + index.json (o formato que o dublar.py le)
Uso: python -I extrair_audio.py <arquivo.big.pc> <prefixo> <pasta_saida>
"""
import os, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bigpc, fsb4

GAME = os.environ.get("DOSSIE_JOGO", r"C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc")
ROOT = os.path.dirname(HERE)

def origem(arq):
    """Arquivo original (sem dublagem) para ler as falas em ingles."""
    for p in (os.path.join(ROOT, 'backup', arq), os.path.join(ROOT, 'backup', 'limpos', arq), os.path.join(GAME, arq)):
        if os.path.exists(p): return p

def inventario(arq):
    out = []
    with open(origem(arq), 'rb') as f:
        for e in bigpc.read_table(f):
            if e['s3']: continue                      # comprimido (sges): nao e fala
            f.seek(e['off']); h = f.read(48)
            if h[:4] != b'FSB4': continue
            shdr = struct.unpack_from('<I', h, 8)[0]
            info = fsb4.parse(h + f.read(shdr))
            s = info['samples'][0]
            out.append(dict(hash=f"{e['hash']:08x}", name=s['name'], samples=s['samples'], n_in_fsb=info['n']))
    return out

def extrair(arq, itens, pasta):
    os.makedirs(pasta, exist_ok=True)
    quer = {int(i['hash'], 16): i for i in itens if i['n_in_fsb'] == 1}
    idx_p = os.path.join(pasta, 'index.json')
    velho = {i['hash']: i for i in json.load(open(idx_p, encoding='utf-8'))} if os.path.exists(idx_p) else {}
    idx = []
    with open(origem(arq), 'rb') as f:
        for e in bigpc.read_table(f):
            it = quer.get(e['hash'])
            if not it: continue
            fn = f"{it['hash']}_{it['name']}.mp3"; dst = os.path.join(pasta, fn)
            if not os.path.exists(dst):
                f.seek(e['off']); data = f.read(e['s1'] + e['s2'])
                s = fsb4.parse(data)['samples'][0]
                open(dst, 'wb').write(data[s['data_off']:s['data_off'] + s['csize']])
            idx.append(velho.get(it['hash'], dict(it, file=fn)))
            yield len(idx)
    json.dump(idx, open(idx_p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

if __name__ == '__main__':
    arq, pref, pasta = sys.argv[1:4]
    its = [i for i in inventario(arq) if i['name'].startswith(pref)]
    n = 0
    for n in extrair(arq, its, pasta): pass
    print('extraidas', n)
