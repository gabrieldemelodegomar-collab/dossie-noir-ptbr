import struct, sys, glob, os
NEED = 'ãõçâêôáéíóúàÃÕÇÂÊÔÁÉÍÓÚÀü'
def chars(path):
    d = open(path, 'rb').read(); assert d[:4] == b'BMF\x03'
    p = 4; ids = set(); pages = []
    while p < len(d):
        t, sz = d[p], struct.unpack_from('<I', d, p+1)[0]; b = d[p+5:p+5+sz]
        if t == 3: pages = [x.decode() for x in b.split(b'\0') if x]
        if t == 4:
            for i in range(0, sz, 20): ids.add(struct.unpack_from('<I', b, i)[0])
        p += 5 + sz
    return ids, pages
for f in sorted(glob.glob(sys.argv[1])):
    ids, pages = chars(f)
    miss = ''.join(c for c in NEED if ord(c) not in ids)
    print(f"{os.path.basename(f):38} glifos={len(ids):4} faltando: {miss or '-'}  paginas={pages}")
