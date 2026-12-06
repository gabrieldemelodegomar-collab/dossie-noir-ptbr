import sys,glob,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import fontpatch
from PIL import Image
rows=[]
for f in sorted(glob.glob('extracted/wad/out/fonts/*.fnt')):
    if 'japanese' in f or 'debug' in f: continue
    nf,nd,added=fontpatch.patch(open(f,'rb').read(), open(f[:-4]+'_0.dds','rb').read())
    blocks=fontpatch.parse_fnt(nf); ch=fontpatch.chars_of([b for b in blocks if b[0]==4][0][1])
    img,_=fontpatch.dds_to_img(nd)
    txt='OPÇÕES Não ação AÇÃO Ñ ñ'
    off=-min(ch[ord(c)][6] for c in txt if c!=' ')
    lh=max(ch[ord(c)][6]+ch[ord(c)][4] for c in txt if c!=' ')+off+4
    tw=sum(ch[ord(c)][7] for c in txt)+10
    out=Image.new('RGBA',(tw,lh),(90,90,90,255)); x=4
    for c in txt:
        g=ch[ord(c)]
        out.alpha_composite(img.crop((g[1],g[2],g[1]+g[3],g[2]+g[4])),(max(0,x+g[5]),g[6]+off)); x+=g[7]
    rows.append(out)
W=max(r.width for r in rows); H=sum(r.height for r in rows)
sheet=Image.new('RGBA',(W,H),(20,20,20,255)); y=0
for r in rows: sheet.paste(r,(0,y)); y+=r.height
sheet.save('preview/todas_fontes.png')
