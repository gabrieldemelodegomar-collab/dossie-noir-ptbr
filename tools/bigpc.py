"""Leitor/extrator de arquivos .big.pc do L.A. Noire (PC, archive_type 3).

Formato (little-endian):
  - ultimos 4 bytes: distancia do fim ate a tabela
  - tabela: uint32 tipo(=3), uint32 n, depois n x (hash, offset>>4, size1, size2, size3)
  - entrada comeca com 'sges' => segmento em blocos deflate cru; senao, dados crus.
"""
import struct, sys, zlib, os

def read_table(f):
    f.seek(0, 2); fsize = f.tell()
    f.seek(fsize - 4); back = struct.unpack('<I', f.read(4))[0]
    f.seek(fsize - back)
    typ, n = struct.unpack('<2I', f.read(8))
    if typ != 3:
        raise ValueError(f'tipo de arquivo {typ} nao suportado')
    rows = [struct.unpack('<5I', f.read(20)) for _ in range(n)]
    return [dict(hash=h, off=o << 4, s1=a, s2=b, s3=c) for h, o, a, b, c in rows]

def read_entry(f, e):
    f.seek(e['off'])
    magic = f.read(4)
    if magic == b'sges':
        typ, nch, u0 = struct.unpack('<HHI', f.read(8))
        f.read(4 * u0)
        chunks = [struct.unpack('<HBB', f.read(4)) for _ in range(nch)]
        pos = f.tell()
        pos = (pos + 15) & ~15
        f.seek(pos)
        out = bytearray()
        for size, flags, coeff in chunks:
            real = size + 0x10000 * coeff
            data = f.read(real)
            out += zlib.decompress(data, -15) if flags & 0x10 else data
        return bytes(out), True
    f.seek(e['off'])
    size = e['s3'] or (e['s1'] + e['s2'])
    return f.read(size), False

if __name__ == '__main__':
    cmd, path = sys.argv[1], sys.argv[2]
    with open(path, 'rb') as f:
        tab = read_table(f)
        if cmd == 'list':
            print(len(tab), 'entradas')
            for e in tab[:int(sys.argv[3]) if len(sys.argv) > 3 else 20]:
                print(f"{e['hash']:08x} off={e['off']:#x} s1={e['s1']} s2={e['s2']} s3={e['s3']}")
        elif cmd == 'extract':
            outdir = sys.argv[3]; os.makedirs(outdir, exist_ok=True)
            for e in tab:
                data, seg = read_entry(f, e)
                with open(os.path.join(outdir, f"{e['hash']:08x}.bin"), 'wb') as o:
                    o.write(data)
            print('ok', len(tab))
