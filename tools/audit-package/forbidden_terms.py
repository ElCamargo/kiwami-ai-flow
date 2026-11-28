#!/usr/bin/env python3
"""Confere que nenhum termo proibido viaja no pacote.

O pacote é distribuído para fora de quem o escreve. Nome de cliente, de
pessoa, de empresa ou de repositório interno que escapar num comentário, num
teste ou num exemplo vai junto no zip — e quem recebe não tem como saber que
não devia ter lido.

**A lista não mora aqui, e esse é o ponto.** Uma lista de termos proibidos é,
por construção, a lista dos nomes que não podem sair; versioná-la no pacote
seria distribuir exatamente o que ela protege. Ela fica na máquina de quem
empacota:

    $ELCAMARGO_TERMOS_PROIBIDOS                    se definida
    ~/.config/elcamargo-ai-flow/termos-proibidos.txt   senão

Um termo por linha, sem distinção de caixa; `#` começa comentário.

    forbidden_terms.py                  confere o pacote, sai 1 se achar
    forbidden_terms.py --termos ARQ     usa outra lista
    forbidden_terms.py --raiz DIR       confere outra árvore (o zip aberto)

**Sem lista, não reprova — e diz que não conferiu.** Sair 0 em silêncio leria
como "limpo", e não é: é "ninguém olhou". A saída nomeia a diferença.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PACOTE = Path(__file__).resolve().parents[2]
LISTA_PADRAO = Path.home() / ".config" / "elcamargo-ai-flow" / "termos-proibidos.txt"
IGNORAR = {".git", "__pycache__", "graphify-out", "node_modules"}


def caminho_da_lista(explicito: str | None) -> Path:
    if explicito:
        return Path(explicito).expanduser()
    env = os.environ.get("ELCAMARGO_TERMOS_PROIBIDOS", "").strip()
    return Path(env).expanduser() if env else LISTA_PADRAO


def ler_termos(lista: Path) -> list[str]:
    termos = []
    for linha in lista.read_text(encoding="utf-8").splitlines():
        termo = linha.split("#", 1)[0].strip().lower()
        if termo:
            termos.append(termo)
    return termos


def arquivos(raiz: Path):
    for p in sorted(raiz.rglob("*")):
        if any(parte in IGNORAR for parte in p.relative_to(raiz).parts):
            continue
        yield p


def conferir(raiz: Path, termos: list[str]) -> list[tuple[str, int, str]]:
    """(caminho relativo, linha, termo). Linha 0 = o termo está no NOME."""
    achados = []
    for p in arquivos(raiz):
        rel = str(p.relative_to(raiz))
        for termo in termos:
            if termo in rel.lower():
                achados.append((rel, 0, termo))
        if not p.is_file():
            continue
        try:
            texto = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            # Binário: imagem, PDF. O nome já foi conferido; o conteúdo de um
            # binário não se lê por substring, e fingir que leu seria pior.
            continue
        for n, linha in enumerate(texto.lower().splitlines(), 1):
            for termo in termos:
                if termo in linha:
                    achados.append((rel, n, termo))
    return achados


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--termos", help="arquivo com a lista (um termo por linha)")
    ap.add_argument("--raiz", default=str(PACOTE), help="árvore a conferir")
    args = ap.parse_args(argv)

    lista = caminho_da_lista(args.termos)
    if not lista.exists():
        print(f"NÃO CONFERIDO: sem lista de termos em {lista}.\n"
              "Isto não diz que o pacote está limpo; diz que ninguém olhou.")
        return 0
    termos = ler_termos(lista)
    if not termos:
        print(f"NÃO CONFERIDO: a lista {lista} está vazia.")
        return 0

    achados = conferir(Path(args.raiz), termos)
    if not achados:
        print(f"limpo: {len(termos)} termo(s) conferido(s) em {args.raiz}")
        return 0
    # O termo achado NÃO é impresso por extenso no resumo: a saída deste
    # comando pode ir parar num log que circula. O índice na lista basta para
    # quem tem a lista.
    indice = {t: i for i, t in enumerate(termos, 1)}
    for rel, n, termo in achados:
        onde = f"{rel}:{n}" if n else f"{rel} (no nome)"
        print(f"  {onde}  termo #{indice[termo]}")
    print(f"{len(achados)} ocorrência(s) de termo proibido.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
