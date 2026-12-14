# Instalação no Windows

## Qual arquivo baixar?

| Quero | Onde encontro |
| --- | --- |
| Ouvir como a dublagem ficou | [Fita de Reflexo e Sem Garantia no site](https://gabriel.tail39b60b.ts.net:8443/#fita) |
| Abrir uma demonstração sem o jogo | ZIP **Demonstracao-Dossie-Noir.zip** na [página de downloads](https://github.com/gabrieldemelodegomar-collab/dossie-noir-ptbr/releases/latest). Inclui uma cena original com vozes sintéticas. |
| Instalar o piloto | [ZIP completo de 875 MB](https://github.com/gabrieldemelodegomar-collab/dossie-noir-ptbr/releases/download/v0.4.1/Dossie-Noir-PTBR-Piloto-0.4.zip). Inclui Instalar.exe e a pasta pacote com os arquivos do mod. |

O ZIP completo fica hospedado no GitHub. Extraia tudo e mantenha o aplicativo ao lado da pasta de arquivos do mod. A dublagem está em revisão.

## Se você já tem o pacote do piloto

![Janela do instalador do Dossiê Noir com escolha da pasta, instalação e restauração](imagens/instalador-windows.png)

1. Feche o jogo. Use a edição Steam para Windows, build 2382, e tenha cerca de **10 GB livres** no disco do jogo.
2. Extraia o ZIP inteiro. Deixe `Instalar.exe` e a pasta `pacote` no mesmo local.
3. Abra `Instalar.exe` e confirme a instalação encontrada. Se precisar indicar a pasta manualmente, escolha a que contém `LANoire.exe`.
4. Clique em **Instalar o mod**. Aguarde a mensagem de conclusão. O instalador prepara e confere os arquivos por SHA-256 e guarda os originais.
5. Na versão com atualizador, abra pelo atalho **L.A. Noire PT-BR**. Ele consulta o GitHub, baixa e aplica patches antes de abrir o jogo pela Steam. Em pastas protegidas, o Windows pode pedir autorização ao aplicar um patch. Sem internet, o atalho abre a versão instalada.
6. Se preferir abrir pela biblioteca da Steam, coloque `--language french` nas opções de inicialização para exibir as transcrições das pistas. A consulta de patches acontece pelo atalho do mod.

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
