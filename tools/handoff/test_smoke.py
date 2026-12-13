"""Smoke do formato de passagem. Roda tudo num diretório temporário."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# A camada da máquina (~/.config) nunca entra num teste; os subprocessos herdam.
os.environ["KIWAMI_CONFIG_DIR"] = tempfile.mkdtemp(prefix="handoff-maquina-")
os.environ.pop("KIWAMI_PERFIL_COTA", None)
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import handoff as H  # noqa: E402

falhas = 0


def ok(cond, nome, detalhe=""):
    global falhas
    if cond:
        print(f"  ok   {nome}")
    else:
        falhas += 1
        print(f"  FALHA {nome}\n        {str(detalhe)[:600]}")


tmp = Path(tempfile.mkdtemp(prefix="handoff-teste-"))
CHEIO = """formato = "kiwami-handoff/1"
tipo = "sdd-sistema"
atividade = "H1"
versao = 1

[[requisito]]
id = "R-01"
texto = "O total considera o cupom."
risco = ["pagamento"]

[[requisito]]
id = "R-02"
texto = "A tela mostra o cupom."

[[decisao]]
id = "D-01"
escolha = "Calcular no serviço."
porque = "API e tela precisam do mesmo total."
requisitos = ["R-01"]

[[mudanca]]
id = "M-01"
arquivo = "src/servico.ts"
acao = "alterar"
requisitos = ["R-01"]

[[mudanca]]
id = "M-02"
arquivo = "src/Tela.tsx"
acao = "alterar"
requisitos = ["R-02"]

[[caso]]
id = "CT-01"
requisito = "R-01"
dado = "pedido de 100 com cupom de 10%"
quando = "salvar"
entao = "total 90"
tipo = "unit"

