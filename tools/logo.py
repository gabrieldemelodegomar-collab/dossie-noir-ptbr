"""Refaz o logo da tela inicial trocando a linha 'VERSAO BRASILEIRA TRIBO GAMER' pela nossa marca.
Le a textura da Tribo (DXT1), apaga a faixa do texto, escreve o novo e salva DDS BGRA 32 bits.
Uso: python -I logo.py <entrada.dds> <saida.dds> [preview.png]
"""
import sys, io, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BRANCO = (232, 232, 232); AMARELO = (240, 172, 0)
PARTES = [('VERSÃO BRASILEIRA ', BRANCO), ('DOSSIÊ NOIR', AMARELO)]
FAIXA = (190, 222)          # linhas (imagem em pe) ocupadas pelo texto antigo
CAPS = 13                   # altura das maiusculas no original (px)
TRACK = 4                   # espacamento extra entre letras

def ler_dds(path):
    d = bytearray(open(path, 'rb').read())
    struct.pack_into('<I', d, 4, 124); struct.pack_into('<I', d, 76, 32)   # cabecalho torto da Tribo
    return Image.open(io.BytesIO(bytes(d))).convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM)

def salvar_dds(im, path):
    w, h = im.size
    px = np.array(im.transpose(Image.FLIP_TOP_BOTTOM).convert('RGBA'))[:, :, [2, 1, 0, 3]]   # BGRA
    hdr = struct.pack('<4s7I44x', b'DDS ', 124, 0x100F, h, w, w * 4, 0, 0)
    pf = struct.pack('<8I', 32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    caps = struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    open(path, 'wb').write(hdr + pf + caps + px.tobytes())

def fonte(size):
    f = ImageFont.truetype(r'C:\Windows\Fonts\bahnschrift.ttf', size)
    try: f.set_variation_by_name('Bold SemiCondensed')
    except Exception:
        try: f.set_variation_by_name('Bold')
        except Exception: pass
    return f

def main():
    im = ler_dds(sys.argv[1])
    a = np.array(im); a[FAIXA[0]:FAIXA[1], :, :3] = 0; im = Image.fromarray(a)
    size = 10
    while fonte(size + 1).getbbox('E')[3] - fonte(size + 1).getbbox('E')[1] <= CAPS: size += 1
    f = fonte(size)
    letras = [(ch, cor) for txt, cor in PARTES for ch in txt]
    larg = sum(f.getlength(ch) + TRACK for ch, _ in letras) - TRACK
    x = (im.width - larg) / 2
    top = f.getbbox('E')[1]; base_y = 211 - CAPS + 1 - top
    dr = ImageDraw.Draw(im)
    for ch, cor in letras:
        dr.text((x, base_y), ch, font=f, fill=cor + (255,))
        x += f.getlength(ch) + TRACK
    salvar_dds(im, sys.argv[2])
    if len(sys.argv) > 3: im.convert('RGB').save(sys.argv[3])
    print('logo salvo', sys.argv[2], 'fonte', size)

if __name__ == '__main__':
    main()
