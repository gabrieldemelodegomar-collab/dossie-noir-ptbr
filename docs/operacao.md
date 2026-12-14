# Operação

## Dados locais

- `backup/` deve conter cópias limpas do build 2382, incluindo `out.wad.pc`, `cases.big.pc` e `cases_1_1.big.pc`. O subdiretório `backup/limpos/` recebe os DLCs e o pacote de títulos.
- `textos_dublagem.json` é o mapa de chaves para falas em português usado pelo pipeline. `traducao/` guarda os mapas do instalador e de texto próprios, enquanto `fonte/` guarda os textos-fonte auxiliares. Para recriar o mapa dos casos com uma cópia autorizada da tradução anterior, `tools/extrair_tribo.py` recebe a pasta dos itens já extraídos do instalador e a pasta com os DLCs da tradução. O procedimento também depende do texto de interface e da revisão PT-BR.
- `extracted/wad/out/attribute/root.atb.pc` é necessário ao mapeador. Ele pode ser extraído da cópia limpa com `python tools/wad.py extract backup/out.wad.pc extracted/wad`.
- `audio_orig/`, `dub/`, `pipeline/estado.json` e `pipeline/traduzir/` guardam arquivos de trabalho e o progresso. Preserve essas pastas junto ao backup local para retomar de onde parou. Um novo inventário pode ser extraído do jogo se o inventário existente corresponder a outro build.
- Os serviços de reconhecimento e geração usam o Python do VoiceStudio. Aponte `DOSSIE_PARAKEET` para a pasta com `encoder.int8.onnx`, `decoder.int8.onnx`, `joiner.int8.onnx` e `tokens.txt`. O motor usa CUDA e o modelo [OmniVoice](https://github.com/k2-fsa/OmniVoice).

## Montagem e teste

1. Use `python -I tools/build.py` para montar os pacotes de texto em `build/`. Adicione `--install` somente quando quiser alterar os arquivos do jogo.
2. Use `python -I tools/titulos.py --previa` para revisar as cartelas antes de usar o pacote gerado. Nas opções de inicialização da Steam, use `--language french` para exibir também a transcrição das pistas. O texto é aplicado aos slots inglês e francês.
3. Instale o áudio pelo painel, agrupado pelo pacote do jogo. Feche o jogo antes de trocar arquivos. Reexecutar a montagem de texto pode sobrescrever pacotes de DLC que já tinham sido instalados com áudio. Nesse caso, aplique novamente o áudio pelo painel.
4. Repita a mesma cena dentro do jogo para conferir entradas e finais de fala, pausas, omissões, títulos e pistas. As métricas da central medem as etapas técnicas, e a validação em jogo é uma etapa separada.

`restaurar.ps1` restaura os três pacotes principais salvos em `backup/`. Use a verificação de integridade da Steam para restaurar os demais arquivos oficiais modificados. Remova os arquivos soltos adicionados pelo mod segundo o que foi instalado. O GPS tem instalação e remoção próprias em `gps/`.

## Campanha

Abra `campanha/index.html` no navegador. Áudios, capa e teaser são independentes do jogo. Os três endereços em `campanha/campanha.js` ativam os botões de apoio, conversa e compartilhamento. Os textos e o plano de lançamento ficam na mesma pasta.

Com os dados locais importados, rode `python tools/previa_privada.py` para reconstruir a comparação PT-BR/inglês de Reflexo e Sem Garantia e o vídeo vertical da avaliação. O comando lê os oito trechos existentes e grava a saída em `preview/`, que fica fora do Git. Para ler diretamente de outra cópia local, defina `DOSSIE_DADOS` com o caminho dessa cópia.

## Publicar uma atualização automática

1. Escolha uma versão nova no formato `X.Y.Z`. Gere o pacote com `instalador/montar_pacote.py --uso publico --versao X.Y.Z`. Inclua todos os arquivos do piloto que fazem parte do mod. Como o pacote é cumulativo, quem joga pode pular versões.
2. Rode `python instalador/montar_atualizacao.py CAMINHO_DO_PACOTE PASTA_DA_RELEASE`. O ZIP criado é `Dossie-Noir-Patch-v1.zip`.
3. Anexe esse ZIP e o instalador completo à release `vX.Y.Z`. Publique como a versão mais recente depois dos testes. O atalho usa a versão, o tamanho e o SHA-256 registrados pelo GitHub para conferir o patch.

As texturas e vozes entram pelo mesmo empacotamento de arquivos `.pc` do piloto. Para distribuir uma versão nova do próprio inicializador, use o instalador completo.
