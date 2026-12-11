#!/usr/bin/env python3
"""O interfone numa pasta em rede, com duas (ou mais) maquinas ao mesmo tempo.

    # em cada maquina, ao mesmo tempo, apontando para a MESMA pasta compartilhada:
    python3 tools/interfone/test_rede.py --pasta /Volumes/compartilhado/interfone-teste --maquina A
    python3 tools/interfone/test_rede.py --pasta /Volumes/compartilhado/interfone-teste --maquina B

    # numa maquina so', simulando duas (prova o proprio teste, nao a rede):
    python3 tools/interfone/test_rede.py --simular

O `test_smoke.py` prova as garantias da 3.2.0 com varios processos numa maquina
so'. O que ele nao alcanca e' o que so' a rede faz: o relogio de cada maquina, o
servidor que recusa renomear arquivo aberto por outro cliente, a listagem de
pasta guardada em cache, o aviso de mudanca que nunca chega. Este teste poe as
maquinas para disputar as mesmas coisas, no mesmo instante, na mesma pasta:

  1. registro: cada maquina registra 15 janelas no mesmo papel; nenhuma some;
  2. travas: 6 recursos, 4 sessoes de cada maquina disputando cada um; exatamente
     uma vencedora por recurso, intrusa nao destrava, dona destrava;
  3. mensagens: cada maquina manda 12 mensagens grandes para a outra enquanto a
     outra varre a caixa sem parar; nenhuma leitura pega mensagem pela metade, o
     `esperar` acorda, nada fica de temporario;
  4. grupo: mensagem lida numa maquina sai da caixa do papel na outra;
  5. topologia: as maquinas ligam papeis ao mesmo tempo; nenhuma aresta se perde;
  6. sair: cada maquina da' baixa nas suas, e o registro fica vazio.

As maquinas se encontram por arquivos em `<pasta>/<rodada>/sync/`. Nada encosta no
canal de verdade: os dados vao para `<pasta>/<rodada>/canal/`, o HOME de cada
processo e' temporario, e o programa e' o `interfone.mjs` ao lado deste arquivo.
Para repetir, use outra `--rodada` nas duas maquinas — nada e' apagado.

A primeira maquina da lista (`--maquinas`, padrao A,B) monta o canal e escreve o
`RELATORIO.md`. Sai com 0 se tudo passou nesta maquina.
"""
from __future__ import annotations

# Nenhum teste lê a camada da máquina de verdade: a pasta vem desta variável,
# e os subprocessos a herdam (ver `tools/flow-state/config.py`).
import os as _os, tempfile as _tempfile  # noqa: E401,E402
_os.environ["ELCAMARGO_CONFIG_DIR"] = _tempfile.mkdtemp(prefix="elcamargo-maquina-")
_os.environ.pop("ELCAMARGO_ORG_CONFIG", None)

import argparse
import base64
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROG = AQUI / "interfone.mjs"
MARCA = ".teste-rede-interfone"

N_REGISTRO = 15
N_RECURSOS = 6
N_DISPUTA = 4
N_MENSAGENS = 12
N_LIGAR = 8
TAMANHO_CORPO = 96 * 1024


class Abortou(Exception):
    pass


