#!/usr/bin/env python3
"""O instalador do interfone, num HOME temporário: nunca encosta na máquina.

    python3 tools/interfone/test_smoke.py

Prova que o instalar.sh põe o programa, o comando e os três hooks no lugar, que
rodar duas vezes não duplica nada, que config e hooks de outra pessoa
sobrevivem, que settings ilegível não é reescrito, e que duas janelas
instaladas assim conversam de verdade: a janela reaberta volta ao registro,
dois ids com o mesmo prefixo não viram a mesma sessão, registro velho é
podado, e o `test_rede.py` passa simulando duas máquinas. Sem `node`, sai com 0 dizendo que não
testou: o interfone não roda sem ele.
"""
from __future__ import annotations

# Nenhum teste lê a camada da máquina de verdade: a pasta vem desta variável,
# e os subprocessos a herdam (ver `tools/flow-state/config.py`).
import os as _os, tempfile as _tempfile  # noqa: E401,E402
_os.environ["ELCAMARGO_CONFIG_DIR"] = _tempfile.mkdtemp(prefix="elcamargo-maquina-")
_os.environ.pop("ELCAMARGO_ORG_CONFIG", None)

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
INSTALAR = AQUI / "instalar.sh"
FALHAS: list[str] = []


def ok(cond: bool, nome: str, detalhe: str = "") -> None:
    print(f"  [{'ok' if cond else 'FALHA'}] {nome}")
    if not cond:
        FALHAS.append(nome)
        if detalhe:
            print(f"        {detalhe[:600]}")


def rodar(casa: Path, *args: str, entrada: str = "", cwd: Path | None = None,
          env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "HOME": str(casa), **(env_extra or {})}
    env.pop("INTERFONE_RAIZ", None)
    env.pop("INTERFONE_SESSAO", None)
    return subprocess.run(list(args), input=entrada, text=True, capture_output=True,
                          env=env, cwd=cwd)


def hooks_do_interfone(casa: Path) -> dict[str, list[str]]:
    dados = json.loads((casa / ".claude" / "settings.json").read_text(encoding="utf-8"))
    fora: dict[str, list[str]] = {}
    for evento, entradas in dados.get("hooks", {}).items():
        for e in entradas:
            for h in e.get("hooks", []):
                if "interfone" in h.get("command", ""):
                    fora.setdefault(evento, []).append(h["command"])
    return fora


