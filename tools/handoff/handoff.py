"""O formato de passagem: o que um step entrega ao seguinte, para modelo ler.

Até 3.7.0 a SDD de sistema era prosa. Prosa serve a quem LÊ por inteiro; o
step 8 e as seis frentes do step 9 leem por FATIA — o dev quer as mudanças e os
casos, a segurança quer o que toca superfície de risco — e prosa não tem
fatia: cada leitor paga o documento todo. Na atividade medida, a SDD sozinha
tinha ~140 KB, lida de novo por cada frente.

O formato estruturado é TOML (o `tomllib` da biblioteca padrão lê; o config do
fluxo já é TOML) com esquema fechado:

    [[requisito]]  o que tem de ser verdade quando acabar
    [[decisao]]    como, com o `porque` OBRIGATÓRIO
    [[mudanca]]    onde no código, ligada aos requisitos
    [[caso]]       a prova de cada requisito — vira o contrato de casos
    [[pergunta]]   o que ainda não se sabe; a bloqueante segura o portão
    [[invariante]] regra estrutural que se confere sem modelo — vira o gate
                   `invariantes` do step 8

Cinco regras, e cada subcomando existe para uma delas:

1. contrato de leitura por papel  → `ler --para <papel>`
2. referência, nunca cópia        → `lint` recusa bloco de código e texto longo
3. versão em delta                → `juntar base delta`
4. esquema fechado                → `lint`
5. legível para gente             → `render` (pt-BR, determinístico)

E `invariantes`: a regra que a especificação afirma sobre a forma do código
("só o cliente do socket monta POST /containers", "o domínio não importa a
camada web") e que, até a 3.10.0, só a leitura do step 9 conferia. Uma
expressão regular por linha, num conjunto de arquivos, sem modelo no meio.

E `cruzar`: no modo `estruturado` a prosa continua sendo o documento do portão
humano, e a passagem é o que o 8 e o 9 leem. Os casos das duas têm de bater.

`medir` compara com a prosa. Mede em BYTES e diz isso: token depende do
tokenizador do modelo, e um número inventado com cara de token é pior que um
número honesto de byte.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "flow-state"))

FORMATO = "kiwami-handoff/1"
TIPOS = ("sdd-negocio", "sdd-sistema")

SECOES = ("requisito", "decisao", "mudanca", "caso", "pergunta", "invariante")
PREFIXO = {"requisito": "R", "decisao": "D", "mudanca": "M", "caso": "CT",
           "pergunta": "P", "invariante": "INV"}
OBRIGATORIOS = {
    "requisito": ("id", "texto"),
    "decisao": ("id", "escolha", "porque"),
    "mudanca": ("id", "arquivo", "acao", "requisitos"),
    "caso": ("id", "requisito", "dado", "quando", "entao"),
    "pergunta": ("id", "texto"),
    "invariante": ("id", "texto", "regra", "padrao", "onde"),
}
CONHECIDOS = {
    "requisito": {"id", "texto", "origem", "risco", "status"},
    "decisao": {"id", "escolha", "porque", "alternativas", "adr", "requisitos",
                "status"},
    "mudanca": {"id", "arquivo", "acao", "requisitos", "descricao", "status"},
    "caso": {"id", "requisito", "dado", "quando", "entao", "tipo", "status"},
    "pergunta": {"id", "texto", "bloqueia", "status"},
    "invariante": {"id", "texto", "regra", "padrao", "onde", "exceto",
                   "requisitos", "status"},
}
FECHADOS = {
    ("mudanca", "acao"): ("criar", "alterar", "remover"),
    ("caso", "tipo"): ("unit", "integracao", "e2e"),
    # `proibido`: nenhuma linha dos arquivos casa o padrão. `exigido`: ao menos
    # uma casa. "A não importa B" é `proibido` com o import como padrão.
    ("invariante", "regra"): ("proibido", "exigido"),
}
# Num delta, o item diz o que aconteceu com ele. Fora de delta, só existe o
# que vale: `removido` num documento cheio é lixo e o lint recusa.
STATUS = ("novo", "alterado", "removido")

# Regra 2: referência, nunca cópia. O limite não é de estilo: texto longo num
# campo é quase sempre trecho de código ou de documento colado, e é cópia que
# cada leitor paga.
LIMITE = {"texto": 400, "escolha": 300, "porque": 300, "descricao": 400,
          "dado": 300, "quando": 300, "entao": 300, "origem": 200,
          "padrao": 300}
RE_CODIGO = re.compile(r"```|^\s{4,}\S", re.M)

# Regra 1: o que cada leitor recebe. Seção → campos; `None` = a seção inteira.
# Quem não está aqui lê o documento todo, que é o comportamento de antes.
PAPEIS: dict[str, dict[str, tuple[str, ...] | None]] = {
    "dev": {"requisito": ("id", "texto", "risco"),
            "decisao": ("id", "escolha", "porque", "requisitos"),
            "mudanca": None, "caso": None,
            "pergunta": None, "invariante": None},
    "codigo": {"decisao": ("id", "escolha", "porque", "adr"),
               "mudanca": None, "invariante": ("id", "texto")},
    "sdd": {"requisito": ("id", "texto"), "decisao": ("id", "escolha"),
            "mudanca": None, "caso": ("id", "requisito"),
            "invariante": ("id", "texto", "requisitos")},
    "negocio": {"requisito": ("id", "texto", "origem"),
                "caso": ("id", "requisito", "dado", "quando", "entao")},
    "qualidade": {"requisito": ("id",), "caso": None, "invariante": None},
    "seguranca": {"requisito": ("id", "texto", "risco"),
                  "decisao": ("id", "escolha", "porque", "requisitos"),
                  "mudanca": None, "invariante": None},
    "runtime": {"requisito": ("id", "texto"), "caso": None},
}
# A segurança e o runtime não querem TODOS os itens das seções, só os que
# importam a eles. O filtro roda depois da escolha de campos.
FILTRO_DO_PAPEL = {
    "seguranca": "risco",
    "runtime": "tela",
}


class HandoffError(Exception):
    pass


# --------------------------------------------------------------------------
# Ler
# --------------------------------------------------------------------------
def eh_handoff(caminho: Path) -> bool:
    """Um `.toml` com `formato = "kiwami-handoff/..."` na raiz."""
    if caminho.suffix.lower() != ".toml" or not caminho.is_file():
        return False
    try:
        dados = tomllib.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return False
    return str(dados.get("formato", "")).startswith("kiwami-handoff/")


def carregar(caminho: Path) -> dict:
    try:
        texto = caminho.read_text(encoding="utf-8")
    except OSError as exc:
        raise HandoffError(f"não consegui ler {caminho}: {exc}") from exc
    try:
        return tomllib.loads(texto)
    except tomllib.TOMLDecodeError as exc:
        raise HandoffError(f"{caminho.name} não é TOML válido: {exc}") from exc


def itens(doc: dict, secao: str) -> list[dict]:
    valor = doc.get(secao, [])
    return valor if isinstance(valor, list) else []


def linha_do_id(caminho: Path, ident: str) -> int:
    """Onde o item está no arquivo — para o contrato de casos citar a linha."""
    alvo = re.compile(r'^\s*id\s*=\s*["\']' + re.escape(ident) + r'["\']')
    try:
        for n, linha in enumerate(caminho.read_text(encoding="utf-8").splitlines(), 1):
            if alvo.match(linha):
                return n
    except OSError:
        pass
    return 0


# --------------------------------------------------------------------------
# Regra 4: esquema fechado
# --------------------------------------------------------------------------
def _superficies() -> tuple[str, ...]:
    try:
        import flow_state
        return tuple(flow_state.SUPERFICIES_DE_RISCO)
    except Exception:  # pragma: no cover - flow_state sempre vem junto
        return ("autenticacao", "pagamento", "dados-pessoais", "migracao",
                "contrato-publico", "infraestrutura")


def lint(doc: dict) -> tuple[list[str], list[str]]:
    """(erros, avisos). Erro segura o portão; aviso é para quem escreveu ler."""
    erros: list[str] = []
    avisos: list[str] = []

    if doc.get("formato") != FORMATO:
        erros.append(f"`formato` precisa ser \"{FORMATO}\" (veio "
                     f"{doc.get('formato')!r}).")
    if doc.get("tipo") not in TIPOS:
        erros.append(f"`tipo` precisa ser um de {', '.join(TIPOS)} (veio "
                     f"{doc.get('tipo')!r}).")
    if not str(doc.get("atividade", "")).strip():
        erros.append("`atividade` vazia: o leitor não sabe de quem é isto.")
    versao = doc.get("versao")
    if not isinstance(versao, int) or isinstance(versao, bool) or versao < 1:
        erros.append("`versao` precisa ser inteiro a partir de 1.")
    delta = "base" in doc
    if delta:
        base = doc.get("base")
        if not isinstance(base, int) or isinstance(base, bool) or base < 1 or (
                isinstance(versao, int) and base >= versao):
            erros.append("`base` de um delta é a versão anterior: inteiro "
                         "menor que `versao`.")

    estranhas = sorted(k for k, v in doc.items()
                       if isinstance(v, list) and k not in SECOES)
    for nome in estranhas:
        erros.append(f"seção `[[{nome}]]` não existe no formato. As que "
                     f"existem: {', '.join(SECOES)}.")

    superficies = _superficies()
    ids: dict[str, set[str]] = {s: set() for s in SECOES}
    vivos: dict[str, set[str]] = {s: set() for s in SECOES}
    for secao in SECOES:
        padrao = re.compile(rf"^{PREFIXO[secao]}-\d{{2,}}$")
        for n, item in enumerate(itens(doc, secao), 1):
            onde = f"[[{secao}]] nº {n}"
            if not isinstance(item, dict):
                erros.append(f"{onde}: não é tabela.")
                continue
            ident = str(item.get("id", ""))
            if ident:
                onde = f"{secao} {ident}"
            status = item.get("status", "novo")
            removido = status == "removido"
            if "status" in item and status not in STATUS:
                erros.append(f"{onde}: `status` {status!r} fora de "
                             f"{', '.join(STATUS)}.")
            if removido and not delta:
                erros.append(f"{onde}: `removido` só existe num delta (com "
                             "`base`). Num documento cheio, tire o item.")
            faltam = [c for c in OBRIGATORIOS[secao]
                      if not removido and _vazio(item.get(c))]
            if faltam:
                erros.append(f"{onde}: falta {', '.join(faltam)}.")
            if ident and not padrao.match(ident):
                erros.append(f"{onde}: id precisa ser {PREFIXO[secao]}-NN.")
            if ident in ids[secao]:
                erros.append(f"{onde}: id repetido.")
            ids[secao].add(ident)
            if not removido:
                vivos[secao].add(ident)
            for campo in sorted(set(item) - CONHECIDOS[secao]):
                erros.append(f"{onde}: campo `{campo}` não existe nesta seção.")
            for (sec, campo), validos in FECHADOS.items():
                if sec == secao and campo in item and item[campo] not in validos:
                    erros.append(f"{onde}: `{campo}` {item[campo]!r} fora de "
                                 f"{', '.join(validos)}.")
            if secao == "requisito":
                risco = item.get("risco", [])
                if not isinstance(risco, list):
                    erros.append(f"{onde}: `risco` é lista.")
                else:
                    for r in risco:
                        if r not in superficies:
                            erros.append(f"{onde}: risco {r!r} fora de "
                                         f"{', '.join(superficies)}.")
            for campo, limite in LIMITE.items():
                valor = item.get(campo)
                if isinstance(valor, str):
                    if len(valor) > limite:
                        erros.append(
                            f"{onde}: `{campo}` com {len(valor)} caracteres "
                            f"(limite {limite}). Cite — `arquivo:linha`, id, "
                            "commit — em vez de copiar.")
                    if RE_CODIGO.search(valor):
                        erros.append(f"{onde}: `{campo}` tem código colado. "
                                     "Cite o arquivo e a linha.")
            for campo in ("requisitos", "alternativas", "risco", "onde",
                          "exceto"):
                if campo in item and not isinstance(item[campo], list):
                    erros.append(f"{onde}: `{campo}` é lista.")
            if secao == "invariante" and not removido:
                erros += [f"{onde}: {e}" for e in _erros_da_invariante(item)]
            if secao == "pergunta" and "bloqueia" in item and not isinstance(
                    item["bloqueia"], bool):
                erros.append(f"{onde}: `bloqueia` é true ou false.")

    # Referências resolvem. Num delta a referência pode apontar para o que só
    # existe na base, então lá isto é conferido depois do `juntar`.
    if not delta:
        reqs = vivos["requisito"]
        for secao, campo in (("mudanca", "requisitos"), ("decisao", "requisitos"),
                             ("invariante", "requisitos")):
            for item in itens(doc, secao):
                if not isinstance(item, dict):
                    continue
                for r in item.get(campo, []) if isinstance(item.get(campo), list) else []:
                    if r not in reqs:
                        erros.append(f"{secao} {item.get('id')}: cita {r}, "
                                     "que não é requisito deste documento.")
        cobertos: set[str] = set()
        mexidos: set[str] = set()
        for item in itens(doc, "caso"):
            if isinstance(item, dict):
                r = item.get("requisito")
                if r and r not in reqs:
                    erros.append(f"caso {item.get('id')}: prova {r}, que não "
                                 "é requisito deste documento.")
                cobertos.add(r)
        for item in itens(doc, "mudanca"):
            if isinstance(item, dict) and isinstance(item.get("requisitos"), list):
                mexidos.update(item["requisitos"])
        for r in sorted(reqs - cobertos):
            erros.append(f"requisito {r}: nenhum caso o prova. Todo requisito "
                         "tem ao menos um [[caso]].")
        if doc.get("tipo") == "sdd-sistema":
            for r in sorted(reqs - mexidos):
                avisos.append(f"requisito {r}: nenhuma mudança o cita. Se ele "
                              "já está atendido, diga onde numa decisão.")

    for item in itens(doc, "pergunta"):
        if isinstance(item, dict) and item.get("bloqueia") and item.get(
                "status") != "removido":
            erros.append(f"pergunta {item.get('id')} bloqueia: "
                         f"{item.get('texto', '')}")
    return erros, avisos


def _erros_da_invariante(item: dict) -> list[str]:
    """O que impede a regra de rodar. Regra que não roda não pode ficar verde."""
    erros = []
    padrao = item.get("padrao")
    if isinstance(padrao, str) and padrao:
        try:
            re.compile(padrao)
        except re.error as exc:
            erros.append(f"`padrao` não é expressão regular válida: {exc}.")
    elif "padrao" in item:
        erros.append("`padrao` é texto.")
    for campo in ("onde", "exceto"):
        valor = item.get(campo)
        if not isinstance(valor, list):
            continue
        for g in valor:
            if not isinstance(g, str) or not g.strip():
                erros.append(f"`{campo}` tem item vazio ou que não é texto.")
            elif g.startswith("/") or ".." in Path(g).parts:
                erros.append(f"`{campo}` {g!r} sai da raiz do projeto: use "
                             "caminho relativo a ela.")
    return erros


def _vazio(valor) -> bool:
    return valor is None or (isinstance(valor, (str, list)) and not valor)


# --------------------------------------------------------------------------
# Regra 3: delta
# --------------------------------------------------------------------------
def juntar(base: dict, delta: dict) -> dict:
    """A versão cheia: o item do delta substitui o da base pelo id; o
    `removido` some. Os itens novos entram no fim da seção."""
    if "base" not in delta:
        raise HandoffError("o segundo arquivo não é delta: não tem `base`.")
    if delta.get("base") != base.get("versao"):
        raise HandoffError(
            f"o delta é sobre a versão {delta.get('base')}, e a base é a "
            f"{base.get('versao')}. Junte na ordem.")
    if delta.get("atividade") != base.get("atividade"):
        raise HandoffError("base e delta são de atividades diferentes.")
    saida = {k: v for k, v in base.items() if k not in SECOES and k != "base"}
    saida["versao"] = delta.get("versao")
    for secao in SECOES:
        atuais = [dict(i) for i in itens(base, secao)]
        posicao = {i.get("id"): n for n, i in enumerate(atuais)}
        for item in itens(delta, secao):
            novo = {k: v for k, v in item.items() if k != "status"}
            if item.get("id") in posicao:
                atuais[posicao[item["id"]]] = (
                    None if item.get("status") == "removido" else novo)
            elif item.get("status") != "removido":
                posicao[item.get("id")] = len(atuais)
                atuais.append(novo)
        atuais = [i for i in atuais if i is not None]
        if atuais:
            saida[secao] = atuais
    return saida


def para_toml(doc: dict) -> str:
    """Escreve o documento. Só o que o esquema usa: texto, inteiro, booleano,
    lista de texto. A ordem é fixa, para o diff entre versões ser o que mudou."""
    linhas = []
    for chave in ("formato", "tipo", "atividade", "versao", "base"):
        if chave in doc:
            linhas.append(f"{chave} = {_valor(doc[chave])}")
    for secao in SECOES:
        for item in itens(doc, secao):
            linhas.append("")
            linhas.append(f"[[{secao}]]")
            ordem = list(OBRIGATORIOS[secao]) + sorted(
                set(item) - set(OBRIGATORIOS[secao]))
            for campo in ordem:
                if campo in item:
                    linhas.append(f"{campo} = {_valor(item[campo])}")
    return "\n".join(linhas) + "\n"


def _valor(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_valor(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


# --------------------------------------------------------------------------
# Regra 1: o contrato de leitura
# --------------------------------------------------------------------------
def fatia(doc: dict, papel: str) -> dict:
    if papel not in PAPEIS:
        raise HandoffError(f"papel {papel!r} não existe. Os que existem: "
                           f"{', '.join(PAPEIS)}.")
    campos = PAPEIS[papel]
    saida = {k: doc[k] for k in ("formato", "tipo", "atividade", "versao")
             if k in doc}
    saida["papel"] = papel
    filtro = FILTRO_DO_PAPEL.get(papel)
    arriscados = {r.get("id") for r in itens(doc, "requisito")
                  if r.get("risco")}
    for secao, escolhidos in campos.items():
        lista = []
        for item in itens(doc, secao):
            if filtro == "risco":
                ligados = set(item.get("requisitos", [])) | {item.get("id"),
                                                            item.get("requisito")}
                if not (ligados & arriscados):
                    continue
            if filtro == "tela" and secao == "caso" and item.get(
                    "tipo", "unit") == "unit":
                continue
            lista.append(item if escolhidos is None else
                         {k: item[k] for k in escolhidos if k in item})
        if lista:
            saida[secao] = lista
    return saida


# --------------------------------------------------------------------------
# Regra 5: legível para gente
# --------------------------------------------------------------------------
TITULO = {"requisito": "Requisitos", "decisao": "Decisões",
          "mudanca": "Mudanças no código", "caso": "Casos de teste",
          "pergunta": "Perguntas em aberto",
          "invariante": "Invariantes (conferidas sem modelo)"}
NOME_DO_TIPO = {"sdd-negocio": "SDD de negócio", "sdd-sistema": "SDD de sistema"}


def render(doc: dict) -> str:
    """Markdown em pt-BR. Determinístico: o mesmo TOML dá o mesmo texto,
    sem modelo no meio — é o que deixa a pessoa ler sem que alguém reescreva."""
    out = [f"# {NOME_DO_TIPO.get(doc.get('tipo'), doc.get('tipo'))} — "
           f"atividade {doc.get('atividade')} (versão {doc.get('versao')})"]
    if "papel" in doc:
        out.append(f"\n_Fatia para o papel `{doc['papel']}`._")
    if "base" in doc:
        out.append(f"\n_Delta sobre a versão {doc['base']}._")
    for secao in SECOES:
        lista = itens(doc, secao)
        if not lista:
            continue
        out.append(f"\n## {TITULO[secao]}\n")
        for i in lista:
            out.append(_render_item(secao, i))
    return "\n".join(out) + "\n"


def _render_item(secao: str, i: dict) -> str:
    marca = f" _({i['status']})_" if i.get("status") else ""
    if secao == "requisito":
        extra = []
        if i.get("risco"):
            extra.append("risco: " + ", ".join(i["risco"]))
        if i.get("origem"):
            extra.append("origem: " + i["origem"])
        cauda = f" — {'; '.join(extra)}" if extra else ""
        return f"- **{i.get('id')}**{marca} {i.get('texto', '')}{cauda}"
    if secao == "decisao":
        linhas = [f"- **{i.get('id')}**{marca} {i.get('escolha', '')}",
                  f"  - Por quê: {i.get('porque', '')}"]
        if i.get("alternativas"):
            linhas.append("  - Descartadas: " + "; ".join(i["alternativas"]))
        if i.get("adr"):
            linhas.append(f"  - ADR: {i['adr']}")
        if i.get("requisitos"):
            linhas.append("  - Atende: " + ", ".join(i["requisitos"]))
        return "\n".join(linhas)
    if secao == "mudanca":
        acao = {"criar": "criar", "alterar": "alterar", "remover": "remover"}.get(
            i.get("acao"), i.get("acao"))
        texto = f"- **{i.get('id')}**{marca} {acao} `{i.get('arquivo', '')}`"
        if i.get("descricao"):
            texto += f" — {i['descricao']}"
        if i.get("requisitos"):
            texto += f" ({', '.join(i['requisitos'])})"
        return texto
    if secao == "caso":
        tipo = f" [{i['tipo']}]" if i.get("tipo") else ""
        return (f"- **{i.get('id')}**{marca}{tipo} prova {i.get('requisito', '')}"
                f"\n  - Dado {i.get('dado', '')}\n  - Quando {i.get('quando', '')}"
                f"\n  - Então {i.get('entao', '')}")
    if secao == "invariante":
        verbo = ("nenhuma linha casa" if i.get("regra") == "proibido"
                 else "ao menos uma linha casa")
        linhas = [f"- **{i.get('id')}**{marca} {i.get('texto', '')}"]
        if i.get("padrao"):
            linhas.append(f"  - Regra: {verbo} `{i['padrao']}` em "
                          + ", ".join(f"`{g}`" for g in i.get("onde", [])))
        if i.get("exceto"):
            linhas.append("  - Exceto: " + ", ".join(f"`{g}`" for g in i["exceto"]))
        if i.get("requisitos"):
            linhas.append("  - Atende: " + ", ".join(i["requisitos"]))
        return "\n".join(linhas)
    bloq = " **(bloqueia)**" if i.get("bloqueia") else ""
    return f"- **{i.get('id')}**{marca}{bloq} {i.get('texto', '')}"


# --------------------------------------------------------------------------
# Contrato de casos
# --------------------------------------------------------------------------
def texto_do_caso(caso: dict) -> str:
    """O texto que o contrato de casos imprime e cuja impressão confere.
    Mudar dado, quando ou então muda a impressão — igual à prosa."""
    return (f"{caso.get('id')} — prova {caso.get('requisito', '')}. "
            f"Dado {caso.get('dado', '')}. Quando {caso.get('quando', '')}. "
            f"Então {caso.get('entao', '')}.")


def casos_do_handoff(caminho: Path) -> list[dict]:
    doc = carregar(caminho)
    return [{"id": c.get("id"), "linha": linha_do_id(caminho, c.get("id", "")),
             "texto": texto_do_caso(c)}
            for c in itens(doc, "caso") if c.get("status") != "removido"]


# --------------------------------------------------------------------------
# Cruzar com a prosa
# --------------------------------------------------------------------------
RE_PREFIXO = re.compile(r"[A-Z][A-Z0-9]*\Z")


def prefixos_do_projeto(agents: Path | None = None) -> list[str]:
    """`[handoff] prefixos_casos` do config: como ESTE projeto numera o caso.

    Um projeto que chama o critério de aceite de `SRC-01` tem a prosa sem
    nenhum `CT`/`CA`, e sem esta chave o `cruzar` recusa toda passagem fiel a
    ela. Só prefixo bem formado vale (maiúsculas e dígitos); o resto é
    ignorado, e config ilegível vale lista vazia: o cruzamento nunca morre por
    causa do config.
    """
    try:
        sys.path.insert(0, str(AQUI.parent / "flow-state"))
        import config
        bruto = config.obter("handoff.prefixos_casos", [], agents)
    except Exception:
        return []
    if isinstance(bruto, str):
        bruto = [bruto]
    if not isinstance(bruto, list):
        return []
    return [p.strip().upper() for p in bruto
            if isinstance(p, str) and RE_PREFIXO.match(p.strip().upper())]


def prefixos_da_prosa(doc: dict, extras: list[str] | None = None) -> list[str]:
    """`CT`, `CA`, os do projeto e, se a atividade começa por número, `CT<n>` e `CA<n>`."""
    prefixos = ["CT", "CA"] + [p for p in (extras or []) if p not in ("CT", "CA")]
    numero = re.match(r"\d+", str(doc.get("atividade", "")))
    if numero:
        prefixos += [f"CT{numero.group(0)}", f"CA{numero.group(0)}"]
    return prefixos


def normalizar_caso(ident: str, prefixos: list[str]) -> str:
    """`CA-01`, `CA34175-01` → `CT-01`: o prefixo mais longo que casa sai."""
    for p in sorted(prefixos, key=len, reverse=True):
        if ident.startswith(p + "-"):
            return "CT-" + ident[len(p) + 1:]
    return ident


def cruzar(doc: dict, prosa: Path, extras: list[str] | None = None) -> list[str]:
    """A passagem e a SDD em prosa falam dos mesmos casos?

    No modo `estruturado` a prosa continua sendo o documento do portão — é ela
    que a pessoa aprova e que a matriz confere —, e a passagem é o que o 8 e o 9
    leem. Duas fontes é o risco de deriva, e este cruzamento é o que o segura:
    todo CT/CA definido na prosa existe na passagem, e o contrário.
    """
    sys.path.insert(0, str(AQUI.parent / "matrix"))
    import matrix as M
    texto = M.ler_documento(prosa)
    # A prosa numera o caso de três jeitos: `CT-01`, `CA-01` e, em projeto que
    # põe a atividade no id, `CA34175-01`. A passagem só numera `CT-NN`; os
    # três viram o mesmo `CT-01`. Até a 3.9.0 só os dois primeiros eram
    # lidos, e uma SDD real de 54 casos `CA<atividade>-NN` parecia sem caso
    # nenhum — toda passagem fiel a ela era recusada na saída do step 3.
    prefixos = prefixos_da_prosa(doc, extras)
    _, ocs = M.varrer(texto, prefixos)
    na_prosa = {normalizar_caso(o.ident, prefixos) for o in ocs
                if o.tipo == "definicao"}
    na_passagem = {c.get("id") for c in itens(doc, "caso")
                   if c.get("status") != "removido"}
    erros = [f"{i} está na prosa ({prosa.name}) e não está na passagem"
             for i in sorted(na_prosa - na_passagem)]
    erros += [f"{i} está na passagem e não está na prosa ({prosa.name})"
              for i in sorted(na_passagem - na_prosa)]
    return erros


# --------------------------------------------------------------------------
# Invariantes: a regra estrutural conferida sem modelo
# --------------------------------------------------------------------------
# Pasta que nunca é código do projeto. Quem quer olhar dentro de uma delas
# escreve o glob começando por ela: a varredura parte do prefixo literal.
PASTAS_PULADAS = {".git", "node_modules", ".agents", "__pycache__"}
BYTES_POR_ARQUIVO = 2_000_000
ACHADOS_POR_INVARIANTE = 20


def glob_para_regex(glob: str) -> re.Pattern:
    """`**` atravessa pasta, `*` e `?` não. `src/**/X.java` casa
    `src/X.java` e `src/a/b/X.java`; `**/X.java` casa na raiz também."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append(r"(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(r".*")
            i += 2
        elif glob[i] == "*":
            out.append(r"[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append(r"[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def _prefixo_literal(glob: str) -> str:
    partes = []
    for parte in glob.split("/")[:-1]:
        if any(c in parte for c in "*?["):
            break
        partes.append(parte)
    return "/".join(partes)


def arquivos_da_invariante(raiz: Path, onde: list[str],
                           exceto: list[str]) -> list[str]:
    """Os caminhos relativos (com `/`) que a regra olha, em ordem."""
    import os
    casar = [glob_para_regex(g) for g in onde]
    tirar = [glob_para_regex(g) for g in exceto]
    achados: set[str] = set()
    for inicio in sorted({_prefixo_literal(g) for g in onde}):
        base = raiz / inicio if inicio else raiz
        if not base.is_dir():
            continue
        for pasta, subpastas, arquivos in os.walk(base):
            subpastas[:] = sorted(d for d in subpastas if d not in PASTAS_PULADAS)
            for nome in arquivos:
                rel = Path(pasta, nome).relative_to(raiz).as_posix()
                if (any(r.match(rel) for r in casar)
                        and not any(r.match(rel) for r in tirar)):
                    achados.add(rel)
    return sorted(achados)


def conferir_invariante(item: dict, raiz: Path) -> tuple[bool, list[str]]:
    """(vale, linhas). As linhas dizem onde quebrou, ou o que foi olhado.

    Glob que não casa arquivo nenhum é VERMELHO, nas duas regras: um
    `proibido` sobre zero arquivos é verdade vazia, e o erro de digitação no
    caminho deixaria a regra verde para sempre.
    """
    regex = re.compile(item["padrao"])
    arquivos = arquivos_da_invariante(raiz, item.get("onde", []),
                                      item.get("exceto", []))
    if not arquivos:
        return False, [f"nenhum arquivo casa {', '.join(item.get('onde', []))} "
                       f"em {raiz}: a regra não olhou nada. Corrija o `onde`."]
    casos = []
    for rel in arquivos:
        alvo = raiz / rel
        try:
            if alvo.stat().st_size > BYTES_POR_ARQUIVO:
                continue
            texto = alvo.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for n, linha in enumerate(texto.splitlines(), 1):
            if regex.search(linha):
                casos.append(f"{rel}:{n}: {linha.strip()[:160]}")
    if item.get("regra") == "exigido":
        if casos:
            return True, [f"{len(casos)} linha(s) casam, em {len(arquivos)} "
                          "arquivo(s) olhado(s)"]
        return False, [f"nenhuma linha casa `{item['padrao']}` nos "
                       f"{len(arquivos)} arquivo(s) olhado(s)"]
    if not casos:
        return True, [f"{len(arquivos)} arquivo(s) olhado(s), nenhuma linha casa"]
    sobra = len(casos) - ACHADOS_POR_INVARIANTE
    return False, casos[:ACHADOS_POR_INVARIANTE] + (
        [f"... e mais {sobra}"] if sobra > 0 else [])


def conferir_invariantes(doc: dict, raiz: Path) -> list[tuple[str, bool, list[str]]]:
    vivas = [i for i in itens(doc, "invariante")
             if isinstance(i, dict) and i.get("status") != "removido"]
    return [(str(i.get("id")), *conferir_invariante(i, raiz)) for i in vivas]


# --------------------------------------------------------------------------
# Medir
# --------------------------------------------------------------------------
def medir(doc: dict, bruto: bytes, prosa: Path | None) -> list[str]:
    linhas = []
    base = len(bruto)
    if prosa:
        tamanho = prosa.stat().st_size
        reducao = 100 * (1 - base / tamanho) if tamanho else 0
        linhas.append(f"prosa {prosa.name}: {tamanho:,} bytes")
        linhas.append(f"estruturado: {base:,} bytes ({reducao:.0f}% menor)")
    else:
        linhas.append(f"estruturado: {base:,} bytes")
    linhas.append("por papel (o que cada leitor recebe):")
    for papel in PAPEIS:
        tam = len(para_toml_fatia(fatia(doc, papel)).encode("utf-8"))
        linhas.append(f"  {papel:<10} {tam:>9,} bytes")
    linhas.append("bytes, não tokens: token depende do tokenizador. A razão "
                  "entre dois textos do mesmo idioma é a que importa.")
    return linhas


def para_toml_fatia(doc: dict) -> str:
    cabeca = {k: v for k, v in doc.items() if k != "papel"}
    texto = para_toml(cabeca)
    if "papel" in doc:
        texto = f"# papel = {doc['papel']}\n" + texto
    return texto


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="handoff.py",
        description="O formato de passagem entre steps (kiwami-handoff/1).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lint", help="confere o esquema; código 1 se houver erro")
    s.add_argument("arquivo")
    s = sub.add_parser("render", help="markdown pt-BR para gente ler")
    s.add_argument("arquivo")
    s.add_argument("--para", help="renderiza só a fatia deste papel")
    s = sub.add_parser("ler", help="a fatia de um papel, em TOML")
    s.add_argument("arquivo")
    s.add_argument("--para", required=True, help=", ".join(PAPEIS))
    s = sub.add_parser("juntar", help="aplica um delta sobre a base")
    s.add_argument("base")
    s.add_argument("delta")
    s = sub.add_parser("cruzar", help="os casos da passagem e os da prosa batem")
    s.add_argument("arquivo")
    s.add_argument("--prosa", required=True, help="a SDD em prosa do portão")
    s = sub.add_parser("medir", help="tamanho, por papel e contra a prosa")
    s.add_argument("arquivo")
    s.add_argument("--prosa", help="a versão em prosa, para comparar")
    s = sub.add_parser("invariantes",
                       help="confere as [[invariante]] no código; 1 se alguma quebra")
    s.add_argument("arquivo")
    s.add_argument("--raiz", default=".", help="a raiz do código (padrão: .)")
    a = p.parse_args(argv)

    try:
        if a.cmd == "juntar":
            doc = juntar(carregar(Path(a.base)), carregar(Path(a.delta)))
            erros, _ = lint(doc)
            if erros:
                for e in erros:
                    print(f"erro: {e}", file=sys.stderr)
                return 1
            print(para_toml(doc), end="")
            return 0
        caminho = Path(a.arquivo)
        doc = carregar(caminho)
        if a.cmd == "lint":
            erros, avisos = lint(doc)
            for e in erros:
                print(f"erro: {e}")
            for e in avisos:
                print(f"aviso: {e}")
            if not erros:
                print(f"{caminho.name}: ok ({sum(len(itens(doc, s)) for s in SECOES)} itens)")
            return 1 if erros else 0
        if a.cmd == "render":
            print(render(fatia(doc, a.para) if a.para else doc), end="")
            return 0
        if a.cmd == "ler":
            print(para_toml_fatia(fatia(doc, a.para)), end="")
            return 0
        if a.cmd == "cruzar":
            erros = cruzar(doc, Path(a.prosa), prefixos_do_projeto())
            for e in erros:
                print(f"erro: {e}")
            if not erros:
                print(f"{caminho.name} e {Path(a.prosa).name}: os mesmos "
                      f"{len(itens(doc, 'caso'))} casos")
            return 1 if erros else 0
        if a.cmd == "medir":
            prosa = Path(a.prosa) if a.prosa else None
            print("\n".join(medir(doc, caminho.read_bytes(), prosa)))
            return 0
        if a.cmd == "invariantes":
            # Regra mal escrita não roda, e regra que não roda não é verde.
            erros = [e for e in lint(doc)[0] if e.startswith("invariante ")
                     or "[[invariante]]" in e]
            if erros:
                for e in erros:
                    print(f"erro: {e}")
                return 1
            raiz = Path(a.raiz).resolve()
            resultado = conferir_invariantes(doc, raiz)
            if not resultado:
                print(f"{caminho.name}: nenhuma [[invariante]] declarada.")
                return 0
            quebradas = [i for i, vale, _ in resultado if not vale]
            for ident, vale, linhas in resultado:
                item = next(x for x in itens(doc, "invariante")
                            if str(x.get("id")) == ident)
                print(f"[{'ok' if vale else 'QUEBROU'}] {ident} "
                      f"({item.get('regra')}): {item.get('texto', '')}")
                for linha in linhas:
                    print(f"    {linha}")
            print(f"{caminho.name}: {len(resultado) - len(quebradas)} de "
                  f"{len(resultado)} invariante(s) valem"
                  + (f"; quebrada(s): {', '.join(quebradas)}" if quebradas else "")
                  + f". Raiz: {raiz}")
            return 1 if quebradas else 0
    except HandoffError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    for _fluxo in (sys.stdout, sys.stderr):
        if hasattr(_fluxo, "reconfigure"):
            try:
                _fluxo.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    sys.exit(main())
