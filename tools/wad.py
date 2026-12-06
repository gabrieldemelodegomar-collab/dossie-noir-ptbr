import struct, sys, os
def read_wad(path):
    f = open(path, 'rb'); assert f.read(4) == b'WAD\x01'
    n = struct.unpack('<I', f.read(4))[0]
    ents = [struct.unpack('<3I', f.read(12)) for _ in range(n)]
    f.seek(max(o + s for o, s in [(e[1], e[2]) for e in ents]))
    names = []
    for _ in range(n):
        l = struct.unpack('<H', f.read(2))[0]; names.append(f.read(l).decode('latin1'))
    return f, [dict(hash=h, off=o, size=s, name=nm) for (h, o, s), nm in zip(ents, names)]
if __name__ == '__main__':
    f, ents = read_wad(sys.argv[2])
    if sys.argv[1] == 'list':
        for e in ents: print(f"{e['off']:>10} {e['size']:>9} {e['name']}")
    elif sys.argv[1] == 'extract':
        out = sys.argv[3]
        for e in ents:
            p = os.path.join(out, e['name'].replace('/', os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True)
            f.seek(e['off']); open(p, 'wb').write(f.read(e['size']))
        print('ok', len(ents))
