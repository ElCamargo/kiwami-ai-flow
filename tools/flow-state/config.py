#!/usr/bin/env python3
"""Read the configuration that parameterises the flow for one project.

The package knows nothing about any project. Everything project-specific comes
from `<.agents>/config.toml` — see `config.example.toml`. Skills read it through
this module so that a missing key fails in one place, with one message, instead
of each skill inventing its own default.

Since 3.3.0 the project file is the top of a stack of layers, merged key by key
(the later one wins):

    pacote       the `padrao` each caller passes to `obter` — in the code
    organização  `$ELCAMARGO_ORG_CONFIG`, or `<pasta da máquina>/organizacao.toml`
    máquina      `<pasta da máquina>/config.toml`
    projeto      `<.agents>/config.toml` — still the only one that must exist

The machine folder is `$ELCAMARGO_CONFIG_DIR`, or `~/.config/elcamargo-ai-flow`.
A tool's own `ELCAMARGO_*` variable, where it reads one, still beats every file:
that is the window layer. `config.py ver` shows where each value came from.

Stdlib only: `tomllib` ships with Python since 3.11.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

# Importable both as a script and as a module from another directory: a skill
# calling `import config` should not have to know where this file lives.
sys.path.insert(0, str(Path(__file__).parent.resolve()))

from flow_state import FlowStateError, resolve_agents_dir  # noqa: E402

CONFIG_NAME = "config.toml"

# Onde mora a camada da máquina. A variável existe para os testes, que NUNCA
# podem ler o `~/.config` de verdade (ver `test_package.py`), e para quem
# quer a pasta noutro lugar.
PASTA_ENV = "ELCAMARGO_CONFIG_DIR"
# A camada da organização é um arquivo que a empresa distribui e a pessoa não
# edita; a variável aponta para ele onde quer que esteja (pasta de rede, cópia
# sincronizada). Sem ela, vale o `organizacao.toml` da pasta da máquina.
ORG_ENV = "ELCAMARGO_ORG_CONFIG"
ORG_NAME = "organizacao.toml"

# Chaves cujo valor é um caminho de arquivo. Declarado no projeto, o caminho
# vale a partir da raiz do repositório, como sempre valeu. Declarado numa
# camada de fora, vale a partir da pasta DAQUELA camada — senão
# `logo = "marca/logo.png"` no `~/.config` apontaria para dentro de cada
# repositório, onde o arquivo não está.
CHAVES_DE_CAMINHO = ("documento.fornecedor.logo",
                     "documento.fornecedor.capa",
                     "documento.fornecedor.marca_cabecalho")

# One read per file per process. Seven skills each reading several keys would
# otherwise reparse the TOML dozens of times per step, and could see the file
# change halfway through a single step. The key is every layer's mtime, so
# touching any of them invalidates the merge.
_cache: dict[tuple, tuple[dict[str, Any], dict[str, str]]] = {}


def config_path(agents: Path | None = None) -> Path:
    return (agents or resolve_agents_dir()) / CONFIG_NAME


def pasta_da_maquina() -> Path:
    bruto = os.environ.get(PASTA_ENV, "").strip()
    if bruto:
        return Path(bruto).expanduser()
    return Path.home() / ".config" / "elcamargo-ai-flow"


def arquivo_da_organizacao() -> Path:
    bruto = os.environ.get(ORG_ENV, "").strip()
    if bruto:
        return Path(bruto).expanduser()
    return pasta_da_maquina() / ORG_NAME


def arquivo_da_maquina() -> Path:
    return pasta_da_maquina() / CONFIG_NAME


def camadas(projeto: Path | None) -> list[tuple[str, Path]]:
    """As camadas de arquivo, da mais fraca para a mais forte."""
    lista = [("organização", arquivo_da_organizacao()),
             ("máquina", arquivo_da_maquina())]
    return lista + ([("projeto", projeto)] if projeto is not None else [])


def _marca(caminho: Path) -> float | None:
    try:
        return caminho.stat().st_mtime
    except OSError:
        return None


def _ler(caminho: Path) -> dict[str, Any] | None:
    if not caminho.is_file():
        return None
    try:
        return tomllib.loads(caminho.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise FlowStateError(f"{caminho} não é TOML válido: {exc}") from exc


def _vazio(valor: Any) -> bool:
    return valor == "" or valor == []


def _ancorar(dados: dict[str, Any], pasta: Path) -> None:
    """Torna absolutos os caminhos que uma camada de fora declarou."""
    for chave in CHAVES_DE_CAMINHO:
        *pais, folha = chave.split(".")
        atual: Any = dados
        for parte in pais:
            atual = atual.get(parte) if isinstance(atual, dict) else None
        if not isinstance(atual, dict):
            continue
        valor = atual.get(folha)
        if isinstance(valor, str) and valor.strip():
            caminho = Path(valor.strip()).expanduser()
            if not caminho.is_absolute():
                caminho = pasta / caminho
            atual[folha] = str(caminho)


def _fundir(base: dict[str, Any], novo: dict[str, Any], origem: dict[str, str],
            camada: str, prefixo: str = "") -> None:
    """Junta `novo` em `base`, chave por chave, anotando a camada de cada folha.

    Vazio NÃO sobrescreve: `""` e `[]` querem dizer "este nível não declara"
    — é o que `obter` sempre entendeu, e é o que o `config.example.toml`
    deixa em cada projeto (`logo = ""`). Se vazio vencesse, o exemplo copiado
    apagaria a marca que a máquina declarou.
    """
    for chave, valor in novo.items():
        nome = f"{prefixo}{chave}"
        if isinstance(valor, dict):
            if not isinstance(base.get(chave), dict):
                _esquecer(origem, nome)
                base[chave] = {}
            _fundir(base[chave], valor, origem, camada, nome + ".")
            continue
        if _vazio(valor) and chave in base and not _vazio(base[chave]):
            continue
        if isinstance(base.get(chave), dict):
            _esquecer(origem, nome)
        base[chave] = copy.deepcopy(valor)
        origem[nome] = camada


def _esquecer(origem: dict[str, str], nome: str) -> None:
    for k in [k for k in origem if k == nome or k.startswith(nome + ".")]:
        del origem[k]


def carregar_em_camadas(projeto: Path | None) -> tuple[dict[str, Any], dict[str, str]]:
    """O config efetivo de um arquivo de projeto, e a camada de cada chave.

    Não exige que o projeto exista: quem exige é `carregar`, com a mensagem
    que manda rodar `/elcamargo-config`. O doutor chama este direto, com o
    caminho que recebeu em `--config`. `None` lê só organização e máquina.
    """
    lista = camadas(projeto)
    chave = tuple((str(c), _marca(c)) for _, c in lista)
    if chave in _cache:
        return _cache[chave]
    dados: dict[str, Any] = {}
    origem: dict[str, str] = {}
    for nome, caminho in lista:
        lido = _ler(caminho)
        if lido is None:
            continue
        if nome != "projeto":
            _ancorar(lido, caminho.parent)
        _fundir(dados, lido, origem, nome)
    _cache[chave] = (dados, origem)
    return dados, origem


def carregar(agents: Path | None = None) -> dict[str, Any]:
    path = config_path(agents)
    if not path.exists():
        raise FlowStateError(
            f"Não encontrei {path}. Rode `/elcamargo-config`: ele cria o config "
            "a partir do exemplo, com os comentários, e pergunta só o que o "
            "repositório não responde."
        )
    return carregar_em_camadas(path)[0]


def obter(caminho: str, padrao: Any = None, agents: Path | None = None) -> Any:
    """Read one value by dotted path, e.g. `gates.visual`.

    Returns `padrao` when the key is absent or empty. An empty string in the
    config means "this project does not declare it", which is different from a
    missing section and is handled the same way on purpose: the caller decides
    what to do without a declaration.
    """
    return _buscar(carregar(agents), caminho, padrao)


def _buscar(dados: dict[str, Any], caminho: str, padrao: Any) -> Any:
    atual: Any = dados
    for parte in caminho.split("."):
        if not isinstance(atual, dict) or parte not in atual:
            return padrao
        atual = atual[parte]
    if atual == "" or atual == []:
        return padrao
    return atual


def obter_da_maquina(caminho: str, padrao: Any = None) -> Any:
    """`obter` para o que vale para a máquina inteira, como a fila pesada.

    Lê SÓ organização e máquina, nunca o projeto: a fila é uma por máquina, e
    um projeto que declarasse o próprio limite de swap faria duas suítes na
    mesma fila serem julgadas por réguas diferentes. Roda em qualquer pasta,
    inclusive fora de projeto. E NUNCA levanta — a fila que morre por um config
    quebrado deixaria a suíte rodar sem portão nenhum. Config quebrado avisa no
    stderr e vale o padrão.
    """
    try:
        return _buscar(carregar_em_camadas(None)[0], caminho, padrao)
    except FlowStateError as exc:
        print(f"[elcamargo] aviso: {exc} — `{caminho}` fica no padrão ({padrao}).",
              file=sys.stderr)
        return padrao


# Pastas que nenhuma varredura precisa ler. A lista estava HARDCODED em dois
# lugares, com conteúdos diferentes que ninguém tinha decidido: `domain.py`
# excluía `build` e os lockfiles, `already_exists.py` excluía `.next`. Duas listas que
# deveriam ser uma divergiram em silêncio — a mesma família do parser de front
# matter duplicado, que fez o conserto ser aplicado no arquivo errado.
#
# Isto NÃO é segurança: é ruído. Um `git grep` que entra em `node_modules`
# devolve mil arquivos de dependência onde o sinal eram três do projeto. O que o
# agente pode LER se controla noutro lugar — ver `references/leitura.md`.
IGNORAR_PADRAO = ["node_modules", "dist", "build", ".next", "out", "coverage",
                  ".turbo"]


def versao(pacote: Path | None = None) -> str:
    """A versão do pacote, lida do arquivo `VERSION` na raiz dele.

    Num arquivo próprio, e não só no `plugin.json`, porque o pacote existe de
    duas formas: instalado como plugin, e copiado dentro do `.agents` de um
    projeto. A cópia não leva o `.claude-plugin/`, e ficaria sem versão nenhuma
    — que é pior que ter uma velha, porque não dá nem para comparar.
    """
    raiz = pacote or Path(__file__).resolve().parents[2]
    try:
        return (raiz / "VERSION").read_text(encoding="utf-8").strip() or "?"
    except OSError:
        return "?"


def copias_do_pacote(raiz_do_projeto: Path) -> list[tuple[str, Path, str]]:
    """Onde o pacote está, na MESMA ordem em que as skills o procuram.

    Devolve (origem, caminho, versão). A primeira da lista é a que vence — e é
    justamente isso que ninguém enxerga quando há mais de uma: o projeto pode
    ter uma cópia em `.agents` e o plugin instalado, e usar a cópia sem saber.
    """
    achadas: list[tuple[str, Path, str]] = []
    copia = raiz_do_projeto / ".agents" / "elcamargo-ai-flow"
    if copia.is_dir():
        achadas.append(("cópia em .agents", copia, versao(copia)))
    # SÓ a versão mais nova do cache, porque é só ela que as skills usam:
    # elas resolvem com `ls -d .../elcamargo-ai-flow/*/ | sort -V | tail -1`.
    #
    # `claude plugin update` NÃO apaga a versão anterior — o cache guarda
    # 1.0.0, 1.0.1, 1.0.2... lado a lado. Listar todas fazia o doutor gritar
    # `[ALTO] versões DIFERENTES` logo depois de uma atualização bem-sucedida,
    # acusando de divergência o que é só histórico inerte. Medido no minuto
    # seguinte ao push do 1.0.4.
    cache = Path.home() / ".claude" / "plugins" / "cache"
    versoes = sorted(cache.glob("*/elcamargo-ai-flow/*/VERSION"),
                     key=lambda m: _ordem(m.parent.name))
    if versoes:
        alvo = versoes[-1].parent
        achadas.append(("plugin instalado", alvo, versao(alvo)))
    return achadas


def _ordem(nome: str) -> tuple:
    """Ordena `1.0.10` DEPOIS de `1.0.9` — o que a ordem alfabética não faz."""
    return tuple(int(p) if p.isdigit() else -1 for p in nome.split("."))


def pathspec_ignorar(extras: list[str] | None = None,
                     agents: Path | None = None) -> list[str]:
    """Os `:!*pasta*` para passar ao `git grep`/`git ls-files`.

    `extras` é o que a ferramenta exclui por razão PRÓPRIA — `ja_existe` não
    quer documentação porque procura comportamento em código, e isso não é
    ruído para as outras. Achatar as duas coisas numa lista só perderia a
    diferença.
    """
    try:
        pastas = obter("leitura.ignorar", IGNORAR_PADRAO, agents)
    except Exception:  # noqa: BLE001  — sem config, o padrão serve
        pastas = IGNORAR_PADRAO
    return [f":!*{p}*" for p in pastas] + list(extras or [])


def exigir(caminho: str, agents: Path | None = None) -> Any:
    """Read a value the flow cannot proceed without."""
    valor = obter(caminho, None, agents)
    if valor is None:
        raise FlowStateError(
            f"`{caminho}` não está declarado em {config_path(agents)}. "
            "O fluxo não pode seguir adivinhando esse valor."
        )
    return valor


def _folhas(dados: dict[str, Any], prefixo: str = ""):
    for chave, valor in dados.items():
        nome = f"{prefixo}{chave}"
        if isinstance(valor, dict) and valor:
            yield from _folhas(valor, nome + ".")
        else:
            yield nome, valor


def ver(filtro: str | None = None, agents: Path | None = None) -> str:
    """O config efetivo, uma chave por linha, com a camada de onde veio."""
    projeto = config_path(agents)
    carregar(agents)  # o mesmo erro de sempre quando o projeto não tem config
    dados, origem = carregar_em_camadas(projeto)
    linhas = ["camadas (a de baixo vence):"]
    for nome, caminho in camadas(projeto):
        estado = "" if caminho.is_file() else "  (não existe)"
        linhas.append(f"  {nome:<12} {caminho}{estado}")
    linhas.append("")
    folhas = [(k, v) for k, v in _folhas(dados)
              if not filtro or k == filtro or k.startswith(filtro + ".")]
    if not folhas:
        linhas.append(f"nenhuma camada declara `{filtro}`: vale o padrão do "
                      "pacote, que está no código de quem lê a chave.")
        return "\n".join(linhas)
    largura = min(max(len(k) for k, _ in folhas), 48)
    for k, v in folhas:
        texto = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
        if _vazio(v):
            texto = '""' if v == "" else "[]"
            texto += "  (vazio: vale o padrão do pacote)"
        if len(texto) > 90:
            texto = texto[:87] + "..."
        linhas.append(f"  {k:<{largura}}  {origem.get(k, '?'):<12} {texto}")
    linhas += ["",
               "Chave que nenhuma camada declara usa o padrão do pacote. Onde "
               "uma ferramenta lê uma variável ELCAMARGO_*, a variável vence "
               "todas as camadas."]
    return "\n".join(linhas)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["ver"]:
        q = argparse.ArgumentParser(
            prog="config.py ver",
            description="Mostra o config efetivo e a camada de cada chave.")
        q.add_argument("chave", nargs="?",
                       help="só esta chave ou seção, ex: documento.fornecedor")
        a = q.parse_args(argv[1:])
        try:
            print(ver(a.chave))
            return 0
        except FlowStateError as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1

    p = argparse.ArgumentParser(
        prog="config.py",
        description="Lê o config do projeto, já juntado com as camadas da "
                    "organização e da máquina. `config.py ver` mostra a "
                    "origem de cada valor.",
    )
    p.add_argument("caminho", nargs="?",
                   help="chave em notação de ponto, ex: gates.visual. "
                        "Sem isso, imprime o config inteiro em JSON.")
    p.add_argument("--exigir", action="store_true",
                   help="falha se a chave não estiver declarada")
    args = p.parse_args(argv)

    try:
        if not args.caminho:
            print(json.dumps(carregar(), indent=2, ensure_ascii=False))
            return 0
        valor = exigir(args.caminho) if args.exigir else obter(args.caminho)
        if valor is None:
            return 1  # not declared; caller decides, no noise on stdout
        print(valor if isinstance(valor, str) else
              json.dumps(valor, ensure_ascii=False))
        return 0
    except FlowStateError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1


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