[[caso]]
id = "CT-02"
requisito = "R-02"
dado = "pedido com cupom"
quando = "abrir a tela"
entao = "o cupom aparece"
tipo = "e2e"
"""
cheio = tmp / "H1-sdd-sistema.toml"
cheio.write_text(CHEIO, encoding="utf-8")
doc = H.carregar(cheio)

# --------------------------------------------------------------------------
print("Esquema fechado")
# --------------------------------------------------------------------------
erros, avisos = H.lint(doc)
ok(not erros and not avisos, "documento correto passa sem erro nem aviso", erros + avisos)
ok(H.eh_handoff(cheio), "eh_handoff reconhece pelo `formato`")
md = tmp / "x.md"
md.write_text("# prosa\n", encoding="utf-8")
ok(not H.eh_handoff(md), "markdown não é passagem")


def erros_de(texto):
    import tomllib
    return " | ".join(H.lint(tomllib.loads(texto))[0])


e = erros_de(CHEIO.replace('porque = "API e tela precisam do mesmo total."\n', ""))
ok("D-01: falta porque" in e, "decisão sem `porque` é erro", e)
e = erros_de(CHEIO.replace('acao = "alterar"\nrequisitos = ["R-01"]',
                           'acao = "mexer"\nrequisitos = ["R-01"]'))
ok("`acao` 'mexer'" in e, "valor fora do vocabulário fechado é erro", e)
e = erros_de(CHEIO.replace('risco = ["pagamento"]', 'risco = ["dinheiro"]'))
ok("risco 'dinheiro'" in e, "risco fora das superfícies do flow_state é erro", e)
e = erros_de(CHEIO.replace('requisito = "R-02"\ndado', 'requisito = "R-01"\ndado'))
ok("R-02: nenhum caso o prova" in e, "requisito sem caso é erro", e)
e = erros_de(CHEIO.replace('requisitos = ["R-02"]', 'requisitos = ["R-09"]'))
ok("cita R-09" in e, "referência que não resolve é erro", e)
e = erros_de(CHEIO.replace('id = "CT-02"', 'id = "CT-01"'))
ok("id repetido" in e, "id repetido é erro", e)
e = erros_de(CHEIO.replace('id = "R-02"', 'id = "R2"').replace('"R-02"', '"R2"'))
ok("id precisa ser R-NN" in e, "id fora do padrão é erro", e)
e = erros_de(CHEIO.replace('texto = "A tela mostra o cupom."',
                           'texto = "' + "x" * 450 + '"'))
ok("limite 400" in e, "texto longo é cópia, e é erro", e)
e = erros_de(CHEIO.replace('texto = "A tela mostra o cupom."',
                           'texto = """veja\n```ts\nconst a = 1\n```"""'))
ok("código colado" in e, "bloco de código num campo é erro", e)
e = erros_de(CHEIO + '\n[[pergunta]]\nid = "P-01"\ntexto = "qual o teto?"\nbloqueia = true\n')
ok("P-01 bloqueia" in e, "pergunta bloqueante segura o portão", e)
e = erros_de(CHEIO + '\n[[anexo]]\nid = "A-01"\n')
ok("`[[anexo]]` não existe" in e, "seção desconhecida é erro", e)
e = erros_de(CHEIO.replace('tipo = "unit"', 'tipo = "unit"\ncor = "azul"'))
ok("campo `cor`" in e, "campo desconhecido é erro", e)
e = erros_de(CHEIO.replace('requisitos = ["R-02"]', 'requisitos = ["R-01"]'))
import tomllib  # noqa: E402
_, av = H.lint(tomllib.loads(CHEIO.replace('requisitos = ["R-02"]', 'requisitos = ["R-01"]')))
ok(not e and any("R-02: nenhuma mudança" in a for a in av),
   "requisito sem mudança é aviso, não erro", (e, av))

# --------------------------------------------------------------------------
print("\nLeitura por papel")
# --------------------------------------------------------------------------
seg = H.fatia(doc, "seguranca")
ok([r["id"] for r in seg.get("requisito", [])] == ["R-01"]
   and [m["id"] for m in seg.get("mudanca", [])] == ["M-01"],
   "segurança recebe só o que toca superfície de risco", seg)
_infra = tomllib.loads(CHEIO.replace(
    'texto = "A tela mostra o cupom."',
    'texto = "A tela mostra o cupom."\nrisco = ["infraestrutura"]'))
ok(not H.lint(_infra)[0]
   and [r["id"] for r in H.fatia(_infra, "seguranca").get("requisito", [])]
   == ["R-01", "R-02"],
   "risco `infraestrutura` passa no lint e entra na fatia da segurança",
   H.lint(_infra))
rt = H.fatia(doc, "runtime")
ok([c["id"] for c in rt.get("caso", [])] == ["CT-02"],
   "runtime recebe só os casos que não são unit", rt)
ok("mudanca" not in H.fatia(doc, "negocio"), "negócio não recebe mudança de código")
q = H.fatia(doc, "qualidade")
ok(q["requisito"] == [{"id": "R-01"}, {"id": "R-02"}],
   "qualidade recebe só o id do requisito", q["requisito"])
tamanho = len(cheio.read_bytes())
ok(all(len(H.para_toml_fatia(H.fatia(doc, p)).encode()) <= tamanho + 20 for p in H.PAPEIS),
   "nenhuma fatia é maior que o documento")
try:
    H.fatia(doc, "chefe")
    ok(False, "papel desconhecido é recusado")
except H.HandoffError:
    ok(True, "papel desconhecido é recusado")

# --------------------------------------------------------------------------
print("\nRender e delta")
# --------------------------------------------------------------------------
r1, r2 = H.render(doc), H.render(H.carregar(cheio))
ok(r1 == r2, "render é determinístico")
ok("Por quê: API e tela" in r1 and "## Casos de teste" in r1, "render em pt-BR", r1[:300])
import tomllib as _t  # noqa: E402
ok(_t.loads(H.para_toml(doc)) == doc, "para_toml ida e volta preserva o documento")
delta = """formato = "kiwami-handoff/1"
tipo = "sdd-sistema"
atividade = "H1"
versao = 2
base = 1

[[requisito]]
id = "R-02"
status = "removido"

[[mudanca]]
id = "M-02"
status = "removido"

[[caso]]
id = "CT-02"
status = "removido"

