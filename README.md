<p align="center"><img src="docs/imagens/logo-dossie-noir-ptbr.png" alt="Logo do Dossiê Noir PT-BR em vermelho e dourado" width="180"></p>

<h1 align="center">Dossiê Noir PT-BR</h1>

<p align="center"><b>Legendas, fontes e dublagem em português brasileiro para L.A. Noire (PC, Steam)</b><br>
Projeto de fãs, sem fins lucrativos · em desenvolvimento</p>

<p align="center"><a href="https://gabriel.tail39b60b.ts.net:8443/"><img src="docs/imagens/site-topo.png" alt="Página do Dossiê Noir: uma pasta de caso de 1947" width="820"></a></p>

Na [página do projeto](https://gabriel.tail39b60b.ts.net:8443/#fita), você pode ouvir trechos dublados de **Sem Garantia** e **Reflexo** e acompanhar o andamento. O repositório também inclui uma [demonstração original](campanha/index.html) com vozes sintéticas genéricas.

## Andamento

Contagem da central de dublagem em 7 de dezembro de 2026.

| Etapa | Feito | Total | |
| --- | ---: | ---: | --- |
| Falas catalogadas no jogo | 17.075 | 17.075 | `██████████` 100% |
| Falas com texto PT-BR pronto | 16.791 | 17.075 | `██████████` 98% |
| Falas com voz gerada | 9.919 | 16.791 | `██████░░░░` 59% |
| Falas conferidas pelo crivo automático | 8.869 | 16.791 | `█████░░░░░` 53% |
| Entradas de áudio no pacote Piloto 0.2 | 7.626 | 16.791 | 45% |

| Parte do jogo | Voz gerada |
| --- | --- |
| Patrulha · Flashbacks · Trânsito · Homicídios | quase completa (98–99%) |
| Narcóticos | 91% |
| Incêndios | 10% |
| Crimes de rua · falas gerais · pedestres | ainda não começou |

Também prontos: todo o texto do jogo e dos DLCs em PT-BR, fontes com **ã/õ** de verdade, caderno, carimbos e menus traduzidos, títulos dos casos e manchetes de jornal refeitos, sincronia e ritmo das falas ajustados ao movimento da boca.

Em revisão: falas atrasadas em alguns casos, documentos do mundo (fotos de papel) ainda em inglês e um travamento que estamos investigando no pacote de documentos.

## Instalador

O **Piloto 0.2** tem um instalador para Windows com o visual do site. A edição testada reúne legendas, fontes, títulos e dublagem parcial. Os documentos experimentais do cenário continuam em investigação.

1. Com o jogo fechado, extraia o pacote inteiro e mantenha `Instalar.exe` e a pasta `pacote` juntos. Deixe cerca de **8 GB livres** no disco do jogo.
2. Abra o instalador. Ele procura a instalação da Steam ou permite apontar manualmente a pasta que contém `LANoire.exe`.
3. Em **Instalar o mod**, ele verifica os arquivos-base, prepara todos os arquivos novos e confere os hashes SHA-256 antes de aplicá-los. Os originais ficam em `final\pc\_DossieNoir_backup`.
4. Use o atalho opcional **L.A. Noire PT-BR** ou selecione **Français** no launcher para ver as transcrições das pistas em português. Para reverter, use **Restaurar originais**.

A instalação e a restauração dos **12 arquivos** foram testadas em uma cópia isolada, com conferência por SHA-256.

O pacote não leva nenhum arquivo inteiro do jogo: guarda só as partes que mudam, e o instalador refaz o resto a partir da cópia de quem instala.

| Arquivo | Para que serve |
| --- | --- |
| [`instalador/Instalador.cs`](instalador/Instalador.cs) | Código do instalador (C# 5, compila com o .NET Framework que já vem no Windows) |
| [`instalador/Instalacao.cs`](instalador/Instalacao.cs) | Validação, aplicação do mod, backup e restauração |
| [`instalador/compilar.ps1`](instalador/compilar.ps1) | Gera `instalador/dist/Instalar.exe` |
| [`instalador/montar_pacote.py`](instalador/montar_pacote.py) | Compara os arquivos modificados com os originais e monta a pasta `pacote/` |

Para montar um pacote a partir de uma instalação de trabalho:

```powershell
python -I instalador\montar_pacote.py --origem-mod "<pasta do jogo>\final\pc" --limpos <backup> --limpos <backup>\limpos --saida <saida>\pacote
```

Coloque `Instalar.exe` e a pasta `pacote` lado a lado para testar sua montagem local. Use `--sem-audio` para um pacote só com texto, fontes e texturas.

> **Sobre as vozes.** O protótipo usa clones de timbre dos atores originais e fica só no PC de quem desenvolve. Por isso não há pacote público com dublagem.

## Como ajudar

- **Revisão**: jogar um caso e anotar falas fora de tempo, cortadas ou com pronúncia estranha.
- **Código**: ferramentas em Python para os formatos `.big.pc`, `.wad.pc`, FSB4, DDS e ATB, todas em [`tools/`](tools/).
- **Apoio financeiro**: veja abaixo.

## Apoie o projeto

O apoio paga o computador e a energia da esteira de dublagem, a revisão de áudio e a manutenção das ferramentas. Apoiar é voluntário e não dá acesso a arquivos do jogo nem às vozes do protótipo. Veja a [proposta de patrocínio](docs/patrocinio.md).

- [**Apoie com R$ 1 ou mais via Pix**](https://gabriel.tail39b60b.ts.net:8443/#apoio).
- O GitHub Sponsors ainda aguarda ativação.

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