class Teste:
    def __init__(self, a: argparse.Namespace) -> None:
        self.eu = a.maquina
        self.todas = a.maquinas
        self.lider = self.todas[0]
        self.base = Path(a.pasta) / a.rodada
        self.canal = self.base / "canal"
        self.sync = self.base / "sync"
        self.espera_ola = a.espera * 60
        self.checks: list[dict] = []
        self.notas: list[str] = []
        self.casa = Path(tempfile.mkdtemp(prefix="interfone-rede-casa-"))
        self.env = {**os.environ, "HOME": str(self.casa), "INTERFONE_RAIZ": str(self.canal)}
        self.env.pop("INTERFONE_SESSAO", None)
        self.maquina_interfone = (os.environ.get("INTERFONE_MAQUINA") or socket.gethostname() or "maquina").split(".")[0]
        self.maquina_interfone = re.sub(r"[^\w-]", "-", self.maquina_interfone)
        self.p = f"maq-{self.eu.lower()}"
        self.dono = f"{self.eu}-dono"
        self.sessoes = [f"{self.eu}-s{k:02d}" for k in range(N_REGISTRO)]

    # ── utilidades ────────────────────────────────────────────────────────────

    def ok(self, cond: bool, nome: str, detalhe: str = "") -> bool:
        print(f"  [{'ok' if cond else 'FALHA'}] {nome}", flush=True)
        if not cond and detalhe:
            print(f"        {detalhe[:800]}", flush=True)
        self.checks.append({"nome": nome, "ok": bool(cond), "detalhe": "" if cond else detalhe[:2000]})
        return cond

    def nota(self, texto: str) -> None:
        print(f"  [nota] {texto}", flush=True)
        self.notas.append(texto)

    def cmd(self, *args: str, sessao: str | None = None) -> list[str]:
        return ["node", str(PROG), *args, *(["--sessao", sessao] if sessao else [])]

    def rodar(self, *args: str, sessao: str | None = None, entrada: str = "",
              timeout: float = 120) -> subprocess.CompletedProcess:
        return subprocess.run(self.cmd(*args, sessao=sessao), input=entrada, text=True,
                              capture_output=True, env=self.env, timeout=timeout)

    def paralelo(self, tarefas: list[tuple[list[str], str]]) -> list[subprocess.CompletedProcess]:
        """Dispara todos de uma vez e so' depois espera: e' a disputa que interessa."""
        ps = [(c, entrada, subprocess.Popen(c, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True, env=self.env))
              for c, entrada in tarefas]
        fora = []
        for c, entrada, p in ps:
            out, err = p.communicate(entrada, timeout=300)
            fora.append(subprocess.CompletedProcess(c, p.returncode, out, err))
        return fora

    @staticmethod
    def gravar(caminho: Path, valor) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temp = caminho.parent / f".{caminho.name}.{os.getpid()}.tmp"
        temp.write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temp, caminho)

    @staticmethod
    def jsons(pasta: Path) -> list[dict]:
        fora = []
        if not pasta.is_dir():
            return fora
        for f in sorted(pasta.iterdir()):
            if f.name.endswith(".json") and not f.name.startswith("."):
                try:
                    fora.append(json.loads(f.read_text(encoding="utf-8")))
                except (OSError, ValueError):
                    pass
        return fora

    def barreira(self, nome: str, prazo: float = 300) -> float:
        """Grava que chegou e espera todas as maquinas. Devolve quanto esperou."""
        inicio = time.time()
        self.gravar(self.sync / nome / f"{self.eu}.json", {"em": inicio, "maquina": self.maquina_interfone})
        pasta = self.sync / nome
        while True:
            abortos = self.sync / "_abortou"
            if abortos.is_dir():
                quem = [f.stem for f in abortos.iterdir() if f.suffix == ".json"]
                if quem:
                    raise Abortou(f"a maquina {', '.join(quem)} abortou (ver {abortos})")
            chegaram = {f.stem for f in pasta.iterdir() if f.suffix == ".json" and not f.name.startswith(".")}
            if set(self.todas) <= chegaram:
                return time.time() - inicio
            if time.time() - inicio > prazo:
                faltam = sorted(set(self.todas) - chegaram)
                raise TimeoutError(f"barreira '{nome}': {', '.join(faltam)} nao chegou em {int(prazo)}s")
            time.sleep(0.25)

    def relogio(self) -> float:
        """Quanto o relogio do DISCO esta a frente deste (segundos). Mediana de 5."""
        amostras = []
        for i in range(5):
            sonda = self.canal / f".relogio-teste-{self.eu}-{os.getpid()}-{i}"
            antes = time.time()
            sonda.write_text("")
            mtime = sonda.stat().st_mtime
            depois = time.time()
            sonda.unlink()
            amostras.append(mtime - (antes + depois) / 2)
        return statistics.median(amostras)

    def montagem(self) -> str:
        """O tipo do sistema de arquivos da pasta (smbfs, nfs, apfs...), quando o `mount` diz."""
        try:
            alvo = os.path.realpath(self.base)
            saida = subprocess.run(["mount"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return "desconhecido"
        melhor, tipo = "", "desconhecido"
        for linha in saida.splitlines():
            m = re.match(r"^(.+?) on (.+?) \((\w+)", linha) or re.match(r"^(.+?) on (.+?) type (\w+)", linha)
            if m and (alvo == m.group(2) or alvo.startswith(m.group(2).rstrip("/") + "/")) and len(m.group(2)) > len(melhor):
                melhor, tipo = m.group(2), f"{m.group(3)} em {m.group(2)} ({m.group(1)})"
        return tipo

    # ── as fases ──────────────────────────────────────────────────────────────

    def ola(self) -> None:
        print(f"maquina {self.eu}: esperando {', '.join(m for m in self.todas if m != self.eu)} "
              f"(ate {int(self.espera_ola / 60)} min) em {self.base}", flush=True)
        self.base.mkdir(parents=True, exist_ok=True)
        self.canal.mkdir(parents=True, exist_ok=True)
        info = {
            "maquina": self.eu, "hostname": socket.gethostname(), "nome_no_interfone": self.maquina_interfone,
            "sistema": f"{platform.system()} {platform.release()}", "node": subprocess.run(
                ["node", "--version"], capture_output=True, text=True).stdout.strip(),
            "interfone_sha256": hashlib.sha256(PROG.read_bytes()).hexdigest(),
            "versao": (AQUI.parent.parent / "VERSION").read_text().strip() if (AQUI.parent.parent / "VERSION").is_file() else "?",
            "montagem": self.montagem(), "disco_a_frente_s": round(self.relogio(), 3), "hora_local": time.time(),
        }
        self.info = info
        self.gravar(self.sync / "_info" / f"{self.eu}.json", info)
        self.barreira("ola", self.espera_ola)
        print("fase 0: as maquinas se acharam", flush=True)
        infos = {i["maquina"]: i for i in self.jsons(self.sync / "_info")}
        self.ok(len({i["interfone_sha256"] for i in infos.values()}) == 1,
                "todas as maquinas rodam o mesmo interfone.mjs",
                json.dumps({m: i["interfone_sha256"][:12] for m, i in infos.items()}))
        nomes = [i["nome_no_interfone"] for i in infos.values()]
        if len(set(nomes)) < len(nomes):
            self.nota(f"duas maquinas com o mesmo nome no interfone ({nomes}): o registro nao distingue quem escreveu. "
                      f"Rode com INTERFONE_MAQUINA=<nome> diferente em cada uma.")
        offs = {m: i["disco_a_frente_s"] for m, i in infos.items()}
        self.nota(f"relogio do disco menos o local, por maquina: {offs} "
                  f"(diferenca entre maquinas ~ {round(max(offs.values()) - min(offs.values()), 3)} s)")
        self.nota(f"montagem nesta maquina: {info['montagem']}")

        if self.eu == self.lider:
            papeis = {"comum": {}, **{f"maq-{m.lower()}": {} for m in self.todas},
                      **{f"extra-{m.lower()}-{k}": {} for m in self.todas for k in range(N_LIGAR)}}
            fixos = ["comum", *[f"maq-{m.lower()}" for m in self.todas]]
            arestas = [[x, y] for x in fixos for y in fixos if x != y]
            self.gravar(self.canal / "topologia.json", {"papeis": papeis, "arestas": arestas})
            (self.base / MARCA).write_text("canal de teste do test_rede.py; pode ir para o lixo\n")
        self.barreira("montado")

    def registro(self) -> None:
        print("fase 1: registro concorrente", flush=True)
        self.barreira("registro-ja")
        rs = self.paralelo([(self.cmd("registrar", "comum", s), "") for s in self.sessoes]
                           + [(self.cmd("registrar", self.p, self.dono), "")])
        self.ok(all(r.returncode == 0 for r in rs), f"{len(rs)} registros desta maquina terminam com 0",
                "\n".join(r.stderr for r in rs if r.returncode))
        self.barreira("registrado")
        lista = self.jsons(self.canal / "_sessoes" / "comum")
        vistos = {d.get("sessao") for d in lista}
        esperados = {f"{m}-s{k:02d}" for m in self.todas for k in range(N_REGISTRO)}
        self.ok(esperados <= vistos, f"os {len(esperados)} registros de todas as maquinas estao la' (nenhum perdido)",
                f"faltam: {sorted(esperados - vistos)}")
        minhas = [d for d in lista if d.get("sessao") in self.sessoes]
        self.ok(all(d.get("maquina") == self.maquina_interfone for d in minhas),
                "cada registro diz de que maquina veio", str({d.get('maquina') for d in minhas}))
        r = self.rodar("quem", "comum")
        self.ok(r.returncode == 0 and all(s in r.stdout for s in esperados),
                "`quem comum` lista todas, lendo arquivos escritos pela outra maquina", r.stderr or r.stdout[-400:])

    def travas(self) -> None:
        print("fase 2: travas disputadas entre maquinas", flush=True)
        self.barreira("travas-ja")
        tarefas = [(j, k) for j in range(N_RECURSOS) for k in range(N_DISPUTA)]
        rs = self.paralelo([(self.cmd("travar", "comum", f"disputa/r{j}", "teste de rede: disputa entre maquinas",
                                      sessao=self.sessoes[k]), "") for j, k in tarefas])
        meu = {"venceu": {}, "perdeu": []}
        for (j, k), r in zip(tarefas, rs):
            if r.returncode == 0:
                meu["venceu"].setdefault(f"disputa/r{j}", []).append(self.sessoes[k])
            else:
                meu["perdeu"].append(r.stderr.strip())
        self.gravar(self.sync / "_travas" / f"{self.eu}.json", meu)
        self.barreira("travado")

        todos = {m: json.loads((self.sync / "_travas" / f"{m}.json").read_text()) for m in self.todas}
        vencedoras: dict[str, list[str]] = {}
        for m, d in todos.items():
            for rec, ss in d["venceu"].items():
                vencedoras.setdefault(rec, []).extend(ss)
        self.ok(len(vencedoras) == N_RECURSOS and all(len(v) == 1 for v in vencedoras.values()),
                f"cada um dos {N_RECURSOS} recursos tem exatamente UMA vencedora, somando as maquinas",
                json.dumps(vencedoras))
        perdas = [e for d in todos.values() for e in d["perdeu"]]
        estranhas = [e for e in perdas if "ja esta travado" not in e and "sendo travado agora" not in e]
        self.ok(not estranhas, "toda perdedora ouve 'ja esta travado' (ou 'sendo travado agora')", "\n".join(estranhas[:5]))
        meio = sum("sendo travado agora" in e for e in perdas)
        if meio:
            self.nota(f"{meio} perdedora(s) pegaram o arquivo da trava ainda sendo escrito (esperado e inofensivo)")
        donas = {d.get("recurso"): d.get("sessao") for d in self.jsons(self.canal / "_travas")}
        self.ok(all(donas.get(rec) == v[0] for rec, v in vencedoras.items() if len(v) == 1),
                "o arquivo da trava aponta a vencedora", json.dumps({"arquivo": donas, "vencedoras": vencedoras}))

        alheias = [rec for rec, v in vencedoras.items() if v and not v[0].startswith(f"{self.eu}-")]
        intrusas = [self.rodar("destravar", rec, sessao=self.sessoes[0]) for rec in alheias]
        self.ok(all(r.returncode != 0 and "nao sua" in r.stderr for r in intrusas),
                f"esta maquina nao destrava as {len(alheias)} trava(s) da outra", "\n".join(r.stdout + r.stderr for r in intrusas))
        self.barreira("intrusas")
        minhas = [(rec, v[0]) for rec, v in vencedoras.items() if v and v[0].startswith(f"{self.eu}-")]
        rs = [self.rodar("destravar", rec, sessao=s) for rec, s in minhas]
        self.ok(all(r.returncode == 0 for r in rs), f"a dona destrava as {len(minhas)} suas", "\n".join(r.stderr for r in rs))
        self.barreira("destravado")
        sobra = [d.get("recurso") for d in self.jsons(self.canal / "_travas") if str(d.get("recurso", "")).startswith("disputa/")]
        self.ok(not sobra, "nenhuma trava da disputa sobrou", str(sobra))

    def corpo(self, para: str, i: int) -> tuple[str, str]:
        carga = base64.b64encode(os.urandom(TAMANHO_CORPO)).decode()
        sha = hashlib.sha256(carga.encode()).hexdigest()
        linhas = [carga[x:x + 76] for x in range(0, len(carga), 76)]
        return "\n".join([f"de {self.eu} para {para}, mensagem {i}", "carga:", *linhas, f"fim: {sha}"]) + "\n", sha

    @staticmethod
    def integra(texto: str) -> bool:
        m = re.search(r"\ncarga:\n(.*)\nfim: ([0-9a-f]{64})\s*$", texto, re.S)
        return bool(m) and hashlib.sha256(m.group(1).replace("\n", "").encode()).hexdigest() == m.group(2)

    def mensagens(self) -> None:
        print("fase 3: mensagens cruzadas, com a caixa sendo varrida durante a escrita", flush=True)
        inbox = self.canal / self.p / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        esperar = subprocess.Popen(self.cmd("esperar", self.p, "--intervalo", "5", "--max", "8", sessao=self.dono),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)
        time.sleep(2)  # a linha de base do esperar e' tirada antes da primeira mensagem
        parar = threading.Event()
        problemas: list[str] = []
        varreduras = [0]

        def varrer() -> None:
            while not parar.is_set():
                for f in list(inbox.glob("*.md")):
                    try:
                        texto = f.read_text(encoding="utf-8")
                    except FileNotFoundError:
                        continue
                    except OSError as e:
                        problemas.append(f"ler {f.name}: {e}")
                        continue
                    if not self.integra(texto):
                        problemas.append(f"{f.name} lida pela metade ({len(texto)} bytes)")
                r = self.rodar("caixa", self.p, "--todas", sessao=self.dono)
                if r.returncode != 0:
                    problemas.append(f"caixa: {r.stderr.strip()}")
                varreduras[0] += 1
                time.sleep(0.2)

        leitor = threading.Thread(target=varrer, daemon=True)
        leitor.start()
        self.barreira("enviar-ja")
        t0 = time.time()
        outras = [m for m in self.todas if m != self.eu]
        tarefas = []
        for o in outras:
            for i in range(N_MENSAGENS):
                texto, _ = self.corpo(o, i)
                tarefas.append((self.cmd("enviar", self.p, f"maq-{o.lower()}", f"teste de rede: mensagem {i} de {self.eu}",
                                         sessao=self.dono), texto))
        rs = self.paralelo(tarefas)
        self.ok(all(r.returncode == 0 for r in rs), f"as {len(rs)} mensagens desta maquina saem",
                "\n".join(r.stderr for r in rs if r.returncode))
        self.barreira("enviado")
        try:
            out, err = esperar.communicate(timeout=8 * 60 + 30)
        except subprocess.TimeoutExpired:
            esperar.kill()
            out, err = esperar.communicate()
        acordou = time.time() - t0
        self.ok(esperar.returncode == 0 and "chegou em" in out, "o `esperar` acorda com mensagem vinda da outra maquina",
                out + err)
        self.nota(f"o esperar acordou {acordou:.1f}s depois do inicio do envio "
                  f"({'aviso da pasta funcionou' if acordou < 4 else 'so a varredura de 5 s acordou: aviso da pasta nao chega pela rede'})")
        time.sleep(2)
        parar.set()
        leitor.join(timeout=60)
        self.ok(not problemas, f"{varreduras[0]} varreduras durante a escrita: nenhuma mensagem pela metade, nenhum erro",
                "\n".join(problemas[:8]))
        chegadas = list(inbox.glob("*.md"))
        for o in outras:
            delas = [f for f in chegadas if f"de {o} para {self.eu}," in f.read_text(encoding="utf-8")[:4000]]
            self.ok(len(delas) == N_MENSAGENS, f"chegaram as {N_MENSAGENS} de {o}", f"chegaram {len(delas)}")
        self.ok(all(self.integra(f.read_text(encoding="utf-8")) for f in chegadas),
                "todas chegaram inteiras (sha256 da carga confere)")

    def grupo(self) -> None:
        print("fase 4: a caixa e' do papel, mesmo com o papel em duas maquinas", flush=True)
        segunda = self.todas[1]
        if self.eu == self.lider:
            r = self.rodar("enviar", self.p, "comum", "teste de rede: mensagem para o grupo",
                           sessao=self.dono, entrada="informativa, para o papel comum\n")
            m = re.search(r"enviado: (\S+)", r.stdout)
            self.ok(r.returncode == 0 and bool(m), "o lider manda uma para o papel comum", r.stderr)
            self.gravar(self.sync / "_grupo.json", {"id": m.group(1) if m else ""})
        self.barreira("grupo-enviado")
        ident = json.loads((self.sync / "_grupo.json").read_text())["id"]
        if self.eu == segunda:
            r = self.rodar("ler", "comum", ident, sessao=self.sessoes[0])
            self.ok(r.returncode == 0, "a outra maquina le' a mensagem do grupo", r.stderr)
        self.barreira("grupo-lido")
        if self.eu == self.lider:
            r = self.rodar("caixa", "comum", sessao=self.sessoes[0])
            self.ok(r.returncode == 0 and ident not in r.stdout,
                    "lida na outra maquina, ela sai da caixa do papel aqui", r.stdout + r.stderr)

    def topologia(self) -> None:
        print("fase 5: as maquinas mudam a topologia ao mesmo tempo", flush=True)
        self.barreira("ligar-ja")
        rs = self.paralelo([(self.cmd("ligar", f"extra-{self.eu.lower()}-{k}", "comum"), "") for k in range(N_LIGAR)])
        self.ok(all(r.returncode == 0 for r in rs), f"os {N_LIGAR} `ligar` desta maquina terminam com 0",
                "\n".join(r.stderr for r in rs if r.returncode))
        retomadas = sum("retomada" in r.stderr for r in rs)
        if retomadas:
            self.nota(f"{retomadas} `ligar` retomaram porta da topologia como vazada: com 10 s de secao isso NAO deveria acontecer")
        self.barreira("ligado")
        t = json.loads((self.canal / "topologia.json").read_text())
        esperadas = {(f"extra-{m.lower()}-{k}", "comum") for m in self.todas for k in range(N_LIGAR)}
        tem = {tuple(a) for a in t.get("arestas", [])}
        self.ok(esperadas <= tem, f"as {len(esperadas)} arestas de todas as maquinas estao la' (nenhuma perdida)",
                f"faltam: {sorted(esperadas - tem)}")
        self.ok(len(t.get("papeis", {})) == 1 + len(self.todas) * (1 + N_LIGAR), "nenhum papel sumiu", str(len(t.get("papeis", {}))))

    def saida(self) -> None:
        print("fase 6: cada maquina da' baixa nas suas", flush=True)
        self.barreira("sair-ja")
        rs = self.paralelo([(self.cmd("sair", sessao=s), "") for s in [*self.sessoes, self.dono]])
        self.ok(all(r.returncode == 0 and "baixa:" in r.stdout for r in rs), "todas as baixas desta maquina acontecem",
                "\n".join(r.stdout + r.stderr for r in rs if "baixa:" not in r.stdout))
        self.barreira("saiu")
        sobra = [d.get("sessao") for p in ["comum", *[f"maq-{m.lower()}" for m in self.todas]]
                 for d in self.jsons(self.canal / "_sessoes" / p)]
        self.ok(not sobra, "o registro fica vazio", str(sobra))
        restos = [str(f.relative_to(self.canal)) for f in self.canal.rglob("*")
                  if (f.name.startswith(".") and f.name.endswith(".tmp")) or f.name.startswith(".trava-")
                  or f.name.startswith(".relogio-")]
        self.ok(not restos, "nenhum temporario, sonda ou porta esquecida no canal", str(restos[:10]))

    # ── relatorio ─────────────────────────────────────────────────────────────

    def concluir(self, erro: str = "") -> int:
        falhas = [c for c in self.checks if not c["ok"]]
        self.gravar(self.sync / "_resultado" / f"{self.eu}.json",
                    {"maquina": self.eu, "info": getattr(self, "info", {}), "checks": self.checks,
                     "notas": self.notas, "erro": erro})
        if self.eu == self.lider:
            fim = time.time() + 120
            while time.time() < fim:
                pasta = self.sync / "_resultado"
                if set(self.todas) <= {f.stem for f in pasta.iterdir() if f.suffix == ".json"}:
                    break
                time.sleep(0.5)
            self.relatorio()
        print(f"\nmaquina {self.eu}: {len(self.checks) - len(falhas)} ok, {len(falhas)} falha(s)"
              + (f", ABORTOU: {erro}" if erro else ""), flush=True)
        if self.eu == self.lider:
            print(f"relatorio: {self.base / 'RELATORIO.md'}", flush=True)
        shutil.rmtree(self.casa, ignore_errors=True)
        return 1 if falhas or erro else 0

    def relatorio(self) -> None:
        res = {d["maquina"]: d for d in self.jsons(self.sync / "_resultado")}
        linhas = [f"# Teste do interfone em rede — rodada `{self.base.name}`", "",
                  f"Gerado em {time.strftime('%d/%m/%Y %H:%M:%S')} pela maquina {self.eu}.", ""]
        for m in self.todas:
            d = res.get(m)
            if not d:
                linhas += [f"## Maquina {m}", "", "**Sem resultado** — nao terminou ou nao gravou.", ""]
                continue
            i = d.get("info", {})
            falhas = [c for c in d["checks"] if not c["ok"]]
            linhas += [f"## Maquina {m} — {'PASSOU' if not falhas and not d.get('erro') else 'FALHOU'}", "",
                       f"- hostname `{i.get('hostname', '?')}` (no interfone: `{i.get('nome_no_interfone', '?')}`), "
                       f"{i.get('sistema', '?')}, node {i.get('node', '?')}, interfone {i.get('versao', '?')}",
                       f"- montagem: {i.get('montagem', '?')}",
                       f"- relogio do disco menos o local: {i.get('disco_a_frente_s', '?')} s", ""]
            if d.get("erro"):
                linhas += [f"**Abortou:** {d['erro']}", ""]
            for c in d["checks"]:
                linhas.append(f"- [{'x' if c['ok'] else ' '}] {c['nome']}")
                if c["detalhe"]:
                    linhas.append(f"  - `{c['detalhe'][:400]}`")
            if d.get("notas"):
                linhas += ["", "Notas:", *[f"- {n}" for n in d["notas"]]]
            linhas.append("")
        (self.base / "RELATORIO.md").write_text("\n".join(linhas), encoding="utf-8")

    def rodar_tudo(self) -> int:
        try:
            self.ola()
            for fase in (self.registro, self.travas, self.mensagens, self.grupo, self.topologia, self.saida):
                fase()
            self.barreira("fim")
            return self.concluir()
        except (Abortou, TimeoutError) as e:
            return self.concluir(str(e))
        except Exception as e:  # noqa: BLE001 — a outra maquina precisa saber para nao esperar a toa
            self.gravar(self.sync / "_abortou" / f"{self.eu}.json", {"erro": repr(e)})
            return self.concluir(repr(e))


def simular(a: argparse.Namespace) -> int:
    """Duas 'maquinas' numa so', com nomes diferentes: prova o teste, nao a rede."""
    with tempfile.TemporaryDirectory(prefix="interfone-rede-") as tmp:
        print(f"simulando {', '.join(a.maquinas)} em {tmp}\n", flush=True)
        ps = []
        for m in a.maquinas:
            env = {**os.environ, "INTERFONE_MAQUINA": f"sim-{m.lower()}"}
            ps.append((m, subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--pasta", tmp, "--maquina", m,
                                            "--maquinas", ",".join(a.maquinas), "--rodada", "simulada", "--espera", "2"],
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)))
        rc = 0
        for m, p in ps:
            out, _ = p.communicate(timeout=900)
            print(f"──── maquina {m} (saiu com {p.returncode}) ────\n{out}", flush=True)
            rc = rc or p.returncode
        rel = Path(tmp) / "simulada" / "RELATORIO.md"
        if rel.is_file():
            print("──── RELATORIO.md ────\n" + rel.read_text(encoding="utf-8"))
        if a.manter:
            destino = Path(a.manter)
            shutil.copytree(Path(tmp) / "simulada", destino)
            print(f"rodada copiada para {destino}")
        print("tudo ok" if rc == 0 else "HOUVE FALHA")
        return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pasta", help="a pasta compartilhada (a MESMA nas maquinas)")
    ap.add_argument("--maquina", help="o rotulo desta maquina: A, B...")
    ap.add_argument("--maquinas", default="A,B", help="todas as maquinas da rodada, a primeira e' a lider (padrao A,B)")
    ap.add_argument("--rodada", default="r1", help="subpasta desta rodada; para repetir, outro nome (padrao r1)")
    ap.add_argument("--espera", type=float, default=15, help="minutos esperando a outra maquina aparecer (padrao 15)")
    ap.add_argument("--simular", action="store_true", help="roda as maquinas como processos nesta, numa pasta temporaria")
    ap.add_argument("--manter", help="com --simular: copia a rodada para esta pasta antes de apagar")
    a = ap.parse_args()
    a.maquinas = [m.strip() for m in a.maquinas.split(",") if m.strip()]
    if not shutil.which("node"):
        print("sem node no PATH: o interfone nao roda sem ele", file=sys.stderr)
        return 2
    if len(a.maquinas) < 2 or any(not re.fullmatch(r"[A-Za-z0-9]+", m) for m in a.maquinas):
        ap.error("--maquinas precisa de dois ou mais rotulos alfanumericos, como A,B")
    if a.simular:
        return simular(a)
    if not a.pasta or not a.maquina:
        ap.error("informe --pasta e --maquina (ou use --simular)")
    if a.maquina not in a.maquinas:
        ap.error(f"--maquina {a.maquina} nao esta em --maquinas {','.join(a.maquinas)}")
    pasta = Path(a.pasta)
    if not pasta.is_dir():
        ap.error(f"{pasta} nao existe ou nao e' pasta: monte o compartilhamento antes")
    if (pasta / "topologia.json").exists():
        ap.error(f"{pasta} tem topologia.json: parece o canal de verdade. Use uma subpasta vazia so' para o teste")
    base = pasta / a.rodada
    if (base / "sync" / "_resultado" / f"{a.maquina}.json").exists():
        ap.error(f"a rodada '{a.rodada}' ja' rodou nesta maquina. Use --rodada <outro nome> nas duas maquinas")
    return Teste(a).rodar_tudo()


if __name__ == "__main__":
    sys.exit(main())