[[caso]]
id = "CT-01"
requisito = "R-01"
dado = "pedido de 100 com cupom de 20%"
quando = "salvar"
entao = "total 80"
status = "alterado"
"""
erros, _ = H.lint(_t.loads(delta))
ok(not erros, "delta com `removido` passa no lint", erros)
junto = H.juntar(doc, _t.loads(delta))
ok(junto["versao"] == 2 and [r["id"] for r in junto["requisito"]] == ["R-01"]
   and junto["caso"][0]["entao"] == "total 80" and "status" not in junto["caso"][0],
   "juntar aplica o delta: substitui, remove, e tira o status", junto)
ok(not H.lint(junto)[0], "o documento juntado passa no lint")
e = erros_de(CHEIO.replace('tipo = "e2e"', 'tipo = "e2e"\nstatus = "removido"'))
ok("só existe num delta" in e, "`removido` fora de delta é erro", e)
try:
    H.juntar(junto, _t.loads(delta))
    ok(False, "delta sobre a versão errada é recusado")
except H.HandoffError:
    ok(True, "delta sobre a versão errada é recusado")

# --------------------------------------------------------------------------
print("\nContrato de casos lê a passagem; flow_state segura a saída do 3")
# --------------------------------------------------------------------------
proj = tmp / "proj"
(proj / ".agents" / "atividades").mkdir(parents=True)
(proj / ".agents" / "kiwami-ai-flow").mkdir()
(proj / ".agents" / "config.toml").write_text(
    '[projeto]\nnome = "t"\n\n[handoff]\nformato = "estruturado"\n', encoding="utf-8")
(proj / "docs").mkdir()
sdd = proj / "docs" / "H1-sdd-sistema.toml"
sdd.write_text(CHEIO, encoding="utf-8")
env = {**os.environ, "KIWAMI_AGENTS_DIR": str(proj / ".agents"),
       "HOME": str(tmp / "home")}
FS = str(AQUI.parent / "flow-state" / "flow_state.py")
MX = str(AQUI.parent / "matrix" / "matrix.py")
HF = str(AQUI / "handoff.py")


def rodar(cmd, entrada=None):
    r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True,
                       cwd=str(proj), env=env, input=entrada, encoding="utf-8",
                       timeout=120)
    return r.returncode, r.stdout + r.stderr


rodar([FS, "iniciar", "H1", "--titulo", "t", "--trilha", "curta"])
c, o = rodar([MX, "casos", "gerar", "--atividade", "H1", "--sdd", str(sdd)])
contrato = proj / ".agents" / "atividades" / "H1-casos.json"
d = json.loads(contrato.read_text(encoding="utf-8")) if contrato.is_file() else {}
ok(c == 0 and [x["id"] for x in d.get("casos", [])] == ["CT-01", "CT-02"],
   "`casos gerar` lê os [[caso]] da passagem", o)
ok(d and d["casos"][0]["linha"] > 0 and "Dado pedido de 100" in d["casos"][0]["texto"],
   "com a linha do id e o texto montado de dado/quando/então", d.get("casos"))
(proj / "src").mkdir()
(proj / "src" / "x.spec.ts").write_text("it('CT-01', ()=>{})\nit('CT-02', ()=>{})\n",
                                         encoding="utf-8")
rodar([MX, "casos", "verde", "--atividade", "H1", "--codigo", "0", "-"], "ok\n")
c, o = rodar([MX, "conferir-testes", "--atividade", "H1", "--raiz", "."])
ok(c == 0 or "[ALTO]" not in o, "conferir-testes bate contrato e passagem", o)
sdd.write_text(CHEIO.replace('entao = "total 90"', 'entao = "total 95"'), encoding="utf-8")
c, o = rodar([MX, "conferir-testes", "--atividade", "H1", "--raiz", "."])
ok(c == 1 and "CT-01" in o, "mudar o `entao` na passagem é o mesmo ALTO da prosa", o)
sdd.write_text(CHEIO, encoding="utf-8")

# Saída do step 3: num projeto de trilha completa o 3 existe.
rodar([FS, "iniciar", "H2", "--titulo", "t", "--trilha", "sistema"])
c, o = rodar([FS, "status", "H2"])
quebrado = proj / "docs" / "H2-sdd-sistema.toml"
quebrado.write_text(CHEIO.replace('atividade = "H1"', 'atividade = "H2"')
                    .replace('porque = "API e tela precisam do mesmo total."\n', ""),
                    encoding="utf-8")
c, o = rodar([FS, "artefato", "H2", "--tipo", "passagem", "--caminho",
              "docs/H2-sdd-sistema.toml"])
ok(c == 0 and "PASSAGEM ESTRUTURADA COM ERRO" in o and "falta porque" in o,
   "`artefato` registra e avisa o erro da passagem", o)
ativ = (proj / ".agents" / "atividades" / "H2.md").read_text(encoding="utf-8")
passo = next((l for l in ativ.splitlines() if l.startswith("step:")), "")
c, o = rodar([FS, "status", "H2"])
ok("passagem: estruturado" in o or "step:     1" in o or "step:     2" in o,
   "status mostra o formato quando o step é 3 (ou a trilha ainda não chegou)", o)
# leva até o 3 sem portões, para testar a saída
c, o = rodar([FS, "avancar", "H2", "--step", "3", "--forcar", "--nota", "teste"])
c, o = rodar([FS, "status", "H2"])
ok("passagem: estruturado" in o, "no step 3 o status diz que a SDD sai em TOML", o)
c, o = rodar([FS, "avancar", "H2", "--nota", "teste"])
ok(c != 0 and "passagem estruturada" in o.lower() and "falta porque" in o,
   "sair do 3 com passagem quebrada é recusado", o)
quebrado.write_text(CHEIO.replace('atividade = "H1"', 'atividade = "H2"'), encoding="utf-8")
c, o = rodar([FS, "avancar", "H2", "--nota", "teste"])
ok("passagem estruturada" not in o.lower(), "com a passagem correta a recusa some", o)

# A prosa continua sendo o documento do portão; os casos das duas batem.
rodar([FS, "iniciar", "H3", "--titulo", "t", "--trilha", "sistema"])
rodar([FS, "avancar", "H3", "--step", "3", "--forcar", "--nota", "teste"])
prosa = proj / "docs" / "H3-sdd-sistema.md"
prosa.write_text("# SDD\n\n| Caso | Texto |\n| --- | --- |\n| CT-01 | total 90 |\n"
                 "| CT-02 | cupom aparece |\n| CT-03 | cupom vencido |\n", encoding="utf-8")
(proj / "docs" / "H3-passagem.toml").write_text(
    CHEIO.replace('atividade = "H1"', 'atividade = "H3"'), encoding="utf-8")
rodar([FS, "artefato", "H3", "--tipo", "sdd-sistema", "--caminho", "docs/H3-sdd-sistema.md"])
c, o = rodar([FS, "artefato", "H3", "--tipo", "passagem", "--caminho", "docs/H3-passagem.toml"])
ok("TIPO FORA DO VOCABULÁRIO" not in o, "`passagem` é tipo reconhecido", o)
c, o = rodar([FS, "avancar", "H3", "--nota", "teste"])
ok(c != 0 and "CT-03 está na prosa" in o, "caso da prosa que falta na passagem segura a saída do 3", o)
c, o = rodar([HF, "cruzar", str(proj / "docs" / "H3-passagem.toml"), "--prosa", str(prosa)])
ok(c == 1 and "CT-03" in o, "`cruzar` pela linha de comando diz o mesmo", o)
prosa.write_text(prosa.read_text(encoding="utf-8").replace("| CT-03 | cupom vencido |\n", ""),
                 encoding="utf-8")
c, o = rodar([HF, "cruzar", str(proj / "docs" / "H3-passagem.toml"), "--prosa", str(prosa)])
ok(c == 0 and "os mesmos 2 casos" in o, "prosa e passagem com os mesmos casos: ok", o)

# 3.9.1: projeto que põe a atividade no id do caso (`CA<atividade>-NN`). Numa
# SDD real de 54 casos assim, o cruzar não via caso nenhum na prosa e recusava
# toda passagem fiel a ela.
p4 = proj / "docs" / "4321-passagem.toml"
p4.write_text(CHEIO.replace('atividade = "H1"', 'atividade = "4321-backend"'), encoding="utf-8")
prosa4 = proj / "docs" / "4321-sdd.md"
prosa4.write_text("# SDD\n\n| Caso | Texto |\n| --- | --- |\n| CA4321-01 | total 90 |\n"
                  "| CA4321-02 | cupom aparece |\n", encoding="utf-8")
c, o = rodar([HF, "cruzar", str(p4), "--prosa", str(prosa4)])
ok(c == 0 and "os mesmos 2 casos" in o, "`CA<atividade>-NN` na prosa vale como `CT-NN`", o)
prosa4.write_text(prosa4.read_text(encoding="utf-8") + "| CA4321-03 | vencido |\n",
                  encoding="utf-8")
c, o = rodar([HF, "cruzar", str(p4), "--prosa", str(prosa4)])
ok(c == 1 and "CT-03 está na prosa" in o, "e o caso a mais na prosa continua sendo pego", o)

c, o = rodar([HF, "medir", str(sdd), "--prosa", str(md)])
ok(c == 0 and "por papel" in o and "bytes, não tokens" in o, "`medir` diz que mede em bytes", o)
c, o = rodar([HF, "lint", str(quebrado)])
ok(c == 0 and "ok" in o, "CLI lint: código 0 no documento correto", o)

# --------------------------------------------------------------------------
print("\nInvariantes (3.11.0): a regra estrutural vira portão")
# --------------------------------------------------------------------------
INV = CHEIO + """
[[invariante]]
id = "INV-01"
texto = "Só o serviço aplica cupom."
regra = "proibido"
padrao = 'aplicarCupom\\('
onde = ["src/**/*.ts", "src/**/*.tsx"]
exceto = ["src/servico.ts", "**/*.spec.ts"]
requisitos = ["R-01"]

