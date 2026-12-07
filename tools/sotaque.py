"""Reescreve o texto SO para a voz com a pronuncia brasileira marcada (a legenda nao muda).

O OmniVoice tem um unico "portugues"; com a referencia de um ator americano, muitas falas saem com vogais
engolidas e cara de Portugal. Escrever como se fala no Brasil empurra o modelo para o sotaque brasileiro:
  noite -> noitchi, verdade -> verdadji, tipo -> tchipo, dia -> djia, carro -> carru, nome -> nomi
Uso: abrasileirar(texto)
"""
import re

ACENTO = re.compile(r"[áéíóúâêôãõà]")
NAO_MEXE = {"de": "di", "te": "ti", "que": "qui", "se": "si", "me": "mi", "lhe": "lhi", "o": "o", "os": "os",
            "do": "du", "dos": "dus", "no": "nu", "nos": "nus", "pro": "pru", "como": "comu"}


def _palavra(w, forte=False):
    low = w.lower()
    if low in NAO_MEXE:
        n = NAO_MEXE[low]
    elif not low.isalpha() or len(low) < 3 or not low.isascii() and not ACENTO.search(low):
        return w
    else:
        n = low
        tonica_final = bool(ACENTO.search(n[-2:])) or n.endswith(("r", "z", "l", "i", "u", "im", "um"))
        if not tonica_final:
            n = re.sub(r"e$", "i", n); n = re.sub(r"es$", "is", n)
            n = re.sub(r"(?<=[^aeiouáéíóúâêô])o$", "u", n); n = re.sub(r"(?<=[^aeiouáéíóúâêô])os$", "us", n)
        if forte:
            n = re.sub(r"t(?=[ií])", "tch", n)      # tipo, noite(i)
            n = re.sub(r"d(?=[ií])", "dj", n)       # dia, verdade(i)
    if w.isupper(): return n.upper()
    if w[:1].isupper(): return n[:1].upper() + n[1:]
    return n


def abrasileirar(t, forte=False, proteger=""):
    """forte=False (escolhido pelo Gabriel, versao B): so os finais abertos (donu, sempri), sem tchi/dji."""
    return _abrasileirar(t, {w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+", proteger) if w[:1].isupper()}, forte)


def _abrasileirar(t, nomes=frozenset(), forte=False):
    def troca(m):
        w = m.group(0); antes = t[:m.start()].rstrip()
        inicio = not antes or antes[-1] in ".!?…:\"“"
        if w.lower() in nomes and w.lower() not in NAO_MEXE: return w   # nome que aparece no original em ingles
        if w[:1].isupper() and not inicio and w.lower() not in NAO_MEXE: return w   # nome proprio: Cole, Wilshire
        return _palavra(w, forte)
    return re.sub(r"[A-Za-zÀ-ÿ]+", troca, t)


if __name__ == "__main__":
    for s in ["Dá uma boa olhada por aí. Pode estar em qualquer lugar.", "A gente precisa do número do apartamento do Schroeder.",
              "Vou te contar, eu sou pé-frio. Sempre sobra essa porcaria pra mim.", "Tem certeza disso? Não é bem o nosso serviço.",
              "Hoje à noite, de verdade, tipo assim."]:
        print(s, "\n  ->", abrasileirar(s))
