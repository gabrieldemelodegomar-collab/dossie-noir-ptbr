"""Le cabecalho FSB4 (FMOD 4). Retorna lista de amostras."""
import struct
def parse(b):
    assert b[:4] == b'FSB4'
    n, shdr, dsize, ver, mode = struct.unpack_from('<5I', b, 4)
    p = 48; out = []
    off = 48 + shdr
    for i in range(n):
        size = struct.unpack_from('<H', b, p)[0]
        name = b[p+2:p+32].split(b'\0')[0].decode('latin1')
        lsamp, csize, ls, le, smode, freq, vol, pan, pri, chans = struct.unpack_from('<6I3hH', b, p+32)
        out.append(dict(name=name, samples=lsamp, csize=csize, mode=smode, freq=freq, chans=chans, data_off=off, hdr_off=p, hdr_size=size))
        off += csize; p += size
    return dict(n=n, shdr=shdr, dsize=dsize, ver=ver, mode=mode, samples=out)
