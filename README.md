<p align="center"><img src="docs/imagens/logo-dossie-noir-ptbr.png" alt="Logo do Dossiê Noir PT-BR em vermelho e dourado" width="180"></p>

<h1 align="center">Dossiê Noir PT-BR</h1>

<p align="center"><b>Legendas, fontes e dublagem em português brasileiro para L.A. Noire (PC, Steam)</b><br>
Projeto de fãs, sem fins lucrativos · em desenvolvimento</p>

<p align="center"><a href="campanha/index.html"><img src="docs/imagens/site-topo.png" alt="Página do projeto: uma pasta de caso de 1947 com o título L.A. Noire, em português do Brasil" width="820"></a></p>

A [página do projeto](campanha/index.html) mostra o andamento, uma cena original com transcrição sincronizada (vozes sintéticas criadas do zero, sem clonar ninguém) e a convocação de vozes. A cena é refeita com `campanha/cena/gerar_cena.py`.

## Andamento

Contagem da central de dublagem em 7 de dezembro de 2026.

| Etapa | Feito | Total | |
| --- | ---: | ---: | --- |
| Falas catalogadas no jogo | 17.075 | 17.075 | `██████████` 100% |
| Falas com texto PT-BR pronto | 16.791 | 17.075 | `██████████` 98% |
| Falas com voz gerada | 9.919 | 16.791 | `██████░░░░` 59% |
| Falas conferidas pelo crivo automático | 8.869 | 16.791 | `█████░░░░░` 53% |
| Falas dentro do pacote de instalação atual | 1.878 | 16.791 | `█░░░░░░░░░` 11% |

| Parte do jogo | Voz gerada |
| --- | --- |
| Patrulha · Flashbacks · Trânsito · Homicídios | quase completa (98–99%) |
| Narcóticos | 91% |
| Incêndios | 10% |
| Crimes de rua · falas gerais · pedestres | ainda não começou |

Também prontos: todo o texto do jogo e dos DLCs em PT-BR, fontes com **ã/õ** de verdade, caderno, carimbos e menus traduzidos, títulos dos casos e manchetes de jornal refeitos, sincronia e ritmo das falas ajustados ao movimento da boca.

Em revisão: falas atrasadas em alguns casos, documentos do mundo (fotos de papel) ainda em inglês e um travamento que estamos investigando no pacote de documentos.

## Instalador

O `Instalar.exe` faz tudo sozinho:

1. **Acha o jogo**: lê a Steam (registro e todas as bibliotecas do `libraryfolders.vdf`), procura nos discos se precisar e, em último caso, pede a pasta.
2. **Confere a versão**: só mexe em arquivos que são o original da build 2382. Se algum já estiver modificado, manda verificar a integridade na Steam.
3. **Guarda os originais** em `final\pc\_DossieNoir_backup` (move, sem duplicar espaço) e confere o espaço livre antes.
4. **Monta os arquivos traduzidos** a partir do original da sua própria cópia e confere cada um por SHA-256 antes de trocar.
5. **Cria o atalho** "L.A. Noire PT-BR" na área de trabalho, que abre o jogo com `--language french`. Nesse modo o jogo mostra as transcrições das pistas, que também estão em PT-BR.
6. **Desinstalar** devolve os originais com um clique.

O pacote não leva nenhum arquivo inteiro do jogo: guarda só as partes que mudam, e o instalador refaz o resto a partir da cópia de quem instala.

| Arquivo | Para que serve |
| --- | --- |
| [`instalador/Instalador.cs`](instalador/Instalador.cs) | Código do instalador (C# 5, compila com o .NET Framework que já vem no Windows) |
| [`instalador/compilar.ps1`](instalador/compilar.ps1) | Gera `instalador/dist/Instalar.exe` |
| [`instalador/montar_pacote.py`](instalador/montar_pacote.py) | Compara os arquivos modificados com os originais e monta a pasta `pacote/` |

Para montar um pacote a partir de uma instalação de trabalho:

```powershell
python -I instalador\montar_pacote.py --origem-mod "<pasta do jogo>\final\pc" --limpos <backup> --limpos <backup>\limpos --saida <saida>\pacote
```

Depois, coloque `Instalar.exe` e a pasta `pacote` lado a lado e distribua os dois juntos. Use `--sem-audio` para um pacote só com texto, fontes e texturas.

> **Sobre as vozes.** O protótipo usa clones de timbre dos atores originais e fica só no PC de quem desenvolve. Por isso ainda não há pacote público com dublagem. A versão pública vai usar **vozes de pessoas que autorizaram o uso**. Se você dubla, ou quer emprestar sua voz a um personagem, abra uma *issue*.

## Como ajudar

- **Vozes**: dubladores, profissionais ou amadores, para dar voz aos personagens com autorização por escrito.
- **Revisão**: jogar um caso e anotar falas fora de tempo, cortadas ou com pronúncia estranha.
- **Código**: ferramentas em Python para os formatos `.big.pc`, `.wad.pc`, FSB4, DDS e ATB, todas em [`tools/`](tools/).
- **Apoio financeiro**: veja abaixo.

## Apoie o projeto

O apoio paga a manutenção das ferramentas, gravações com vozes autorizadas e revisão de áudio. Apoiar é voluntário e não dá acesso a arquivos do jogo nem às vozes do protótipo. Veja a [proposta de patrocínio](docs/patrocinio.md).

- **Pix / LivePix**: o jeito mais simples e barato para quem está no Brasil *(link em breve)*
- **APOIA.se**: para apoio mensal *(link em breve)*
- **GitHub Sponsors**: botão *Sponsor* no topo do repositório, quando a conta for aprovada

## Estrutura do repositório

| Pasta | Conteúdo |
| --- | --- |
| `instalador/` | Instalador automático e montador de pacote |
| `pipeline/` | Central de dublagem local: orquestrador, painel web e inventário do build |
| `tools/` | Extração, adaptação de texto, geração de voz, sincronização, fontes e reempacotamento |
| `gps/` | Experimento de GPS para o minimapa, independente da dublagem |
| `campanha/` | Página do projeto, demonstração original, teaser, capa e textos |
| `docs/` | Estado do trabalho, operação e patrocínio |

Para retomar o desenvolvimento no Windows, veja o [guia de operação](docs/operacao.md).

## Créditos e avisos

- L.A. Noire é marca da Rockstar Games e da Take-Two Interactive. Este é um projeto de fãs sem afiliação. É preciso ter o jogo original da Steam.
- Parte do texto-base vem das traduções de fãs da **Tribo Gamer/GGames** e da revisão do **Senazz**. Esse texto só entra em um pacote público com a autorização deles.
- Nenhum arquivo do jogo, chave ou executável da Rockstar é hospedado aqui.
