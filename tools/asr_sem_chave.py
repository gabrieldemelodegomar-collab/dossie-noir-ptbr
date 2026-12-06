"""Transcreve (ASR em ingles) os audios do index.json que nao tem legenda no jogo.
Grava 'ouviu_en' em cada item e gera <pasta>/sem_legenda.json {arquivo: texto_en} para traduzir.
Uso: python -I asr_sem_chave.py <pasta_audio_orig>
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dublar

def main():
    pasta = Path(sys.argv[1]); p = pasta / 'index.json'
    idx = json.loads(p.read_text(encoding='utf-8')); tmp = pasta / '_asr'; tmp.mkdir(exist_ok=True)
    for it in idx:
        if it.get('key') or it.get('ouviu_en'): continue
        w = tmp / (it['file'][:-4] + '.wav')
        if not w.exists(): dublar.mp3_to_wav(pasta / it['file'], w)
        r = json.loads(dublar.post('/v1/audio/transcriptions', {'language': 'en', 'response_format': 'json'}, {'file': (w.name, w.read_bytes())}))
        it['ouviu_en'] = r.get('text', '').strip(); print(it['file'], '|', it['ouviu_en'], flush=True)
        p.write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding='utf-8')
    sem = {it['file']: it['ouviu_en'] for it in idx if not it.get('key') and it.get('ouviu_en')}
    (pasta / 'sem_legenda.json').write_text(json.dumps(sem, indent=1, ensure_ascii=False), encoding='utf-8')
    print('sem legenda:', len(sem))

if __name__ == '__main__':
    main()
