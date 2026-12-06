"""Le/escreve os registros de texto localizado do root.atb.pc do L.A. Noire.
Registro: 48 f1e5a208 ee2c93e5 | u16 len + chave | N x (0b + hash idioma(4) + u16 len + utf8) | 00
"""
import struct, re
SIG = b'\x48\xf1\xe5\xa2\x08\xee\x2c\x93\xe5'
LANGS = {0x2c830200: 'en', 0xaf75ce5e: 'fr', 0xa23440a1: 'de', 0x57b969cf: 'it',
         0x0a97416e: 'ja', 0xeb66f175: 'ru', 0x3418f534: 'es'}

def parse(d):
    recs = []
    for m in re.finditer(re.escape(SIG), d):
        p = m.end()
        kl = struct.unpack_from('<H', d, p)[0]; p += 2
        try: key = d[p:p+kl].decode('utf-8')
        except UnicodeDecodeError: continue
        p += kl
        tr = {}; spans = {}
        ok = True
        while p < len(d) and d[p] == 0x0b:
            h, l = struct.unpack_from('<IH', d, p+1)
            s = p + 7
            try: tr[LANGS.get(h, f'{h:08x}')] = d[s:s+l].decode('utf-8')
            except UnicodeDecodeError: ok = False; break
            spans[LANGS.get(h, f'{h:08x}')] = (p+5, s+l)  # (pos do len, fim)
            p = s + l
        if ok and tr:
            recs.append(dict(start=m.start(), end=p, key=key, tr=tr, spans=spans))
    return recs

def rebuild(d, recs, newtext, lang='en'):
    """newtext: {key: texto}. Substitui o texto do idioma `lang`. Retorna bytes novos."""
    out = bytearray(); last = 0
    for r in recs:
        if r['key'] in newtext and lang in r['spans']:
            lp, end = r['spans'][lang]
            b = newtext[r['key']].encode('utf-8')
            out += d[last:lp] + struct.pack('<H', len(b)) + b
            last = end
    out += d[last:]
    return bytes(out)
