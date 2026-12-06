"""Extrai a traducao PT-BR da Tribo dos arquivos embutidos no instalador (sem executa-lo).

Fontes: cases.big.pc antigo (item 027 do NSIS), dlc5/6/8 (itens 028-030) e os dlc1..9 do pacote "Dlc".
Compara com o texto em ingles do jogo atual e grava so o que foi traduzido em traducao/01_tribo_casos.json.
Uso: python -I extrair_tribo.py <pasta_itens_nsis> <pasta_dlc_tribo>
"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bigpc, atbtext

GAME = os.environ.get("DOSSIE_JOGO", r"C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc")
CONV = str.maketrans({'ä': 'ã', 'ö': 'õ', 'Ä': 'Ã', 'Ö': 'Õ'})

def textos(path):
    out = {}
    with open(path, 'rb') as f:
        for e in bigpc.read_table(f):
            d, _ = bigpc.read_entry(f, e)
            if d[:4] != b'ATB\x04': continue
            for r in atbtext.parse(d):
                if 'en' in r['tr']: out[r['key']] = r['tr']['en']
    return out

def main():
    itens, dlcdir = sys.argv[1], sys.argv[2]
    pares = [(os.path.join(itens, '027.bin'), os.path.join(ROOT, 'backup', 'cases.big.pc'))]
    for i, n in ((28, 5), (29, 6), (30, 8)):
        pares.append((os.path.join(itens, f'{i:03d}.bin'), os.path.join(GAME, f'dlc.dlc{n}.big.pc')))
    for n in (1, 2, 3, 4, 9):
        pares.append((os.path.join(dlcdir, f'dlc.dlc{n}.big.pc'), os.path.join(GAME, f'dlc.dlc{n}.big.pc')))
    tr = {}
    for trib, orig in pares:
        pt, en = textos(trib), textos(orig)
        novos = {k: v.translate(CONV) for k, v in pt.items() if k in en and v != en[k] and v.strip()}
        print(os.path.basename(orig), 'registros', len(en), 'traduzidos', len(novos))
        tr.update(novos)
    dst = os.path.join(ROOT, 'traducao', '01_tribo_casos.json')
    json.dump(tr, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('total', len(tr), '->', dst)

if __name__ == '__main__':
    main()
