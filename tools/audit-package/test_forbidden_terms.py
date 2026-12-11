#!/usr/bin/env python3
"""Fumaça de forbidden_terms.py, com uma lista e uma árvore inventadas."""
from __future__ import annotations

# Nenhum teste lê a camada da máquina de verdade: a pasta vem desta variável,
# e os subprocessos a herdam (ver `tools/flow-state/config.py`).
import os as _os, tempfile as _tempfile  # noqa: E401,E402
_os.environ["ELCAMARGO_CONFIG_DIR"] = _tempfile.mkdtemp(prefix="elcamargo-maquina-")
_os.environ.pop("ELCAMARGO_ORG_CONFIG", None)

import contextlib
import io
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import forbidden_terms as F  # noqa: E402

falhas = []


def ok(cond: bool, nome: str, extra: str = "") -> None:
    print(f"  [{'ok' if cond else 'FALHA'}] {nome}")
    if not cond:
        falhas.append(nome)
        if extra:
            print("        " + extra.replace("\n", "\n        "))


def rodar(*args: str) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c = F.main(list(args))
    return c, buf.getvalue()


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    arvore = d / "pacote"
    (arvore / "tools").mkdir(parents=True)
    (arvore / "tools" / "limpo.py").write_text("print('nada aqui')\n")
    lista = d / "termos.txt"
    lista.write_text("# comentário\nZebracorp\n\n", encoding="utf-8")

    print("\nÁrvore limpa")
    c, o = rodar("--termos", str(lista), "--raiz", str(arvore))
    ok(c == 0 and "limpo" in o, "passa e diz quantos termos conferiu", o)

    print("\nTermo no conteúdo, em outra caixa")
    (arvore / "tools" / "sujo.md").write_text("linha 1\nfeito para a ZEBRACORP\n")
    c, o = rodar("--termos", str(lista), "--raiz", str(arvore))
    ok(c == 1 and "tools/sujo.md:2" in o, "reprova e aponta arquivo e linha", o)
    ok("zebracorp" not in o.lower(), "sem imprimir o termo por extenso", o)

    print("\nTermo no nome do arquivo")
    (arvore / "tools" / "sujo.md").unlink()
    (arvore / "tools" / "zebracorp-logo.png").write_bytes(b"\x89PNG\x00\xff")
    c, o = rodar("--termos", str(lista), "--raiz", str(arvore))
    ok(c == 1 and "(no nome)" in o, "o nome também é conferido, mesmo em binário", o)

    print("\nSem lista")
    c, o = rodar("--termos", str(d / "nao-existe.txt"), "--raiz", str(arvore))
    ok(c == 0 and "NÃO CONFERIDO" in o, "não reprova, mas diz que não conferiu", o)
    ok(not o.startswith("limpo"), "e não se passa por limpo", o)

print()
if falhas:
    print(f"{len(falhas)} FALHA(S): " + "; ".join(falhas))
    sys.exit(1)
print("tudo passou")
