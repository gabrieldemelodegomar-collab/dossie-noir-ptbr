"""Empacota dados cumulativos do mod para o atualizador do atalho."""

import argparse
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


def montar(pacote, saida):
    manifesto_path = pacote / "manifesto.json"
    manifesto = json.loads(manifesto_path.read_text(encoding="utf-8-sig"))
    if (
        manifesto.get("uso") != "publico"
        or manifesto.get("steam_appid") != 110800
        or manifesto.get("idioma_launcher") != "french"
        or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", manifesto.get("versao", ""))
    ):
        raise ValueError("Use um manifesto público, com a mesma versão X.Y.Z da release.")

    arquivos = set()
    for alvo in manifesto["arquivos"]:
        nome = alvo["alvo"].removeprefix("final/pc/")
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.]*\.pc", nome):
            raise ValueError(f"Alvo inválido: {nome}")
        for entrada in alvo["entradas"]:
            dados = entrada["dados"]
            if not re.fullmatch(re.escape(nome) + r"/[0-9a-f_]+\.bin", dados) or dados.casefold() in arquivos:
                raise ValueError(f"Caminho inválido ou repetido: {dados}")
            arquivos.add(dados.casefold())
    if not arquivos:
        raise ValueError("O manifesto está vazio.")

    saida.mkdir(parents=True, exist_ok=True)
    destino = saida / "Dossie-Noir-Patch-v1.zip"
    with NamedTemporaryFile(dir=saida, delete=False) as temp:
        temporario = Path(temp.name)
    try:
        with ZipFile(temporario, "w", ZIP_DEFLATED, compresslevel=2) as zip:
            zip.write(manifesto_path, "manifesto.json")
            for alvo in manifesto["arquivos"]:
                for entrada in alvo["entradas"]:
                    dados = entrada["dados"]
                    zip.write(pacote / dados, dados)
        if temporario.stat().st_size >= 2 * 1024**3:
            raise ValueError("O patch excede o limite de tamanho do atualizador v1.")
        with ZipFile(temporario) as zip:
            if zip.testzip():
                raise ValueError("Falha na conferência do ZIP.")
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)
    return destino


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pacote", type=Path, help="Pasta pacote com manifesto.json e dados.")
    cli.add_argument("saida", type=Path, help="Pasta para gravar o ZIP da release.")
    args = cli.parse_args()
    print(montar(args.pacote, args.saida))
