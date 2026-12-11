#!/usr/bin/env python3
"""Fumaça do auditor de pacote — o que ele DEVE pegar e o que NÃO pode.

Auditor que acusa demais é removido, e auditor que não acusa nada é decoração.
Cada verificação tem um caso plantado e um caso legítimo que se parece com ele.
"""
from __future__ import annotations

# Nenhum teste lê a camada da máquina de verdade: a pasta vem desta variável,
# e os subprocessos a herdam (ver `tools/flow-state/config.py`).
import os as _os, tempfile as _tempfile  # noqa: E401,E402
_os.environ["ELCAMARGO_CONFIG_DIR"] = _tempfile.mkdtemp(prefix="elcamargo-maquina-")
_os.environ.pop("ELCAMARGO_ORG_CONFIG", None)

import contextlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_package as A  # noqa: E402

falhas: list[str] = []


def ok(cond: bool, rotulo: str, detalhe: str = "") -> None:
    print(f"  [{'ok' if cond else 'FALHA'}] {rotulo}")
    if not cond:
        falhas.append(rotulo)
        if detalhe:
            print(f"        {detalhe}")


DESCRICAO = ("Descricao suficientemente longa para nao cair no aviso de "
             "descricao curta, porque e ela que decide se a skill dispara.")


def montar(raiz: Path, skills: dict, agentes: dict) -> None:
    shutil.rmtree(raiz, ignore_errors=True)
    for nome, corpo in skills.items():
        d = raiz / "skills" / nome
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(corpo, encoding="utf-8")
    (raiz / "agents").mkdir(parents=True, exist_ok=True)
    for nome, corpo in agentes.items():
        (raiz / "agents" / f"{nome}.md").write_text(corpo, encoding="utf-8")


def skill(nome: str, descricao: str = DESCRICAO, corpo: str = "# Procedimento\n") -> str:
    return f"---\nname: {nome}\ndescription: \"{descricao}\"\n---\n\n{corpo}"


def agente(nome: str, tools: str | None = "Read, Grep") -> str:
    linha = f"tools: {tools}\n" if tools is not None else ""
    return f"---\nname: {nome}\ndescription: {DESCRICAO}\n{linha}---\n\ncorpo\n"


