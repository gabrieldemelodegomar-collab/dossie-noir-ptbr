"""Resolve nomes truncados (30 caracteres) do FSB ouvindo o audio em ingles.
Para cada audio, transcreve (ASR do VoiceStudio, en) e escolhe a chave cujo texto em ingles mais se parece.
Grava "key" no index.json.  Uso: python mapear_asr.py <pasta_audio_orig>
"""
import json, sys, re, subprocess
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dublar, atbtext

ROOT = Path(__file__).resolve().parent.parent

def textos_en():
    d = (ROOT / 'extracted/wad/out/attribute/root.atb.pc').read_bytes()
    en = {x['key']: x['tr']['en'] for x in atbtext.parse(d)}
    import bigpc   # falas que so existem no cases.big.pc original
    with open(ROOT / 'backup' / 'cases.big.pc', 'rb') as f:
        for e in bigpc.read_table(f):
            b, _ = bigpc.read_entry(f, e)
            if b[:4] == b'ATB\x04':
                en.update({x['key']: x['tr']['en'] for x in atbtext.parse(b) if 'en' in x['tr']})
    for f in (ROOT / 'fonte').glob('*.json'):
        en.update(json.loads(f.read_text(encoding='utf-8')))
    return en

def main():
    pasta = Path(sys.argv[1]); idx = json.loads((pasta / 'index.json').read_text(encoding='utf-8'))
    en = textos_en(); keys = list(en)
    tmp = pasta / '_asr'; tmp.mkdir(exist_ok=True)
    for it in idx:
        if it.get('key'): continue
        n = it['name'].lower()
        cand = [k for k in keys if k.lower().startswith(n) or n.startswith(k.lower())]
        if len(cand) == 1:
            it['key'] = cand[0]; continue
        if not cand: continue
        w = tmp / (it['file'][:-4] + '.wav')
        if not w.exists(): dublar.mp3_to_wav(pasta / it['file'], w)
        r = json.loads(dublar.post('/v1/audio/transcriptions', {'language': 'en', 'response_format': 'json'}, {'file': (w.name, w.read_bytes())}))
        ouv = dublar.norm(r.get('text', ''))
        best = max(cand, key=lambda k: SequenceMatcher(None, ouv, dublar.norm(dublar.limpa(en[k]))).ratio())
        it['key'] = best; it['ouviu_en'] = r.get('text', '')
        print(it['name'], '->', best, '|', r.get('text', '').strip(), flush=True)
        (pasta / 'index.json').write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding='utf-8')
    (pasta / 'index.json').write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding='utf-8')
    print('FIM', sum(1 for i in idx if i.get('key')), '/', len(idx))

if __name__ == '__main__':
    main()
