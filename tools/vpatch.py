"""Aplica um arquivo VPatch (formato 'VPAT', usado pelo instalador NSIS da traducao antiga).

Formato (deduzido e conferido pelo MD5 do resultado):
  'VPAT', u32 n (bit 31 = modo MD5)
  por patch: u32 blocos, md5 origem(16), md5 destino(16), u32 tamanho_corpo, corpo
  bloco: 1/2/3 = copia da origem (tamanho u8/u16/u32, offset u32); 5/6/7 = insere (tamanho u8/u16/u32 + dados); 255 = FILETIME (8 bytes)
Uso: python -I vpatch.py <patch> <origem> <saida>
"""
import sys, struct, hashlib

def patches(p):
    assert p[:4] == b'VPAT'
    n = struct.unpack_from('<I', p, 4)[0]; md5 = bool(n & 0x80000000); n &= 0x7FFFFFFF; assert md5
    pos = 8
    for _ in range(n):
        blocos = struct.unpack_from('<I', p, pos)[0]; src = p[pos+4:pos+20]; dst = p[pos+20:pos+36]
        tam = struct.unpack_from('<I', p, pos+36)[0]; corpo = p[pos+40:pos+40+tam]
        yield blocos, src, dst, corpo
        pos += 40 + tam

def aplicar(corpo, blocos, origem):
    out = bytearray(); q = 0
    for _ in range(blocos):
        t = corpo[q]; q += 1
        if t in (1, 2, 3):
            fmt = {1: '<B', 2: '<H', 3: '<I'}[t]; sz = struct.unpack_from(fmt, corpo, q)[0]; q += struct.calcsize(fmt)
            off = struct.unpack_from('<I', corpo, q)[0]; q += 4
            out += origem[off:off+sz]
        elif t in (5, 6, 7):
            fmt = {5: '<B', 6: '<H', 7: '<I'}[t]; sz = struct.unpack_from(fmt, corpo, q)[0]; q += struct.calcsize(fmt)
            out += corpo[q:q+sz]; q += sz
        elif t == 255:
            q += 8      # data/hora do arquivo de destino (FILETIME), sem efeito no conteudo
        else:
            raise ValueError(f'bloco desconhecido {t} em {q-1}')
    return bytes(out)

def main():
    p = open(sys.argv[1], 'rb').read(); origem = open(sys.argv[2], 'rb').read()
    m = hashlib.md5(origem).digest()
    for blocos, src, dst, corpo in patches(p):
        if src == m:
            out = aplicar(corpo, blocos, origem)
            ok = hashlib.md5(out).digest() == dst
            print('patch aplicado, md5 destino', 'OK' if ok else 'DIFERENTE', len(out))
            if ok: open(sys.argv[3], 'wb').write(out)
            return 0 if ok else 1
    print('nenhum patch corresponde a esta origem'); return 2

if __name__ == '__main__':
    sys.exit(main())
