"""Numeros por extenso em PT-BR, so para o texto que vai para a voz (a legenda continua com algarismos).
  falar("14 Adam a caminho, 10:30, 1947") -> "catorze Adam a caminho, dez e trinta, mil novecentos e quarenta e sete"
"""
import re

U = "zero um dois três quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezesseis dezessete dezoito dezenove".split()
D = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
C = "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()

def extenso(n):
    if n < 20: return U[n]
    if n < 100: return D[n // 10] + ("" if n % 10 == 0 else " e " + U[n % 10])
    if n == 100: return "cem"
    if n < 1000: return C[n // 100] + ("" if n % 100 == 0 else " e " + extenso(n % 100))
    if n < 1000000:
        m, r = divmod(n, 1000)
        cab = "mil" if m == 1 else extenso(m) + " mil"
        if r == 0: return cab
        return cab + (" e " if r < 100 or r % 100 == 0 else " ") + extenso(r)
    if n < 1000000000:
        m, r = divmod(n, 1000000)
        cab = "um milhão" if m == 1 else extenso(m) + " milhões"
        return cab if r == 0 else cab + (" e " if r < 100 or r % 100 == 0 else " ") + extenso(r)
    return " ".join(U[int(c)] for c in str(n))

ORD = {1: "primeira", 2: "segunda", 3: "terceira", 4: "quarta", 5: "quinta", 6: "sexta", 7: "sétima", 8: "oitava", 9: "nona", 10: "décima"}

_UN = ["", "primeir", "segund", "terceir", "quart", "quint", "sext", "sétim", "oitav", "non"]
_DZ = {1: "décim", 2: "vigésim", 3: "trigésim", 4: "quadragésim", 5: "quinquagésim", 6: "sexagésim", 7: "septuagésim", 8: "octogésim", 9: "nonagésim"}

def ordinal(n, feminino):
    g = "a" if feminino else "o"
    partes = ([_DZ[n // 10]] if n >= 10 else []) + ([_UN[n % 10]] if n % 10 else [])
    return " ".join(p + g for p in partes)

def falar(t):
    t = re.sub(r"\b([A-Za-z])-?(\d{3,})\b", lambda m: m.group(1) + ", " + ", ".join(U[int(c)] for c in m.group(2)), t)  # S71893
    t = re.sub(r"\b(\d{1,3})(?:st|nd|rd|th)\b", lambda m: ORD.get(int(m.group(1)), extenso(int(m.group(1)))), t)       # 6th
    t = re.sub(r"\b(\d{1,2})([ªº])", lambda m: ordinal(int(m.group(1)), m.group(2) == "ª"), t)   # 2ª Emenda, 77ª Divisão
    fem = lambda n: {1: "uma", 2: "duas"}.get(n, extenso(n))
    t = re.sub(r"\b(\d{1,2})h(\d{2})?\b", lambda m: fem(int(m.group(1))) + (" e " + extenso(int(m.group(2))) if m.group(2) and m.group(2) != "00" else ""), t)  # 1h, 10h30
    t = re.sub(r"\b(\d),(\d{2}) ?m\b", lambda m: extenso(int(m.group(1))) + (" metro" if m.group(1) == "1" else " metros") + " e " + extenso(int(m.group(2))), t)  # 1,60m
    t = re.sub(r"\b(\d+),(\d+)\b", lambda m: extenso(int(m.group(1))) + " vírgula " + extenso(int(m.group(2))), t)
    t = re.sub(r"\bum,(\d{2}) ?m\b", lambda m: "um metro e " + extenso(int(m.group(1))), t)
    t = re.sub(r"\b(\d{1,3})([A-Za-z])\b", lambda m: extenso(int(m.group(1))) + " " + m.group(2).upper(), t)   # 11K
    t = re.sub(r"\b(?=\w*\d)(?=\w*[A-Za-z])\w+\b", lambda m: ", ".join(U[int(c)] if c.isdigit() else c.upper() for c in m.group(0)), t)  # placa 3C8
    t = re.sub(r"(?<!\d)\.(\d{2,3})\b", r"\1", t)   # calibre .38 -> calibre trinta e oito
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: extenso(int(m.group(1))) + ("" if m.group(2) == "00" else " e " + extenso(int(m.group(2)))), t)
    t = re.sub(r"\$\s?(\d+)", lambda m: extenso(int(m.group(1))) + (" dólar" if m.group(1) == "1" else " dólares"), t)
    t = re.sub(r"\b(\d{1,3}(?:\.\d{3})+)\b", lambda m: extenso(int(m.group(1).replace(".", ""))), t)
    t = re.sub(r"\b\d{1,9}\b", lambda m: extenso(int(m.group(0))), t)
    return t

if __name__ == "__main__":
    for s in ["14 Adam a caminho", "às 10:30", "em 1947", "$500", "1.200 pessoas", "21 anos", "101", "calibre .38"]:
        print(s, "->", falar(s))
