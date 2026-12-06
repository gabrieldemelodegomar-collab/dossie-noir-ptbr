"""Depois do mapear_asr: garante que cada chave de legenda fique com um unico audio.
Atribuicao gulosa global pela similaridade entre o que o ASR ouviu e o texto em ingles de cada candidata.
Uso: python -I resolver_duplicados.py <pasta_audio_orig>
"""
import json, sys
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dublar
from mapear_asr import textos_en

def main():
    pasta = Path(sys.argv[1]); idx = json.loads((pasta / 'index.json').read_text(encoding='utf-8'))
    en = textos_en(); keys = list(en)
    pares = []
    for i, it in enumerate(idx):
        if not it.get('ouviu_en'): continue
        n = it['name'].lower(); ouv = dublar.norm(it['ouviu_en'])
        for k in keys:
            if k.lower().startswith(n) or n.startswith(k.lower()):
                pares.append((SequenceMatcher(None, ouv, dublar.norm(dublar.limpa(en[k]))).ratio(), i, k))
    pares.sort(reverse=True); usado_i = set(); mud = 0
    usado_k = {it['key'] for it in idx if it.get('key') and not it.get('ouviu_en')}  # chaves de nome unico
    for sc, i, k in pares:
        if i in usado_i or k in usado_k: continue
        usado_i.add(i); usado_k.add(k)
        if idx[i].get('key') != k: mud += 1
        idx[i]['key'] = k; idx[i]['score'] = round(sc, 3)
    for i, it in enumerate(idx):
        if it.get('ouviu_en') and i not in usado_i: it.pop('key', None); it['sem_par'] = True
    (pasta / 'index.json').write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding='utf-8')
    fracos = [it for it in idx if it.get('score', 1) < 0.6]
    print('alterados', mud, '| sem par', sum(1 for it in idx if it.get('sem_par')), '| similaridade < 0.6:', len(fracos))
    for it in fracos: print('  ', it['key'], '|', it['ouviu_en'].strip(), '|', en[it['key']][:60])

if __name__ == '__main__':
    main()
