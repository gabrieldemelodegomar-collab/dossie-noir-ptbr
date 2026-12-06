<img src="docs/imagens/logo-dossie-noir-ptbr.png" alt="Logo do Dossiê Noir PT-BR em vermelho e dourado" width="160">

# Dossiê Noir PT-BR

Projeto de fãs de L.A. Noire para PC (Steam, build 2382). A central separa extração, mapeamento, tradução, geração de voz, conferência e instalação. O piloto está em revisão no jogo. A [campanha](campanha/index.html) tem uma demonstração original, um teaser e os materiais de divulgação.

| Pasta | Conteúdo |
| --- | --- |
| `pipeline/` | Orquestrador local, painel, inventário do build e atalho do Windows |
| `tools/` | Extração, adaptação de texto, geração, sincronização, fontes e reempacotamento |
| `gps/` | Experimento de GPS para o minimapa, independente da dublagem |
| `campanha/` | Página estática, áudios originais de demonstração, teaser, capa e textos |
| `docs/` | Estado do trabalho e instruções de operação |

## Apoie o Dossiê Noir

O plano de apoio é financiar a manutenção das ferramentas de sincronização e revisão de áudio, além de demonstrações originais com vozes autorizadas. A arrecadação pelo GitHub Sponsors depende da ativação do perfil. Veja a [proposta de patrocínio](docs/patrocinio.md).

## Retomar o projeto no Windows

1. Instale Python 3.11 ou 3.12, FFmpeg com `libmp3lame` e a versão Steam do jogo. Para gerar e conferir novas falas, prepare o [VoiceStudio](https://github.com/debpalash/VoiceStudio) com uma GPU CUDA e o [modelo Parakeet usado pelo reconhecimento local](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8).
2. Na raiz do clone, execute os comandos abaixo no PowerShell 7. Ajuste os caminhos em `config.local.ps1` antes de carregá-lo.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item config.exemplo.ps1 config.local.ps1
   . .\config.local.ps1
   $env:DOSSIE_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
   ```

3. Com a esteira de origem pausada e o jogo fechado, importe os dados de sua cópia local. O primeiro comando mostra o que será copiado.

   ```powershell
   .\importar-dados-locais.ps1 -Origem 'D:\Mods\LANoire-PTBR' -WhatIf
   .\importar-dados-locais.ps1 -Origem 'D:\Mods\LANoire-PTBR'
   .\pipeline\abrir_painel.ps1
   ```

   Para abrir a central em primeiro plano, use `& $env:DOSSIE_PYTHON .\pipeline\orquestrador.py` e acesse `http://127.0.0.1:8765`. Use só uma central por vez. Confira se o painel mostra os lotes esperados antes de retomar o processamento.

Os arquivos do jogo, os dados da tradução-base da Tribo Gamer/GGames, os modelos e as vozes do protótipo ficam na sua cópia local. O importador reaproveita as falas e o progresso já existentes. Um clone sem essa cópia abre a página da campanha, mas precisa dos insumos descritos no [guia de operação](docs/operacao.md) para reconstruir o mod.

## Validação

No build de teste, os dois primeiros casos foram abertos para avaliar a dublagem. A revisão encontrou problemas de sincronização, falas ausentes e títulos em inglês. O estado local e o trecho de campanha devem ser usados como materiais de trabalho antes de uma distribuição.
