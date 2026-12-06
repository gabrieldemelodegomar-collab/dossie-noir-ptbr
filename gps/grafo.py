"""Monta o grafo de ruas a partir do populated.roads.uber.dev.big.pc e calcula rotas (A*).

Fase 1: os pontos das linhas de rua sao achados como triplas float32 (x, altura, z) plausiveis.
O grafo liga cada ponto aos vizinhos a ate LIG metros (distancia 3D, para nao misturar viaduto e rua de baixo).
Uso:
  python -I grafo.py montar            -> gps/dados/grafo.npz
  python -I grafo.py rota x1 z1 x2 z2  -> gps/preview/rota.png
"""
import sys, os, heapq
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
GAME = os.environ.get("DOSSIE_JOGO", r"C:\Program Files (x86)\Steam\steamapps\common\L.A.Noire\final\pc")
DADOS = os.path.join(HERE, 'dados'); PREV = os.path.join(HERE, 'preview')
LIG = 9.0

def pontos():
    import bigpc
    out = []
    with open(os.path.join(GAME, 'populated.roads.uber.dev.big.pc'), 'rb') as f:
        for e in bigpc.read_table(f):
            d, _ = bigpc.read_entry(f, e)
            for al in range(4):
                a = np.frombuffer(d[al:len(d) - ((len(d) - al) % 4)], dtype='<f4')
                if len(a) < 3: continue
                x, y, z = a[:-2], a[1:-1], a[2:]
                with np.errstate(invalid='ignore'):
                    m = (np.isfinite(x) & np.isfinite(y) & np.isfinite(z) & (np.abs(x) > 20) & (np.abs(x) < 6000)
                         & (np.abs(z) > 20) & (np.abs(z) < 6000) & (np.abs(y) < 200) & (np.abs(y) > 0.01))
                i = np.where(m)[0]; out.append(np.stack([x[i], y[i], z[i]], 1))
    P = np.unique(np.round(np.concatenate(out), 1), axis=0)
    return P

def montar():
    from scipy.spatial import cKDTree
    P = pontos(); t = cKDTree(P)
    pares = t.query_pairs(LIG, output_type='ndarray')
    # descarta pontos isolados (lixo que nao e rua): fica so o que tem >= 2 vizinhos
    grau = np.bincount(pares.ravel(), minlength=len(P))
    ok = grau >= 2; novo = -np.ones(len(P), int); novo[ok] = np.arange(ok.sum())
    pares = pares[ok[pares[:, 0]] & ok[pares[:, 1]]]; P = P[ok]; pares = novo[pares]
    os.makedirs(DADOS, exist_ok=True)
    np.savez_compressed(os.path.join(DADOS, 'grafo.npz'), P=P, E=pares)
    print('pontos', len(P), 'ligacoes', len(pares))

def carregar():
    d = np.load(os.path.join(DADOS, 'grafo.npz')); P, E = d['P'], d['E']
    adj = [[] for _ in range(len(P))]
    w = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    for (a, b), c in zip(E, w): adj[a].append((b, c)); adj[b].append((a, c))
    return P, adj

def mais_perto(P, x, z):
    return int(np.argmin((P[:, 0] - x) ** 2 + (P[:, 2] - z) ** 2))

def astar(P, adj, s, g):
    gx = P[g]; dist = {s: 0.0}; prev = {}; fila = [(0.0, s)]
    while fila:
        _, u = heapq.heappop(fila)
        if u == g: break
        du = dist[u]
        for v, c in adj[u]:
            nd = du + c
            if nd < dist.get(v, 1e18):
                dist[v] = nd; prev[v] = u
                heapq.heappush(fila, (nd + float(np.linalg.norm(P[v] - gx)), v))
    if g not in dist: return None
    cam = [g]
    while cam[-1] != s: cam.append(prev[cam[-1]])
    return cam[::-1]

def preview(P, cam, nome):
    from PIL import Image, ImageDraw
    lo = P[:, [0, 2]].min(0); hi = P[:, [0, 2]].max(0); W = 1600
    def xy(p): return ((p[0] - lo[0]) / (hi[0] - lo[0]) * (W - 1), W - 1 - (p[2] - lo[1]) / (hi[1] - lo[1]) * (W - 1))
    im = Image.new('RGB', (W, W), (12, 12, 16)); dr = ImageDraw.Draw(im)
    for p in P[::2]: dr.point(xy(p), fill=(90, 90, 100))
    if cam:
        dr.line([xy(P[i]) for i in cam], fill=(255, 200, 0), width=4)
        for i, cor in ((cam[0], (60, 200, 255)), (cam[-1], (255, 60, 60))):
            x, y = xy(P[i]); dr.ellipse((x - 8, y - 8, x + 8, y + 8), fill=cor)
    os.makedirs(PREV, exist_ok=True); im.save(os.path.join(PREV, nome)); print('preview', nome)

if __name__ == '__main__':
    if sys.argv[1] == 'montar': montar()
    elif sys.argv[1] == 'rota':
        x1, z1, x2, z2 = map(float, sys.argv[2:6]); P, adj = carregar()
        cam = astar(P, adj, mais_perto(P, x1, z1), mais_perto(P, x2, z2))
        print('rota', 'nao encontrada' if cam is None else f'{len(cam)} pontos, '
              f'{sum(np.linalg.norm(P[a] - P[b]) for a, b in zip(cam, cam[1:])):.0f} m')
        preview(P, cam, 'rota.png')
