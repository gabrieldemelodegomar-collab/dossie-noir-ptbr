"""Troca falas dentro dos FSB4 do cases_1_1.big.pc pelas versoes dubladas.

Uso: python -I audiopack.py <pasta_dub> [...] [--arq dlc.dlc1.big.pc] [--install]
  <pasta_dub> contem <hash>_<nome>.wav (saida do dublar.py).
Gera build/cases_1_1.big.pc a partir do original (backup/ se existir, senao o do jogo).
"""
import os, sys, struct, subprocess, shutil, tempfile, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bigpc, fsb4

GAME = os.environ.get("DOSSIE_JOGO", r"C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc")
FF = os.environ.get("DOSSIE_FFMPEG", "ffmpeg")
ARQ = 'cases_1_1.big.pc'

def mp3_frames(wav):
    """WAV -> MP3 48 kHz mono, sem ID3/Xing (so frames MPEG, como o FSB espera)."""
    tmp = tempfile.mktemp(suffix='.mp3')
    subprocess.run([FF, '-y', '-loglevel', 'error', '-i', wav, '-ac', '1', '-ar', '48000', '-c:a', 'libmp3lame',
                    '-b:a', '96k', '-write_xing', '0', '-id3v2_version', '0', tmp], check=True)
    data = open(tmp, 'rb').read(); os.remove(tmp)
    i = data.find(b'\xff\xfb')
    if i < 0: i = data.find(b'\xff\xf3')
    return data[max(i, 0):]

def mp3_samples(data):
    """Conta amostras PCM: 1152 por frame MPEG-1 Layer III."""
    br = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
    sr = {0: 44100, 1: 48000, 2: 32000}
    p = n = 0
    while p + 4 <= len(data) and data[p] == 0xFF and (data[p+1] & 0xE0) == 0xE0:
        b2 = data[p+2]; bri, sri, pad = b2 >> 4, (b2 >> 2) & 3, (b2 >> 1) & 1
        if bri in (0, 15) or sri == 3: break
        size = 144000 * br[bri] // sr[sri] + pad
        n += 1; p += size
    return n * 1152

def rebuild_fsb(old, newdata):
    info = fsb4.parse(old); assert info['n'] == 1
    s = info['samples'][0]
    b = bytearray(old[:48 + info['shdr']])
    struct.pack_into('<I', b, 12, len(newdata))           # datasize
    hp = s['hdr_off']
    ns = mp3_samples(newdata)
    struct.pack_into('<I', b, hp + 32, ns)                # lengthsamples
    struct.pack_into('<I', b, hp + 36, len(newdata))      # lengthcompressedbytes
    struct.pack_into('<I', b, hp + 40, 0)                 # loopstart
    struct.pack_into('<I', b, hp + 44, max(ns - 1, 0))    # loopend
    return bytes(b) + newdata

def main():
    global ARQ
    args = sys.argv[1:]
    if '--arq' in args:
        i = args.index('--arq'); ARQ = args[i + 1]; del args[i:i + 2]
    dubs = [x for x in args if not x.startswith('--')]
    if ARQ.startswith('dlc.'):   # DLC: parte do arquivo ja com o texto traduzido (build.py)
        src = os.path.join(ROOT, 'build', ARQ)
        if not os.path.exists(src): src = os.path.join(ROOT, 'backup', 'limpos', ARQ)
    else:
        src = os.path.join(ROOT, 'backup', ARQ)
        if not os.path.exists(src): src = os.path.join(GAME, ARQ)
    repl = {}
    for w in [w for d in dubs for w in glob.glob(os.path.join(d, '*.wav'))]:
        h = int(os.path.basename(w).split('_')[0], 16); repl[h] = w
    print('falas dubladas:', len(repl))
    os.makedirs(os.path.join(ROOT, 'build'), exist_ok=True)
    dst = os.path.join(ROOT, 'build', 'audio', ARQ) if ARQ.startswith('dlc.') else os.path.join(ROOT, 'build', ARQ)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    done = 0
    with open(src, 'rb') as f, open(dst, 'wb') as o:
        tab = bigpc.read_table(f)
        f.seek(0, 2); fend = f.tell(); f.seek(fend - 4); tstart = fend - struct.unpack('<I', f.read(4))[0]
        nexts = [e['off'] for e in tab[1:]] + [tstart]; newtab = []
        for e, nxt in zip(tab, nexts):
            disk = e['s3'] or (e['s1'] + e['s2']); pos = o.tell()
            f.seek(e['off']); data = f.read(disk)
            if e['hash'] in repl and data[:4] == b'FSB4' and not e['s3']:
                new = rebuild_fsb(data, mp3_frames(repl[e['hash']]))
                o.write(new); row = (e['hash'], pos >> 4, len(new), 0, 0); done += 1
            else:
                o.write(data); row = (e['hash'], pos >> 4, e['s1'], e['s2'], e['s3'])
            f.seek(e['off'] + disk); o.write(f.read(nxt - e['off'] - disk))
            if nxt != tstart: o.write(b'X' * (-o.tell() % 16))  # tabela final nao e alinhada
            newtab.append(row)
        tbl = struct.pack('<2I', 3, len(newtab)) + b''.join(struct.pack('<5I', *r) for r in newtab)
        o.write(tbl + struct.pack('<I', len(tbl) + 4))
    print('substituidas:', done, '->', dst)
    if '--install' in sys.argv:
        bk = os.path.join(ROOT, 'backup', ARQ)
        if not ARQ.startswith('dlc.') and not os.path.exists(bk): shutil.copyfile(os.path.join(GAME, ARQ), bk)
        shutil.copyfile(dst, os.path.join(GAME, ARQ)); print('instalado')

if __name__ == '__main__':
    main()
