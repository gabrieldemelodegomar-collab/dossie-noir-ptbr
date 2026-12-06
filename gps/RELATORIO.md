# Mod GPS — rota traçada no minimapa (L.A. Noire PC)

## Pesquisa (05/12/2026)
- Não existe mod de GPS pronto para o L.A. Noire. O jogo original só mostra o ponto do destino.
- O parceiro já calcula rota internamente (ele fala "vire à esquerda"), mas o minimapa não a desenha.

## Fase 1 — malha de ruas (FEITO: prova de conceito)
- `final\pc\populated.roads.uber.dev.big.pc`: 667 blocos `ptM#` com as linhas das ruas.
- Coordenadas em float32 (x, altura, z); x e z ≈ ±5.700 m. Plotagem: `preview\estradas_xz.png` (LA reconhecível).
- Próximo: decodificar o formato `ptM#` (nós, ligações, mão de direção) ou montar o grafo por proximidade dos pontos.

### Formato ptM# (notas)
- Cabeçalho `ptM#` + versão 7 + esquema de tipos (u16), depois blocos com marca `ROAD`.
- Cada peça de rua tem matrizes 4x4 (rotação + posição no mundo, ex. -1696.70, 84.95, 1784.99)
  e geometria local das faixas (offsets ±6 m, ±2,31 m = largura das pistas), larguras 9–12 m.
- Pontos soltos são esparsos (retas longas têm poucos pontos): grafo por proximidade a 9 m não conecta
  (`grafo.py montar` → 21.067 pontos, rota não encontrada). Precisa decodificar a ligação entre as peças
  (pontas das peças / junções) — próximo passo.

## Fase 2 — rota (A*)
- Grafo das ruas → A* do ponto do jogador até o destino; recálculo quando sair da rota (> ~15 m da linha).

## Fase 3 — ligar no jogo (precisa do jogo aberto)
- Ler da memória do jogo: posição do jogador, direção da câmera, destino marcado no mapa e zoom do minimapa.
- Desenhar a rota DENTRO do jogo (decisão do Gabriel: nada de overlay/janela por cima):
  DLL própria carregada pelo jogo, desenhando no HUD do minimapa.

## Fase 3 — dentro do jogo (DLL própria `dinput8.dll`, código em `src\`) — 05/12
Sonda v1/v2 rodaram no jogo sem travar. Render: **Direct3D 9** (d3d11 não carregado). Tela 3840x2160.
Mapa RTTI: `re\vtables.txt` (7.558 classes). Desmontagem: dumpbin do Build Tools (`re\*.asm`).

Confirmado em memória (build 2382):
| dado | onde | obs |
|---|---|---|
| posição do jogador (x, altura, z) | `NavigationManager + 0x1170` | singleton; this visto = 0x14816880/0x14810880 (muda por sessão) |
| destino marcado no mapa (x, y, z) | `NavigationManager + 0x10C0` | zera ao chegar |
| centro do minimapa na tela (px) | `UIMiniMap + 0x70/0x74` | (463, 1775) em 4K |
| retângulo do minimapa | `UIMiniMap + 0x160..0x16C` | 480x480 em (222,1534) |
| rotação do minimapa (rad) | `UIMiniMap + 0x128` | ≈ 3π/2 − rumo da câmera |
| zoom do minimapa | `UIMiniMap + 0x11C` | 0,5 dirigindo rápido … 2,4 a pé |
| jogador em pixels do mapa | `UIMiniMap + 0xD4/0xD8` | u ≈ 0,5927·z + 3957 ; v ≈ −0,6005·x + 3174 |

- `NavigationManager` vtable[2..5] são callbacks de streaming das ruas (IRoadNetworkWatcher), não a rota.
- O ícone fixo em `UIMiniMap+0x4C0` não é o destino (fica parado) — provável marcador de norte.

Próximos passos:
1. Rota: A* próprio sobre as ruas (decodificar ligação das peças `ptM#`/RoadNetworkChunk) **ou** achar o caminho
   que o parceiro usa (código das falas "next left": procurar quem lê `partner_directions`).
2. Desenho: hook em `IDirect3DDevice9::EndScene`/no fim do render do UIMiniMap, desenhar a polilinha com recorte
   circular usando centro/rotação/zoom acima; calibrar a escala com um teste de marcador no destino.
