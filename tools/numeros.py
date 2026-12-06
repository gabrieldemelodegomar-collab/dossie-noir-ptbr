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
    return str(n)

def falar(t):
    t = re.sub(r"(?<!\d)\.(\d{2,3})\b", r"\1", t)   # calibre .38 -> calibre trinta e oito
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: extenso(int(m.group(1))) + ("" if m.group(2) == "00" else " e " + extenso(int(m.group(2)))), t)
    t = re.sub(r"\$\s?(\d+)", lambda m: extenso(int(m.group(1))) + (" dólar" if m.group(1) == "1" else " dólares"), t)
    t = re.sub(r"\b(\d{1,3}(?:\.\d{3})+)\b", lambda m: extenso(int(m.group(1).replace(".", ""))), t)
    t = re.sub(r"\b\d{1,6}\b", lambda m: extenso(int(m.group(0))), t)
    return t

if __name__ == "__main__":
    for s in ["14 Adam a caminho", "às 10:30", "em 1947", "$500", "1.200 pessoas", "21 anos", "101", "calibre .38"]:
        print(s, "->", falar(s))
