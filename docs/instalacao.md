# Instalação no Windows

## Qual arquivo baixar?

| Quero | Onde encontro |
| --- | --- |
| Ouvir como a dublagem ficou | [Fita de Reflexo e Sem Garantia no site](https://gabriel.tail39b60b.ts.net:8443/#fita) |
| Abrir uma demonstração sem o jogo | ZIP **Demonstracao-Dossie-Noir.zip** na [página de downloads](https://github.com/gabrieldemelodegomar-collab/dossie-noir-ptbr/releases/latest). Inclui uma cena original com vozes sintéticas. |
| Baixar o aplicativo do instalador | [Download direto no site](https://gabriel.tail39b60b.ts.net:8443/downloads/Dossie-Noir-Instalador-Windows.zip) · [Download pelo GitHub](https://github.com/gabrieldemelodegomar-collab/dossie-noir-ptbr/releases/latest/download/Dossie-Noir-Instalador-Windows.zip). O aplicativo precisa da pasta `pacote` para instalar o mod. |
| Instalar o piloto que já tenho | Use o `Instalar.exe` que acompanha o seu ZIP e siga os passos abaixo. O ZIP com a tradução e a dublagem é de uso pessoal. |

O ZIP público contém o aplicativo e o guia. A tradução e as vozes do piloto ainda estão em revisão para lançamento público.

## Se você já tem o pacote do piloto

![Janela do instalador do Dossiê Noir com escolha da pasta, instalação e restauração](imagens/instalador-windows.png)

1. Feche o jogo. Use a edição Steam para Windows, build 2382, e tenha cerca de **10 GB livres** no disco do jogo.
2. Extraia o ZIP inteiro. Deixe `Instalar.exe` e a pasta `pacote` no mesmo local.
3. Abra `Instalar.exe` e confirme a instalação encontrada. Se precisar indicar a pasta manualmente, escolha a que contém `LANoire.exe`.
4. Clique em **Instalar o mod**. Aguarde a mensagem de conclusão. O instalador prepara e confere os arquivos por SHA-256 e guarda os originais.
5. Abra pelo atalho opcional **L.A. Noire PT-BR**. Se preferir abrir pela biblioteca, vá em **Steam → Biblioteca → L.A. Noire → Propriedades → Geral → Opções de inicialização** e coloque `--language french` para exibir as transcrições das pistas.

## Como voltar ao jogo original

Feche o jogo, aponte o mesmo diretório e clique em **Restaurar originais**. O backup criado pelo aplicativo fica em `final\pc\_DossieNoir_backup`. Remova a opção `--language french` se a adicionou.

## Quando a instalação não avança

| Mensagem ou sintoma | O que conferir |
| --- | --- |
| A pasta do pacote está ausente | Se você tem o piloto completo, use **Extrair tudo** e execute o aplicativo na pasta em que o ZIP foi extraído. |
| O instalador não encontra o jogo | Selecione manualmente a pasta que contém `LANoire.exe`, acima de `final\pc`. |
| Arquivo-base incompatível | Um mod anterior ou outro build pode ter alterado a base. Faça backup dos seus mods antes de restaurar os arquivos pela Steam. |
| Pistas fotografadas continuam em inglês | Use o atalho opcional ou o argumento da Steam. O argumento habilita a transcrição onde o jogo oferece esse recurso. |
| Uma fala está em inglês ou fora de tempo | Anote o nome do caso, o personagem e o momento em que aconteceu. [Relatar problema](https://github.com/gabrieldemelodegomar-collab/dossie-noir-ptbr/issues/new/choose). |

Para montar um pacote com arquivos locais, veja o [guia técnico](tecnico.md).