[[invariante]]
id = "INV-02"
texto = "A tela não importa o banco."
regra = "proibido"
padrao = '^\\s*import .*\\.\\./db'
onde = ["src/*.tsx"]

[[invariante]]
id = "INV-03"
texto = "O serviço valida o cupom."
regra = "exigido"
padrao = 'validarCupom\\('
onde = ["src/servico.ts"]
"""
_inv = tomllib.loads(INV)
ok(not H.lint(_inv)[0], "invariante bem escrita passa no lint", H.lint(_inv))
for troca, achado, nome in (
        ("padrao = 'validarCupom\\('", "não é expressão regular",
         "padrão que não compila é recusado"),
        ('regra = "exigido"', "fora de proibido, exigido",
         "regra fora do vocabulário é recusada"),
        ('onde = ["src/servico.ts"]', "sai da raiz",
         "`onde` que sai da raiz é recusado"),
        ('requisitos = ["R-01"]\n\n[[invariante]]', "cita R-99",
         "invariante que cita requisito inexistente é recusada")):
    novo = {"padrao = 'validarCupom\\('": "padrao = 'validarCupom('",
            'regra = "exigido"': 'regra = "talvez"',
            'onde = ["src/servico.ts"]': 'onde = ["../outro/servico.ts"]',
            'requisitos = ["R-01"]\n\n[[invariante]]':
                'requisitos = ["R-99"]\n\n[[invariante]]'}[troca]
    _e = H.lint(tomllib.loads(INV.replace(troca, novo)))[0]
    ok(any(achado in e for e in _e), nome, _e)

ok([i["id"] for i in H.fatia(_inv, "seguranca").get("invariante", [])] == ["INV-01"]
   and "padrao" in H.fatia(_inv, "seguranca")["invariante"][0],
   "a segurança recebe só a invariante ligada a risco, com a regra inteira",
   H.fatia(_inv, "seguranca"))
ok(len(H.fatia(_inv, "dev").get("invariante", [])) == 3
   and "invariante" not in H.fatia(_inv, "negocio"),
   "o dev recebe todas; o negócio, nenhuma")
ok("## Invariantes" in H.render(_inv) and "nenhuma linha casa" in H.render(_inv),
   "o render mostra a regra em pt-BR")
_delta = tomllib.loads('formato = "kiwami-handoff/1"\ntipo = "sdd-sistema"\n'
                       'atividade = "H1"\nversao = 2\nbase = 1\n\n[[invariante]]\n'
                       'id = "INV-02"\nstatus = "removido"\n')
ok([i["id"] for i in H.juntar(_inv, _delta).get("invariante", [])] == ["INV-01", "INV-03"],
   "o delta remove invariante pelo id")
ok(H.glob_para_regex("**/X.java").match("X.java")
   and H.glob_para_regex("**/X.java").match("a/b/X.java")
   and not H.glob_para_regex("src/*.ts").match("src/a/b.ts"),
   "`**` atravessa pasta, casa na raiz; `*` não atravessa")

raiz = tmp / "codigo"
(raiz / "src" / "db").mkdir(parents=True)
(raiz / "node_modules" / "lib").mkdir(parents=True)
(raiz / "src" / "servico.ts").write_text("validarCupom(c);\naplicarCupom(c);\n",
                                         encoding="utf-8")
(raiz / "src" / "Tela.tsx").write_text("import { q } from '../db/q';\n"
                                       "aplicarCupom(c);\n", encoding="utf-8")
(raiz / "src" / "x.spec.ts").write_text("aplicarCupom(c);\n", encoding="utf-8")
(raiz / "node_modules" / "lib" / "z.ts").write_text("aplicarCupom(c);\n", encoding="utf-8")
_r = {i: (v, l) for i, v, l in H.conferir_invariantes(_inv, raiz)}
ok(not _r["INV-01"][0] and _r["INV-01"][1] == ["src/Tela.tsx:2: aplicarCupom(c);"],
   "`proibido` acha a linha fora do `exceto` — nem o serviço, nem o teste", _r["INV-01"])
ok(not _r["INV-02"][0] and "src/Tela.tsx:1" in _r["INV-02"][1][0],
   "\"A não importa B\" é `proibido` com o import", _r["INV-02"])
ok(_r["INV-03"][0], "`exigido` com a linha presente vale", _r["INV-03"])
_sem = tomllib.loads(INV.replace('onde = ["src/servico.ts"]', 'onde = ["src/servicos.ts"]'))
_r = {i: (v, l) for i, v, l in H.conferir_invariantes(_sem, raiz)}
ok(not _r["INV-03"][0] and "nenhum arquivo casa" in _r["INV-03"][1][0],
   "glob que não casa arquivo é vermelho, não verdade vazia", _r["INV-03"])

pinv = tmp / "inv.toml"
pinv.write_text(INV, encoding="utf-8")
c, o = rodar([HF, "invariantes", str(pinv), "--raiz", str(raiz)])
ok(c == 1 and "[QUEBROU] INV-01" in o and "src/Tela.tsx:2" in o
   and "quebrada(s): INV-01, INV-02" in o,
   "CLI `invariantes`: código 1 e o arquivo:linha de cada quebra", o)
(raiz / "src" / "Tela.tsx").write_text("import { s } from './servico';\n", encoding="utf-8")
c, o = rodar([HF, "invariantes", str(pinv), "--raiz", str(raiz)])
ok(c == 0 and "3 de 3" in o, "corrigido o código, código 0", o)
c, o = rodar([HF, "invariantes", str(cheio), "--raiz", str(raiz)])
ok(c == 0 and "nenhuma [[invariante]]" in o, "passagem sem invariante: nada a conferir", o)
pinv.write_text(INV.replace("padrao = 'validarCupom\\('", "padrao = 'validarCupom('"),
                encoding="utf-8")
c, o = rodar([HF, "invariantes", str(pinv), "--raiz", str(raiz)])
ok(c == 1 and "não é expressão regular" in o,
   "regra mal escrita não roda, e não roda não é verde", o)

# O portão no step 8: nasce da passagem, sem `[gates] invariantes`.
(proj / ".agents" / "config.toml").write_text(
    '[projeto]\nnome = "t"\n\n[handoff]\nformato = "estruturado"\n\n'
    '[gates]\nlint = "true"\n', encoding="utf-8")
rodar([FS, "iniciar", "H5", "--titulo", "t", "--trilha", "curta"])
rodar([FS, "avancar", "H5", "--step", "8", "--forcar", "--nota", "teste"])
(proj / "docs" / "H5-passagem.toml").write_text(
    INV.replace('atividade = "H1"', 'atividade = "H5"'), encoding="utf-8")
(proj / "src" / "servico.ts").write_text("validarCupom(c);\naplicarCupom(c);\n",
                                         encoding="utf-8")
(proj / "src" / "Tela.tsx").write_text("aplicarCupom(c);\n", encoding="utf-8")
rodar([FS, "artefato", "H5", "--tipo", "passagem", "--caminho", "docs/H5-passagem.toml"])
c, o = rodar([FS, "gates", "H5", "--listar"])
ok("[invariantes]" in o and o.index("[lint]") < o.index("[invariantes]"),
   "`gates --listar` mostra o portão da passagem, logo depois do lint", o)
c, o = rodar([FS, "gates", "H5", "--raiz", str(proj)])
ok(c == 1 and "VERMELHO em invariantes" in o and "src/Tela.tsx:1" in o,
   "`gates` roda as invariantes e o vermelho mostra o arquivo:linha", o)
c, o = rodar([FS, "avancar", "H5", "--nota", "teste", "--forcar"])
ok(c != 0 and "`invariantes` falhou" in o, "invariante quebrada segura o 8→9, mesmo com --forcar", o)
rodar([FS, "conferencia", "H5", "--ferramenta", "gate:invariantes", "--veredicto",
       "nao-coberta", "--detalhe", "não se aplica"])
c, o = rodar([FS, "avancar", "H5", "--nota", "teste", "--forcar"])
ok(c != 0 and "não se dispensa no step 8" in o,
   "e `nao-coberta` também segura: regra errada é delta ou `contradicao`", o)
(proj / "src" / "Tela.tsx").write_text("mostrar(total);\n", encoding="utf-8")
c, o = rodar([FS, "gates", "H5", "--so", "invariantes", "--raiz", str(proj)])
ok(c == 0 and "portões verdes" in o, "corrigido o código, o portão fica verde", o)
c, o = rodar([FS, "avancar", "H5", "--nota", "teste", "--forcar"])
ok("invariantes" not in o, "e deixa de segurar o 8→9", o)

# --------------------------------------------------------------------------
print("\nprefixos_casos (3.21.1): o projeto que numera o caso de outro jeito")
# --------------------------------------------------------------------------
# A SDD do projeto chama o critério de aceite de `SRC-NN`. Sem a chave, a prosa
# não tem nenhum CT/CA e o `cruzar` recusa toda passagem fiel a ela.
src = tmp / "projsrc"
(src / ".agents").mkdir(parents=True)
(src / "docs").mkdir()
(src / "src").mkdir()
cfg_src = src / ".agents" / "config.toml"
cfg_src.write_text('[projeto]\nnome = "t"\n\n[handoff]\nformato = "estruturado"\n',
                   encoding="utf-8")
prosa_src = src / "docs" / "H6-sdd-sistema.md"
prosa_src.write_text("# SDD\n\n| Critério | Texto |\n| --- | --- |\n| SRC-01 | total 90 |\n"
                     "| SRC-02 | cupom aparece |\n", encoding="utf-8")
pass_src = src / "docs" / "H6-passagem.toml"
pass_src.write_text(CHEIO.replace('atividade = "H1"', 'atividade = "H6"'), encoding="utf-8")
env_src = {**os.environ, "KIWAMI_AGENTS_DIR": str(src / ".agents"), "HOME": str(tmp / "home")}


def rodar_src(cmd):
    r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True,
                       cwd=str(src), env=env_src, encoding="utf-8", timeout=120)
    return r.returncode, r.stdout + r.stderr


c, o = rodar_src([HF, "cruzar", str(pass_src), "--prosa", str(prosa_src)])
ok(c == 1 and "CT-01 está na passagem e não está na prosa" in o,
   "sem a chave, a prosa em `SRC` não tem caso e o cruzar recusa", o)
cfg_src.write_text(cfg_src.read_text(encoding="utf-8").replace(
    'formato = "estruturado"\n', 'formato = "estruturado"\nprefixos_casos = ["SRC"]\n'),
    encoding="utf-8")
c, o = rodar_src([HF, "cruzar", str(pass_src), "--prosa", str(prosa_src)])
ok(c == 0 and "os mesmos 2 casos" in o, "com `prefixos_casos = [\"SRC\"]` os casos batem pelo número", o)
prosa_src.write_text(prosa_src.read_text(encoding="utf-8").replace("| SRC-02 | cupom aparece |\n", ""),
                     encoding="utf-8")
c, o = rodar_src([HF, "cruzar", str(pass_src), "--prosa", str(prosa_src)])
ok(c == 1 and "CT-02 está na passagem e não está na prosa" in o,
   "e a deriva continua pega: caso que falta na prosa é recusado", o)
prosa_src.write_text("# SDD\n\n| Critério | Texto |\n| --- | --- |\n| SRC-01 | total 90 |\n"
                     "| SRC-02 | cupom aparece |\n", encoding="utf-8")

import os as _os
_os.environ["KIWAMI_AGENTS_DIR"] = str(src / ".agents")
_antes = _os.getcwd()
_os.chdir(src)
try:
    cfg_src.write_text('[projeto]\nnome = "t"\n\n[handoff]\nprefixos_casos = ["src", "x y", 7, "SRC"]\n',
                       encoding="utf-8")
    ok(H.prefixos_do_projeto() == ["SRC", "SRC"],
       "só prefixo bem formado vale (maiúsculas e dígitos); o resto é ignorado", H.prefixos_do_projeto())
    cfg_src.write_text('[projeto]\nnome = "t"\n\n[handoff]\nprefixos_casos = "SRC"\n', encoding="utf-8")
    ok(H.prefixos_do_projeto() == ["SRC"], "uma string vale como lista de um", H.prefixos_do_projeto())
    cfg_src.write_text("[projeto\n", encoding="utf-8")
    ok(H.prefixos_do_projeto() == [], "config ilegível vale lista vazia, sem levantar")
finally:
    _os.chdir(_antes)

# O contrato do step 8: a passagem numera `CT-NN`, o teste do projeto cita `SRC-NN`.
cfg_src.write_text('[projeto]\nnome = "t"\n\n[handoff]\nformato = "estruturado"\n'
                   'prefixos_casos = ["SRC"]\n', encoding="utf-8")
(src / "src" / "x.spec.ts").write_text("it('SRC-01 total', ()=>{})\nit('SRC-02 cupom', ()=>{})\n",
                                       encoding="utf-8")
c, o = rodar_src([FS, "iniciar", "H6", "--titulo", "t", "--trilha", "curta"])
c, o = rodar_src([MX, "casos", "gerar", "--atividade", "H6", "--sdd", str(pass_src)])
c, o = rodar_src([MX, "conferir-testes", "--atividade", "H6", "--raiz", "."])
import re as _re
ok(_re.search(r"CT-01\s+passa=\S+\s+vermelho=\S+\s+src[\\/]x\.spec\.ts:1", o)
   and _re.search(r"CT-02\s+passa=\S+\s+vermelho=\S+\s+src[\\/]x\.spec\.ts:2", o),
   "o teste que cita `SRC-01` prova o `CT-01` do contrato, com arquivo e linha", o)
(src / "src" / "x.spec.ts").write_text("it('sem citar nada', ()=>{})\n", encoding="utf-8")
c, o = rodar_src([MX, "conferir-testes", "--atividade", "H6", "--raiz", "."])
ok(_re.search(r"CT-01\s+passa=\S+\s+vermelho=\S+\s+\u2014", o),
   "sem citar o caso, continua sem prova", o)

# E a prosa de `SRC` ganha contrato: antes não havia caso nenhum a contratar.
c, o = rodar_src([FS, "iniciar", "H7", "--titulo", "t", "--trilha", "curta"])
c, o = rodar_src([MX, "casos", "gerar", "--atividade", "H7", "--sdd", str(prosa_src)])
contr = src / ".agents" / "atividades" / "H7-casos.json"
d7 = json.loads(contr.read_text(encoding="utf-8")) if contr.is_file() else {}
ok([x["id"] for x in d7.get("casos", [])] == ["SRC-01", "SRC-02"],
   "`casos gerar` numa prosa em `SRC` contrata os dois casos", o)

# A saída do step 3 usa a chave: o `avancar` cruza a passagem com a prosa em `SRC`.
rodar_src([FS, "iniciar", "H8", "--titulo", "t", "--trilha", "sistema"])
rodar_src([FS, "avancar", "H8", "--step", "3", "--forcar", "--nota", "teste"])
prosa8 = src / "docs" / "H8-sdd-sistema.md"
prosa8.write_text(prosa_src.read_text(encoding="utf-8"), encoding="utf-8")
(src / "docs" / "H8-passagem.toml").write_text(
    CHEIO.replace('atividade = "H1"', 'atividade = "H8"'), encoding="utf-8")
rodar_src([FS, "artefato", "H8", "--tipo", "sdd-sistema", "--caminho", "docs/H8-sdd-sistema.md"])
rodar_src([FS, "artefato", "H8", "--tipo", "passagem", "--caminho", "docs/H8-passagem.toml"])
c, o = rodar_src([FS, "avancar", "H8", "--nota", "teste"])
ok("está na passagem e não está na prosa" not in o and "passagem estruturada" not in o.lower(),
   "o `avancar` que sai do 3 aceita a prosa em `SRC` com a chave declarada", o)
cfg_src.write_text('[projeto]\nnome = "t"\n\n[handoff]\nformato = "estruturado"\n', encoding="utf-8")
rodar_src([FS, "iniciar", "H9", "--titulo", "t", "--trilha", "sistema"])
rodar_src([FS, "avancar", "H9", "--step", "3", "--forcar", "--nota", "teste"])
(src / "docs" / "H9-sdd-sistema.md").write_text(prosa_src.read_text(encoding="utf-8"), encoding="utf-8")
(src / "docs" / "H9-passagem.toml").write_text(
    CHEIO.replace('atividade = "H1"', 'atividade = "H9"'), encoding="utf-8")
rodar_src([FS, "artefato", "H9", "--tipo", "sdd-sistema", "--caminho", "docs/H9-sdd-sistema.md"])
rodar_src([FS, "artefato", "H9", "--tipo", "passagem", "--caminho", "docs/H9-passagem.toml"])
c, o = rodar_src([FS, "avancar", "H9", "--nota", "teste"])
ok(c != 0 and "CT-01 está na passagem e não está na prosa" in o,
   "e sem a chave a mesma saída do 3 é recusada", o)

print()
if falhas:
    print(f"{falhas} FALHA(S)")
    sys.exit(1)
print("tudo passou")
