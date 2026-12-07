# Guia técnico

## Fluxo do projeto

```mermaid
flowchart LR
  A[Cópia Steam local] --> B[Inventário e extração]
  B --> C[Mapeamento de texto]
  C --> D[Geração de voz]
  D --> E[Crivo e ajuste de ritmo]
  E --> F[Arquivo montado para teste]
  F --> G[Montador de pacote]
  A --> G
  G --> H[Instalador e restauração]
```

| Camada | Onde fica | Para que serve |
| --- | --- | --- |
| Inventário e formatos | [`tools/`](../tools/) | Extração e escrita de pacotes BIG/WAD, diálogos FSB4, texto ATB e texturas DDS. |
| Produção | [`pipeline/`](../pipeline/) | Lotes, fila, métricas de voz e crivo. A máquina de desenvolvimento mantém os arquivos de trabalho e o estado da fila. |
| Montagem | [`instalador/montar_pacote.py`](../instalador/montar_pacote.py) | Compara uma versão modificada com a base original e registra as entradas alteradas e os hashes de destino. |
| Instalação | [`instalador/`](../instalador/) | Valida a base, prepara arquivos temporários, aplica a instalação e restaura os backups. |
| Demonstração | [`campanha/`](../campanha/) | Página e cena original que funcionam separadamente do jogo. |

## Compilar o instalador

No Windows, a partir da raiz do repositório, em PowerShell

```powershell
.\instalador\compilar.ps1
```

O script usa o compilador do .NET Framework 4 e gera `instalador\dist\Instalar.exe`.

## Montar um pacote local

Separe os arquivos originais limpos dos arquivos da instalação modificada. Use `--so` uma vez por arquivo quando quiser restringir o conjunto.

```powershell
python -I instalador\montar_pacote.py `
  --origem-mod "C:\Caminho\InstalacaoModificada\final\pc" `
  --limpos "C:\Caminho\BackupLimpo" `
  --limpos "C:\Caminho\BackupLimpo\limpos" `
  --saida ".\saida\pacote" --versao "0.3" --uso pessoal
```

Copie `Instalar.exe` para `saida\`. Para conferir o pacote, instale em uma cópia isolada, compare os SHA-256 com `novo_sha256` do manifesto e restaure os originais. Mantenha a restauração por perto ao trocar a versão em teste. Os parâmetros e as dependências da esteira de produção estão no [guia de operação](operacao.md).

O crivo mede reconhecimento e critérios técnicos de ritmo e duração. A revisão de atuação, pronúncia e sincronia exige assistir à cena dentro do jogo. A contagem de entradas FSB4 do pacote mede os itens que ele aplica, enquanto a central mede a produção por lote.

Para conferir a integridade de um download do GitHub, compare com o arquivo `SHA256SUMS.txt` da mesma versão.

```powershell
Get-FileHash .\Dossie-Noir-Instalador-Windows.zip -Algorithm SHA256
```
