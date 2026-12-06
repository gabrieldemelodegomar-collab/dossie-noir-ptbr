"""Mapa RTTI do LANoire.exe (x86, MSVC): classe -> endereco da vtable e funcoes virtuais.
Uso: python -I rtti.py [filtro_regex]   -> gps/re/vtables.txt (tudo) e imprime o que casar com o filtro
"""
import struct, re, sys, os
EXE = r'C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\LANoire.exe'
HERE = os.path.dirname(os.path.abspath(__file__))

d = open(EXE, 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]; opt = pe + 24
BASE = struct.unpack_from('<I', d, opt + 28)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]; so = opt + struct.unpack_from('<H', d, pe + 20)[0]
SECS = {}
for i in range(nsec):
    n, vs, va, rs, ro = struct.unpack_from('<8sIIII', d, so + 40 * i)
    SECS[n.rstrip(b'\0').decode()] = (va, vs, rs, ro)

def sec_bytes(name):
    va, vs, rs, ro = SECS[name]; return BASE + va, d[ro:ro + rs]

def va2off(v):
    for va, vs, rs, ro in SECS.values():
        if BASE + va <= v < BASE + va + rs: return ro + v - BASE - va

def main():
    flt = re.compile(sys.argv[1]) if len(sys.argv) > 1 else None
    dva, data = sec_bytes('.data'); rva, rdata = sec_bytes('.rdata')
    cva, code = sec_bytes('.1911')
    # TypeDescriptors (.data): pVFTable, spare, ".?AV...\0"
    tds = {}
    for m in re.finditer(rb'\.\?A[VU][^\0]{1,400}\0', data):
        tds[dva + m.start() - 8] = m.group()[:-1].decode('latin1')
    # COLs (.rdata): sig=0, offset, cdOffset, pTD, pCHD
    cols = {}
    for o in range(0, len(rdata) - 20, 4):
        sig, off, cd, td = struct.unpack_from('<4I', rdata, o)
        if sig == 0 and td in tds and off < 0x1000:
            cols[rva + o] = (tds[td], off)
    # vtables: dword == COL, seguido de ponteiros para codigo
    out = []
    lo, hi = cva, cva + len(code)
    for o in range(0, len(rdata) - 4, 4):
        v = struct.unpack_from('<I', rdata, o)[0]
        if v in cols:
            vt = rva + o + 4; funcs = []
            p = o + 4
            while p + 4 <= len(rdata):
                f = struct.unpack_from('<I', rdata, p)[0]
                if not (lo <= f < hi): break
                funcs.append(f); p += 4
                if (rva + p) in [c for c in ()]: break
            name, off = cols[v]
            out.append((name, off, vt, funcs))
    with open(os.path.join(HERE, 'vtables.txt'), 'w', encoding='utf-8') as fo:
        for name, off, vt, funcs in sorted(out):
            fo.write(f'{name}\toff={off}\tvtable={vt:#x}\tn={len(funcs)}\t' + ' '.join(f'{x:#x}' for x in funcs[:80]) + '\n')
    print('classes com vtable:', len(out))
    if flt:
        for name, off, vt, funcs in sorted(out):
            if flt.search(name): print(f'{name} off={off} vtable={vt:#x} funcoes={len(funcs)}')

if __name__ == '__main__':
    main()