def main() -> int:
    if not shutil.which("node"):
        print("  [pulado] sem node no PATH: o interfone não roda sem ele")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("instalação limpa")
        casa = tmp / "casa"
        casa.mkdir()
        r = rodar(casa, "bash", str(INSTALAR))
        ok(r.returncode == 0, "o instalador termina com 0", r.stdout + r.stderr)
        prog = casa / ".interfone" / "interfone.mjs"
        ok(prog.is_file() and prog.read_bytes() == (AQUI / "interfone.mjs").read_bytes(),
           "o programa é a cópia do pacote")
        cfg = json.loads((casa / ".interfone" / "config.json").read_text(encoding="utf-8"))
        ok(cfg == {"raiz": "~/.interfone/dados"}, "os dados vão para ~/.interfone/dados", str(cfg))
        lancador = casa / ".local" / "bin" / "interfone"
        ok(lancador.is_file() and os.access(lancador, os.X_OK), "o comando é executável")
        hooks = hooks_do_interfone(casa)
        ok(sorted(hooks) == ["SessionEnd", "SessionStart", "UserPromptSubmit"]
           and all(len(v) == 1 for v in hooks.values()),
           "um hook em cada um dos três eventos", str(hooks))

        print("de novo, por cima")
        r = rodar(casa, "bash", str(INSTALAR))
        ok(r.returncode == 0 and "já estavam" in r.stdout, "rodar de novo diz que já estavam",
           r.stdout + r.stderr)
        ok(all(len(v) == 1 for v in hooks_do_interfone(casa).values()), "e não duplica")
        ok(not list((casa / ".interfone").glob("*.anterior-*")),
           "programa igual não gera cópia .anterior")

        print("quem já usa: config, hooks e settings alheios")
        casa2 = tmp / "casa2"
        (casa2 / ".interfone").mkdir(parents=True)
        (casa2 / ".claude").mkdir()
        (casa2 / ".interfone" / "config.json").write_text('{"raiz": "/outro/lugar"}\n')
        (casa2 / ".interfone" / "interfone.mjs").write_text("// versão velha\n")
        (casa2 / ".claude" / "settings.json").write_text(json.dumps({
            "permissions": {"allow": ["Bash(ls:*)"]},
            "hooks": {
                "UserPromptSubmit": [{"hooks": [
                    {"type": "command", "command": "outro-hook.sh"},
                    {"type": "command", "command": '"$HOME/.local/bin/interfone" hook mensagem'},
                ]}],
            },
        }))
        r = rodar(casa2, "bash", str(INSTALAR))
        ok(r.returncode == 0, "instala por cima de quem já usa", r.stdout + r.stderr)
        ok(json.loads((casa2 / ".interfone" / "config.json").read_text())["raiz"] == "/outro/lugar",
           "config.json existente é mantido: as caixas continuam onde estavam")
        ok(len(list((casa2 / ".interfone").glob("interfone.mjs.anterior-*"))) == 1,
           "o programa antigo, diferente, vira .anterior")
        dados = json.loads((casa2 / ".claude" / "settings.json").read_text())
        ok(dados.get("permissions") == {"allow": ["Bash(ls:*)"]}, "as permissions sobrevivem")
        comandos = [h["command"] for e in dados["hooks"]["UserPromptSubmit"] for h in e["hooks"]]
        ok("outro-hook.sh" in comandos, "o hook de outra pessoa sobrevive", str(comandos))
        ok(sum("interfone" in c for c in comandos) == 1 and any(c.startswith("[ ! -x") for c in comandos),
           "o hook antigo do interfone é reapontado, e não duplicado", str(comandos))

        print("settings ilegível")
        casa3 = tmp / "casa3"
        (casa3 / ".claude").mkdir(parents=True)
        quebrado = '{"hooks": {'
        (casa3 / ".claude" / "settings.json").write_text(quebrado)
        r = rodar(casa3, "bash", str(INSTALAR))
        ok(r.returncode != 0 and "ilegível" in r.stderr, "recusa e diz por quê", r.stdout + r.stderr)
        ok((casa3 / ".claude" / "settings.json").read_text() == quebrado, "e não reescreve o arquivo")

        print("--sem-hooks e --dados")
        casa4 = tmp / "casa4"
        casa4.mkdir()
        equipe = tmp / "dados da equipe"
        r = rodar(casa4, "bash", str(INSTALAR), "--sem-hooks", "--dados", str(equipe))
        ok(r.returncode == 0 and not (casa4 / ".claude" / "settings.json").exists(),
           "--sem-hooks não cria o settings", r.stdout + r.stderr)
        ok(json.loads((casa4 / ".interfone" / "config.json").read_text())["raiz"] == str(equipe) and equipe.is_dir(),
           "--dados vai para o config.json, e a pasta é criada")

        print("o hook com o comando apagado")
        for evento, cmds in hooks_do_interfone(casa).items():
            r = rodar(tmp / "casa-sem-nada", "sh", "-c", cmds[0], entrada="{}")
            ok(r.returncode == 0 and not r.stderr, f"{evento}: sem o comando, cala com 0",
               f"{r.returncode} {r.stderr}")

        print("duas janelas conversando, pelo comando instalado")
        repo_a, repo_b = tmp / "repo-a", tmp / "repo-b"
        for repo in (repo_a, repo_b):
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        i = str(lancador)
        evento_b = json.dumps({"cwd": str(repo_b), "session_id": "b1", "source": "startup"})
        r = rodar(casa, "sh", "-c", hooks_do_interfone(casa)["SessionStart"][0],
                  entrada=evento_b, cwd=repo_b)
        ok(r.returncode == 0 and "PERGUNTE" in r.stdout,
           "janela nova: o hook manda perguntar se entra", r.stdout + r.stderr)
        r1 = rodar(casa, i, "entrar", "alfa", "--novo", "--sessao", "repo-a-a1", cwd=repo_a)
        r2 = rodar(casa, i, "entrar", "beta", "--novo", "--sessao", "repo-b-b1", cwd=repo_b)
        ok(r1.returncode == 0 and r2.returncode == 0 and (repo_a / ".interfone.json").is_file(),
           "entrar --novo cria o papel e grava o .interfone.json", r1.stdout + r1.stderr)
        r = rodar(casa, i, "ligar", "alfa", "beta", "--mao-dupla")
        ok(r.returncode == 0, "ligar alfa e beta", r.stdout + r.stderr)
        r = rodar(casa, i, "enviar", "alfa", "beta", "teste do instalador", "--sessao", "repo-a-a1",
                  entrada="corpo da mensagem\n")
        ok(r.returncode == 0 and "enviado" in r.stdout, "alfa envia para beta", r.stdout + r.stderr)
        evento_b = json.dumps({"cwd": str(repo_b), "session_id": "b1"})
        r = rodar(casa, "sh", "-c", hooks_do_interfone(casa)["UserPromptSubmit"][0],
                  entrada=evento_b, cwd=repo_b)
        ok(r.returncode == 0 and "teste do instalador" in r.stdout,
           "e o hook de mensagem entrega a caixa na janela de beta", r.stdout + r.stderr)
        ok((casa / ".interfone" / "dados" / "beta" / "inbox").is_dir(),
           "a mensagem mora em ~/.interfone/dados")

        print("janela reaberta volta ao registro (defeito de 25/11/2026)")
        dados_dir = casa / ".interfone" / "dados"
        h = hooks_do_interfone(casa)

        def hook(evento: str, sid: str, **extra: str) -> subprocess.CompletedProcess:
            return rodar(casa, "sh", "-c", h[evento][0],
                         entrada=json.dumps({"cwd": str(repo_b), "session_id": sid, **extra}), cwd=repo_b)

        def em_beta() -> list[str]:
            pasta = dados_dir / "_sessoes" / "beta"
            return sorted(json.loads(f.read_text())["sessao"] for f in pasta.glob("*.json")) if pasta.is_dir() else []

        hook("SessionEnd", "b1")
        ok("repo-b-b1" not in em_beta(), "o fim da janela dá baixa", str(em_beta()))
        r = hook("UserPromptSubmit", "b1")
        ok(r.returncode == 0 and "repo-b-b1" in em_beta(),
           "o primeiro prompt da janela reaberta a repõe no registro", str(em_beta()) + r.stderr)
        decisao = json.loads((dados_dir / "_decisoes" / "repo-b-b1.json").read_text())
        ok(decisao.get("id") == "b1", "a decisão antiga adota o id da janela", str(decisao))
        hook("SessionEnd", "b1")
        r = rodar(casa, i, "caixa", "beta", "--sessao", "repo-b-b1", cwd=repo_b)
        ok("AVISO" not in r.stdout and "repo-b-b1" in em_beta(),
           "a caixa também repõe quem entrou, sem aviso de não registrada", r.stdout)

        print("dois ids com o mesmo prefixo não viram a mesma sessão")
        r = hook("SessionStart", "b1ff")
        ok("--sessao repo-b-b1ff --id b1ff" in r.stdout,
           "a janela nova com prefixo repetido ganha quatro caracteres", r.stdout)
        r = rodar(casa, i, "entrar", "--sessao", "repo-b-b1ff", "--id", "b1ff", cwd=repo_b)
        ok(r.returncode == 0 and {"repo-b-b1", "repo-b-b1ff"} <= set(em_beta()),
           "as duas ficam no registro", r.stdout + r.stderr)
        hook("SessionEnd", "b1ff")
        ok("repo-b-b1" in em_beta() and "repo-b-b1ff" not in em_beta(),
           "o fim de uma não tira a outra", str(em_beta()))

        print("registro velho é podado")
        fantasma = dados_dir / "_sessoes" / "beta" / "fantasma.json"
        fantasma.write_text(json.dumps({"sessao": "fantasma", "papel": "beta", "visto_em": "2026-01-01T00:00:00.000Z",
                                        "desde": "2026-01-01T00:00:00.000Z"}))
        hook("UserPromptSubmit", "b1")
        ok("fantasma" not in em_beta() and "repo-b-b1" in em_beta() and not fantasma.exists(),
           "sem sinal há dias sai do registro (e o arquivo some); quem fala fica", str(em_beta()))

        print("a caixa é do papel, e não da janela (3.1.0)")

        def enviar(assunto: str, *extra: str) -> str:
            r = rodar(casa, i, "enviar", "alfa", "beta", assunto, "--sessao", "repo-a-a1", *extra,
                      entrada="corpo\n")
            return r.stdout.split("enviado: ")[1].split(" ")[0] if "enviado: " in r.stdout else r.stdout + r.stderr

        info = enviar("aviso informativo para o papel")
        pede = enviar("pergunta que pede resposta", "--requer-resposta")
        rodar(casa, i, "ler", "beta", info, "--sessao", "repo-b-b1")
        r = rodar(casa, i, "ler", "beta", pede, "--sessao", "repo-b-b1")
        ok("continua aberta" in r.stdout, "ler a que pede resposta avisa que ela segue aberta", r.stdout)
        rodar(casa, i, "entrar", "--sessao", "repo-b-c2", "--id", "c2", cwd=repo_b)
        r = hook("UserPromptSubmit", "c2")
        ok("aviso informativo" not in r.stdout and "pergunta que pede" in r.stdout,
           "janela nova não herda a informativa que a irmã leu, mas vê a pergunta em aberto", r.stdout)
        r = rodar(casa, i, "enviar", "beta", "alfa", "a resposta da pergunta", "--sessao", "repo-b-b1",
                  "--responde-a", pede, entrada="resposta\n")
        ok("dada por tratada" in r.stdout, "responder dá a pergunta por tratada", r.stdout + r.stderr)
        r = hook("UserPromptSubmit", "c2")
        ok("pergunta que pede" not in r.stdout, "e ela sai da caixa da janela irmã", r.stdout)
        r = rodar(casa, i, "status", pede)
        ok("TRATADA pelo papel: respondeu por repo-b-b1" in r.stdout, "o status diz quem tratou e como", r.stdout)
        outra = enviar("outra pergunta, tratada por fora", "--requer-resposta")
        r = rodar(casa, i, "feito", "beta", outra, "--sessao", "repo-b-c2")
        ok("tratada" in r.stdout and outra not in rodar(casa, i, "caixa", "beta", "--sessao", "repo-b-b1").stdout,
           "feito trata para o papel inteiro", r.stdout + r.stderr)

        print("a caixa antiga não volta inteira como novidade")
        shutil.rmtree(dados_dir / "beta" / "feitas")
        r = rodar(casa, i, "caixa", "beta", "--sessao", "repo-b-c2")
        ok("aviso informativo" not in r.stdout and "pergunta que pede" not in r.stdout
           and "outra pergunta" in r.stdout,
           "sem feitas/, o histórico reconstrói: lida e respondida saem; feito por fora sem rastro volta",
           r.stdout)
        rodar(casa, i, "feito", "beta", outra, "--sessao", "repo-b-c2")

        print("vencida vira uma linha, uma vez")
        velha = "2026-01-02T10-00-00-000Z-alfa-repo-a-a1"
        (dados_dir / "beta" / "inbox" / f"{velha}.md").write_text(
            f"---\nid: {velha}\nde: alfa\nde_sessao: repo-a-a1\npara: beta\nassunto: assunto de janeiro\n"
            "data: 2026-01-02T10:00:00.000Z\nprioridade: normal\nrequer_resposta: sim\n---\n\nvelha\n")
        r = hook("UserPromptSubmit", "c2")
        ok("assunto de janeiro" not in r.stdout and "1 vencida" in r.stdout,
           "a vencida não é listada: vira contagem", r.stdout)
        r = hook("UserPromptSubmit", "c2")
        ok("vencida" not in r.stdout, "e no prompt seguinte ela não volta a ser anunciada", r.stdout)
        r = rodar(casa, i, "caixa", "beta", "--todas", "--sessao", "repo-b-c2")
        ok("assunto de janeiro" in r.stdout and "[vencida" in r.stdout, "caixa --todas ainda a mostra", r.stdout)

        print("subagente não é a janela (defeito de 01/12/2026)")
        anunciadas = dados_dir / "beta" / "anunciadas" / "repo-b-c2.json"
        antes = anunciadas.read_text() if anunciadas.exists() else ""
        enviar("chegou enquanto o subagente compactava")
        r = hook("SessionStart", "c2", agent_id="a8d1", agent_type="general-purpose", source="compact")
        ok(r.returncode == 0 and r.stdout.strip() == "",
           "a compactação de um subagente não recebe a caixa", r.stdout + r.stderr)
        r = hook("SessionStart", "c2", source="compact",
                 transcript_path=str(casa / "proj" / "c2" / "subagents" / "agent-x.jsonl"))
        ok(r.stdout.strip() == "", "nem quando só o transcript diz que é subagente", r.stdout)
        ok((anunciadas.read_text() if anunciadas.exists() else "") == antes,
           "e nada fica marcado como anunciado", anunciadas.read_text() if anunciadas.exists() else "")
        hook("SessionEnd", "c2", agent_id="a8d1")
        ok("repo-b-c2" in em_beta(), "o fim de um subagente não dá baixa da janela", str(em_beta()))
        r = hook("UserPromptSubmit", "c2")
        ok("nova(s)" in r.stdout and "chegou enquanto o subagente compactava" in r.stdout,
           "o prompt seguinte da janela traz o aviso completo, com o assunto", r.stdout)

        print("esperar só termina com mensagem")
        env_e = {**os.environ, "HOME": str(casa)}
        env_e.pop("INTERFONE_RAIZ", None)
        env_e.pop("INTERFONE_SESSAO", None)

        def esperar(*extra: str) -> subprocess.Popen:
            return subprocess.Popen([i, "esperar", "--sessao", "repo-b-c2", "--intervalo", "5", *extra],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env_e)

        p = esperar()
        time.sleep(1.5)
        ok(p.poll() is None, "com a caixa sem novidade, ele continua esperando (não acorda à toa)")
        enviar("chegou durante a espera")
        try:
            out, _ = p.communicate(timeout=12)
        except subprocess.TimeoutExpired:
            p.kill()
            out = "(não terminou)"
        ok(p.returncode == 0 and "chegou durante a espera" in out, "e termina quando a mensagem chega", out)
        r = hook("UserPromptSubmit", "c2")
        ok("chegou durante a espera" not in r.stdout or "ja listada" in r.stdout,
           "o hook seguinte não reanuncia o que o esperar entregou", r.stdout)

        pergunta = rodar(casa, i, "enviar", "beta", "alfa", "beta pergunta a alfa", "--sessao", "repo-b-c2",
                         "--requer-resposta", entrada="?\n")
        ok("interfone esperar --sessao repo-b-c2 --responde-a" in pergunta.stdout,
           "quem pede resposta recebe a receita do esperar", pergunta.stdout)
        pid = pergunta.stdout.split("enviado: ")[1].split(" ")[0]
        p = esperar("--responde-a", pid)
        enviar("isto não é a resposta")
        time.sleep(1.5)
        ok(p.poll() is None, "com --responde-a, outra mensagem não acorda")
        rodar(casa, i, "enviar", "alfa", "beta", "esta é a resposta", "--sessao", "repo-a-a1",
              "--responde-a", pid, entrada="!\n")
        try:
            out, _ = p.communicate(timeout=12)
        except subprocess.TimeoutExpired:
            p.kill()
            out = "(não terminou)"
        ok(p.returncode == 0 and "esta é a resposta" in out and "isto não é" not in out,
           "e a resposta acorda", out)

        p = esperar()
        time.sleep(1)
        hook("SessionEnd", "c2")
        try:
            out, _ = p.communicate(timeout=12)
        except subprocess.TimeoutExpired:
            p.kill()
            out = "(não terminou)"
        ok(p.returncode == 0 and "saiu do registro" in out and "repo-b-c2" not in em_beta(),
           "janela fechada encerra o esperar, sem repô-la no registro", out + str(em_beta()))

        print("plantão: um por janela, e só acorda pelo que pede ação (3.5.0)")
        env_p = {**env_e, "INTERFONE_MAQUINA": "maq-teste"}
        esperas = dados_dir / "_esperas"

        def plantao(sessao: str = "repo-b-c2") -> subprocess.Popen:
            return subprocess.Popen([i, "esperar", "--plantao", "--sessao", sessao, "--intervalo", "5"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env_p)

        def terminou(p: subprocess.Popen) -> str:
            try:
                return p.communicate(timeout=12)[0]
            except subprocess.TimeoutExpired:
                p.kill()
                return "(não terminou)"

        r = hook("SessionStart", "c2", source="resume")
        ok("esperar --plantao --sessao repo-b-c2" in r.stdout and "repo-b-c2" in em_beta(),
           "janela que entrou, sem plantão: o início traz a receita", r.stdout)
        r1 = hook("UserPromptSubmit", "c2")
        r = hook("UserPromptSubmit", "c2")
        ok("--plantao" in r1.stdout and "--plantao" not in r.stdout and (esperas / "repo-b-c2.lembrado").is_file(),
           "no prompt, o lembrete sai uma vez só por sessão", r1.stdout + "\n---\n" + r.stdout)

        p = plantao()
        time.sleep(1.5)
        ok(p.poll() is None and (esperas / "repo-b-c2.json").is_file(), "o plantão fica de pé e marca o posto")
        r = rodar(casa, i, "esperar", "--plantao", "--sessao", "repo-b-c2", "--intervalo", "5")
        ok(r.returncode == 0 and "ja esta de plantao" in r.stdout, "um segundo plantão da mesma janela é recusado",
           r.stdout + r.stderr)
        r = hook("SessionStart", "c2", source="compact")
        ok("--plantao" not in r.stdout, "com plantão vivo, o início não repete a receita", r.stdout)
        enviar("informativo durante o plantao")
        time.sleep(2)
        ok(p.poll() is None, "mensagem informativa não acorda o plantão")
        enviar("pergunta durante o plantao", "--requer-resposta")
        out = terminou(p)
        ok(p.returncode == 0 and "pergunta durante o plantao" in out and "PEDE RESPOSTA" in out
           and "informativo durante" not in out and "esperar --plantao --sessao repo-b-c2" in out,
           "a pergunta acorda, sem a informativa, e com a receita para rearmar", out)
        ok(not (esperas / "repo-b-c2.json").exists(), "ao acordar, o plantão solta o posto")

        p = plantao()
        time.sleep(1.5)
        enviar("urgencia durante o plantao", "--urgente")
        out = terminou(p)
        ok("urgencia durante o plantao" in out and "URGENTE" in out, "a urgência acorda", out)

        p = subprocess.Popen([i, "esperar", "--plantao", "--sessao", "repo-b-c2", "--intervalo", "5"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             env={**env_p, "INTERFONE_PLANTAO_ACORDA": "tudo"})
        time.sleep(1.5)
        enviar("informativo com plantao_acorda tudo")
        out = terminou(p)
        ok("informativo com plantao_acorda tudo" in out, "com plantao_acorda=tudo, a informativa acorda", out)

        p = plantao()
        time.sleep(1.5)
        r = rodar(casa, i, "enviar", "beta", "alfa", "c2 pergunta a alfa no plantao", "--sessao", "repo-b-c2",
                  "--requer-resposta", entrada="?\n")
        ok("ja acorda com a resposta" in r.stdout and "--responde-a" not in r.stdout,
           "quem pergunta de plantão não recebe receita de outro esperar", r.stdout)
        pid_c2 = r.stdout.split("enviado: ")[1].split(" ")[0]
        rodar(casa, i, "enviar", "alfa", "beta", "resposta informativa a c2", "--sessao", "repo-a-a1",
              "--responde-a", pid_c2, entrada="!\n")
        out = terminou(p)
        ok("resposta informativa a c2" in out and "RESPONDE A VOCE" in out,
           "a resposta a uma pergunta desta janela acorda, mesmo sem pedir resposta", out)
        r = rodar(casa, i, "enviar", "alfa", "beta", "alfa pergunta e beta nao tem plantao", "--sessao", "repo-a-a1",
                  "--requer-resposta", entrada="?\n")
        ok("esperar --plantao --sessao repo-a-a1" in r.stdout, "sem plantão, quem pergunta recebe a receita dele",
           r.stdout)

        print("plantão: duas janelas do mesmo papel não acordam as duas")
        rodar(casa, i, "caixa", "beta", "--sessao", "repo-b-b1")
        p1 = plantao("repo-b-b1")
        time.sleep(1.2)
        p2 = plantao("repo-b-c2")
        time.sleep(1.5)
        enviar("pergunta ao papel com dois plantoes", "--requer-resposta")
        out1 = terminou(p1)
        time.sleep(3)
        ok("pergunta ao papel com dois plantoes" in out1, "o plantão mais antigo acorda", out1)
        ok(p2.poll() is None, "o mais novo continua de plantão")
        p2.terminate()
        out2 = terminou(p2)
        ok(not (esperas / "repo-b-c2.json").exists(), "encerrado por sinal, o plantão solta o posto")
        ok("encerrado por SIGTERM" in out2 and "esperar --plantao --sessao repo-b-c2" in out2,
           "e diz que morreu por sinal, com a receita para rearmar (3.5.1)", out2)
        p = esperar()
        time.sleep(1.5)
        p.send_signal(signal.SIGHUP)
        out = terminou(p)
        ok("encerrado por SIGHUP" in out and "rearme" in out, "o esperar comum também não morre calado", out)

        print("plantão: posto de processo morto é tomado")
        morto = subprocess.Popen(["true"])
        morto.wait()
        (esperas / "repo-b-c2.json").write_text(json.dumps({
            "sessao": "repo-b-c2", "papel": "beta", "pid": morto.pid, "maquina": "maq-teste",
            "desde": "2026-12-01T00:00:00.000Z", "visto_em": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}))
        p = plantao()
        time.sleep(1.5)
        ok(p.poll() is None and json.loads((esperas / "repo-b-c2.json").read_text())["pid"] == p.pid,
           "pid morto na mesma máquina não segura o posto")
        p.terminate()
        p.wait(timeout=5)

        print("um escritor por arquivo: pasta em rede, varias maquinas (3.2.0)")

        def em_paralelo(cmds: list[list[str]]) -> list[subprocess.CompletedProcess]:
            ps = [subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env_e)
                  for c in cmds]
            return [subprocess.CompletedProcess(c, p.wait(), *p.communicate()) for c, p in zip(cmds, ps)]

        nomes = [f"paralela-{n:02d}" for n in range(12)]
        em_paralelo([[i, "registrar", "beta", n] for n in nomes])
        ok(set(nomes) <= set(em_beta()),
           "doze janelas registrando no mesmo instante: nenhuma some", str(sorted(set(nomes) - set(em_beta()))))
        for n in nomes:
            rodar(casa, i, "sair", "--sessao", n)
        ok(not set(nomes) & set(em_beta()), "e cada uma dá a própria baixa", str(em_beta()))

        rs = em_paralelo([[i, "travar", "beta", "branch/disputada", "ate a entrega do step 9", "--sessao", f"t{n}"]
                          for n in range(8)])
        donos = [r for r in rs if r.returncode == 0]
        ok(len(donos) == 1 and all("ja esta travado" in r.stderr for r in rs if r.returncode),
           "oito travando o mesmo recurso no mesmo instante: exatamente uma ganha",
           "\n".join(r.stdout + r.stderr for r in rs))
        dona = donos[0].stdout.split("por ")[1].strip() if donos else "?"
        r = rodar(casa, i, "travar", "beta", "branch/disputada", "renovo o motivo da minha trava", "--sessao", dona)
        ok(r.returncode == 0, "a dona renova a própria trava", r.stdout + r.stderr)
        r = rodar(casa, i, "travas")
        ok(r.stdout.count("branch/disputada") == 1 and "renovo o motivo" in r.stdout,
           "a trava com barra no nome aparece uma vez, com o motivo novo", r.stdout)
        r = rodar(casa, i, "destravar", "branch/disputada", "--sessao", "intrusa")
        ok(r.returncode != 0 and "nao sua" in r.stderr, "quem não é dona não solta", r.stderr)
        r = rodar(casa, i, "destravar", "branch/disputada", "--sessao", dona)
        ok(r.returncode == 0 and "nenhuma trava" in rodar(casa, i, "travas").stdout, "a dona solta", r.stdout + r.stderr)

        inbox = dados_dir / "beta" / "inbox"
        (inbox / ".meia-mensagem.md.outra-maquina-1-abc.tmp").write_text("---\nid: pela metade")
        r = rodar(casa, i, "caixa", "beta", "--todas", "--sessao", "repo-b-b1")
        ok("pela metade" not in r.stdout and "meia-mensagem" not in r.stdout,
           "o temporário de uma mensagem sendo escrita não aparece na caixa", r.stdout)
        ok(not [f for f in inbox.iterdir() if f.name.endswith(".tmp") and "outra-maquina" not in f.name],
           "e o envio não deixa temporário para trás", str(list(inbox.iterdir())))

        porta = dados_dir / ".trava-topologia"
        porta.mkdir()
        velho = time.time() - 120
        os.utime(porta, (velho, velho))
        r = rodar(casa, i, "ligar", "beta", "alfa")
        ok(r.returncode == 0 and "retomada" in r.stderr, "porta vazada da topologia é retomada pela idade", r.stderr)
        porta.mkdir()
        r = rodar(casa, i, "ligar", "beta", "alfa")
        ok(r.returncode != 0 and porta.exists(), "e porta recém-criada é respeitada", r.stdout + r.stderr)
        porta.rmdir()

        print("os JSON únicos da 3.1.0 migram sozinhos")
        (dados_dir / "sessoes.json").write_text(json.dumps({"papeis": {"beta": [
            {"sessao": "da-versao-antiga", "visto_em": "2099-01-01T00:00:00.000Z", "desde": "2026-11-01T00:00:00.000Z"},
            {"sessao": "repo-b-b1", "visto_em": "2026-11-01T00:00:00.000Z", "desde": "2026-11-01T00:00:00.000Z"}]}}))
        (dados_dir / "decisoes.json").write_text(json.dumps({"antiga-janela": {"estado": "recusou", "em": "x"},
                                                            "repo-b-b1": {"estado": "recusou", "em": "x"}}))
        (dados_dir / "travas.json").write_text(json.dumps({"travas": [
            {"recurso": "doc/antigo", "papel": "beta", "sessao": "da-versao-antiga",
             "motivo": "trava de antes da migracao", "desde": "2026-11-01T00:00:00.000Z"}]}))
        r = rodar(casa, i, "travas")
        ok("doc/antigo" in r.stdout, "a trava antiga continua valendo", r.stdout + r.stderr)
        ok("da-versao-antiga" in em_beta(), "a sessão antiga entra no registro novo", str(em_beta()))
        ok(json.loads((dados_dir / "_decisoes" / "antiga-janela.json").read_text())["estado"] == "recusou",
           "a decisão antiga vira arquivo próprio")
        ok(json.loads((dados_dir / "_decisoes" / "repo-b-b1.json").read_text())["estado"] == "entrou",
           "o que já existe no formato novo ganha do antigo")
        ok(not (dados_dir / "sessoes.json").exists() and (dados_dir / "sessoes.json.migrado-3.2.0").exists()
           and (dados_dir / "travas.json.migrado-3.2.0").exists(),
           "o original fica guardado como .migrado-3.2.0", str(sorted(x.name for x in dados_dir.iterdir())))

    print("o teste de rede, simulando duas maquinas nesta (test_rede.py --simular)")
    env_r = {**os.environ}
    env_r.pop("INTERFONE_RAIZ", None)
    env_r.pop("INTERFONE_SESSAO", None)
    r = subprocess.run([sys.executable, str(AQUI / "test_rede.py"), "--simular"], text=True,
                       capture_output=True, env=env_r, timeout=900)
    ok(r.returncode == 0 and "tudo ok" in r.stdout, "as duas maquinas simuladas passam em todas as fases",
       "\n".join(l for l in r.stdout.splitlines() if "FALHA" in l or "ABORTOU" in l) or r.stdout[-600:] + r.stderr[-300:])

    print()
    if FALHAS:
        print(f"{len(FALHAS)} FALHA(S): " + "; ".join(FALHAS))
        return 1
    print("tudo ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