def rodar(raiz: Path, *extra: str, teto: Path | None = None) -> tuple[int, str]:
    # O teto de verdade é o do pacote; o teste nunca o lê nem o escreve.
    if teto is None:
        teto = raiz / "teto-folgado.json"
        teto.write_text('{"total": 10000000, "motivo": "teste"}', encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        codigo = A.main(["--raiz", str(raiz), "--teto", str(teto), *extra])
    return codigo, buf.getvalue()


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="auditar-"))

    print("O conjunto correto passa")
    montar(tmp, {"boa-skill": skill("boa-skill")}, {"bom-agente": agente("bom-agente")})
    codigo, saida = rodar(tmp)
    ok(codigo == 0 and "Nenhuma violação" in saida, "pacote limpo sai 0", saida)

    print("\nO que ela DEVE pegar")
    montar(tmp, {"nome-do-diretorio": skill("outro-nome")}, {})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "deriva de nome" in saida,
       "nome do frontmatter diferente do diretório", saida)

    montar(tmp, {"sem-desc": skill("sem-desc", descricao="")}, {})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "nunca dispara" in saida,
       "descrição vazia, com o motivo de importar", saida)

    montar(tmp, {"sem-fm": "# Sem frontmatter nenhum\n"}, {})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "sem frontmatter" in saida, "arquivo sem frontmatter", saida)

    montar(tmp, {}, {"solto": agente("solto", tools=None)})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "herda TODAS as ferramentas" in saida,
       "agente sem `tools` é acusado, e o motivo é a permissão implícita", saida)

    montar(tmp, {}, {"curinga": agente("curinga", tools="*")})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "curinga" in saida, "`tools: *` é o mesmo que não declarar", saida)

    montar(tmp,
           {"orquestra": skill("orquestra",
                               corpo="Dispare o subagente `revisor-de-codigo` e espere.\n")},
           {"revisor-de-codigo": agente("revisor-de-codigo")})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "sem o guarda de identidade" in saida,
       "skill que dispara subagente sem o guarda é acusada, e é GRAVE", saida)
    ok("revisor-de-codigo" in saida,
       "e a acusação nomeia o subagente disparado, para o conserto ser óbvio", saida)

    montar(tmp, {"gorda": skill("gorda", corpo="x" * 20000)}, {})
    codigo, saida = rodar(tmp)
    ok("acima de 12 KB" in saida, "skill acima do teto é apontada", saida)
    ok(codigo == 0, "mas tamanho não reprova — é medio, não alto", saida)

    print("\nO que ela NÃO PODE pegar")
    # O sósia: a skill cita o agente E carrega o guarda. Sem este caso o teste
    # aceitaria um auditor que acusa toda skill que nomeia um subagente.
    montar(tmp,
           {"orquestra": skill("orquestra",
                               corpo="Dispare `revisor-de-codigo`.\n"
                                     "Se você é subagente, PARE — "
                                     "`$PACOTE/references/orchestration.md`.\n")},
           {"revisor-de-codigo": agente("revisor-de-codigo")})
    codigo, saida = rodar(tmp)
    ok(codigo == 0, "skill que dispara subagente COM o guarda passa", saida)

    # Uma emenda pôs uma seção inteira dentro do modelo de fecho: o título
    # ficou entre as cercas do bloco e a regra virou texto a imprimir.
    montar(tmp, {"fecho": skill("fecho", corpo=(
        "# Procedimento\n\n```\nStep 9 concluído.\n\n### Entregue o portão\n\n"
        "Não peça leitura.\n```\n"))}, {})
    codigo, saida = rodar(tmp)
    ok(codigo == 1 and "título dentro de bloco de código" in saida,
       "título de seção dentro de bloco de código reprova", saida)
    montar(tmp, {"fecho": skill("fecho", corpo=(
        "# Procedimento\n\n### Entregue o portão\n\n```\nStep 9 concluído.\n```\n"))}, {})
    codigo, saida = rodar(tmp)
    ok(codigo == 0, "o mesmo título fora do bloco passa", saida)

    # E a que não dispara nada não precisa do guarda — senão o auditor obriga
    # todo o pacote a carregar um aviso que só quatro steps precisam.
    montar(tmp, {"nao-dispara": skill("nao-dispara")},
           {"revisor-de-codigo": agente("revisor-de-codigo")})
    codigo, saida = rodar(tmp)
    ok(codigo == 0 and "guarda de identidade" not in saida,
       "skill que não cita subagente nenhum não é cobrada do guarda", saida)

    montar(tmp, {"no-limite": skill("no-limite", corpo="x" * 11000)}, {})
    codigo, saida = rodar(tmp)
    ok("acima de" not in saida, "skill logo abaixo do teto não é apontada", saida)

    montar(tmp, {}, {"lista-longa": agente("lista-longa", tools="Read, Grep, Glob, Bash")})
    codigo, saida = rodar(tmp)
    ok(codigo == 0, "lista de ferramentas explícita e longa não é curinga", saida)

    print("\nO total é uma catraca")
    teto = Path(tempfile.mkdtemp(prefix="teto-")) / "teto.json"
    teto.unlink(missing_ok=True)
    montar(tmp, {"boa-skill": skill("boa-skill")}, {})
    codigo, saida = rodar(tmp, teto=teto)
    ok(codigo == 1 and "sem teto gravado" in saida, "sem teto gravado reprova e diz como gravar", saida)
    codigo, saida = rodar(tmp, "--registrar", teto=teto)
    ok(codigo == 0 and teto.is_file(), "--registrar grava o tamanho de hoje", saida)
    codigo, saida = rodar(tmp, teto=teto)
    ok(codigo == 0, "no tamanho gravado, passa", saida)

    montar(tmp, {"boa-skill": skill("boa-skill", corpo="# Procedimento\nmais uma regra\n")}, {})
    codigo, saida = rodar(tmp, teto=teto)
    ok(codigo == 1 and "tire algo" in saida, "um byte a mais reprova, e diz o que fazer", saida)
    codigo, saida = rodar(tmp, "--registrar", teto=teto)
    ok(codigo == 1 and "recusado" in saida, "--registrar não sobe o teto às escondidas", saida)
    codigo, saida = rodar(tmp, "--subir", "regra nova pedida", teto=teto)
    ok(codigo == 0 and "regra nova pedida" in teto.read_text(encoding="utf-8"),
       "--subir sobe, e o motivo fica gravado", saida)

    montar(tmp, {"boa-skill": skill("boa-skill")}, {})
    rodar(tmp, "--registrar", teto=teto)
    montar(tmp, {"boa-skill": skill("boa-skill", corpo="# Procedimento\nde volta\n")}, {})
    codigo, saida = rodar(tmp, teto=teto)
    ok(codigo == 1, "encolher baixa o teto, e ele não volta a subir sozinho", saida)

    print("\nA saída declara o próprio limite")
    montar(tmp, {"boa-skill": skill("boa-skill")}, {})
    _, saida = rodar(tmp)
    ok("NÃO verifica" in saida and "descrição promete" in saida,
       "diz que não verifica se a skill faz o que promete", saida)

    shutil.rmtree(tmp, ignore_errors=True)
    print()
    if falhas:
        print(f"{len(falhas)} FALHA(S)")
        for f in falhas:
            print(f"  - {f}")
        return 1
    print("tudo passou")
    return 0


if __name__ == "__main__":
    # Windows: com a saída em pipe, `print` usa a codificação da região
    # (cp1252) e ESTOURA em `→`, que este pacote usa às pencas. Ver
    # `references/windows.md`.
    for _fluxo in (sys.stdout, sys.stderr):
        if hasattr(_fluxo, "reconfigure"):
            try:
                _fluxo.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    sys.exit(main())
