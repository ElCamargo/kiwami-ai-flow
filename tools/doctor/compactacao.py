#!/usr/bin/env python3
"""Confere, liga e recalibra onde a conversa compacta: na máquina e por projeto.

O Claude Code compacta a conversa sozinho perto do limite do modelo, e nestes
modelos o limite é 1 milhão. Até lá, cada resposta relê o contexto inteiro. Foi
o que mais custou em 25 e 26/09/2026: 61% acima de 200 mil, 32% acima de 400
mil. Com `autoCompactWindow: 200000` no `~/.claude/settings.json`, medido de 02
a 15/11/2026, nenhuma janela principal passou de 177 mil.

Duzentos mil é o padrão, não a regra: um projeto cujas janelas vivem batendo no
teto, e perdendo o fio no resumo, precisa de mais. Por isso, desde 2.86.0, há
duas camadas que a ferramenta grava:

    máquina   ~/.claude/settings.json                 vale para todo projeto
    projeto   <repo>/.claude/settings.local.json      vale para este repo, as
                                                      worktrees dele e as
                                                      subpastas; não é versionado

    compactacao.py conferir [--projeto D] [--modelo M]   o valor que vale, e de onde
    compactacao.py ligar [--valor N|auto] [--projeto D]  grava, com backup ao lado
    compactacao.py limpar --projeto D                    tira o do projeto: volta o da máquina
    compactacao.py recalibrar [--projeto D] [--dias 30] [--aplicar]
                                                         mede as janelas do projeto e sugere

A ordem em que o Claude Code decide, MEDIDA na CLI 2.1.322 com `claude -p
/autocompact` num diretório de configuração temporário (25/11/2026):

1. a variável `CLAUDE_CODE_AUTO_COMPACT_WINDOW` vence tudo;
2. depois, o arquivo mais específico: local do projeto > projeto > usuário.
   O valor geral do local (400 mil) venceu o valor POR MODELO do usuário (600
   mil);
3. dentro de um mesmo arquivo, `modelSettings.<modelo>.autoCompactWindow` vence
   o `autoCompactWindow` geral;
4. a worktree e a subpasta leem o `settings.local.json` do repositório
   principal, embora o arquivo não exista dentro delas.

A armadilha que isto conserta: o `/autocompact` nativo grava POR MODELO no
settings do USUÁRIO, isto é, na máquina inteira. Digitado no projeto A, muda o
projeto B. E num projeto com valor local, ele avisa "a higher-priority override
is active" e não vale. Recalibrar UM projeto é por aqui.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

CHAVE = "autoCompactWindow"
VARIAVEL = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
PADRAO = 200_000
MINIMO = 100_000          # o Claude Code recusa abaixo disto
# Os degraus da recalibragem. Cada um relê mais contexto por resposta; pular
# de 200 mil direto para 1 milhão desfaz a economia inteira de uma vez.
DEGRAUS = (200_000, 300_000, 400_000, 600_000, 1_000_000)
LOCAL = Path(".claude") / "settings.local.json"
_DETECTAR = object()      # `projeto` não informado: o repositório do cwd


# ------------------------------------------------------------------ caminhos

def base_claude() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def settings() -> Path:
    return base_claude() / "settings.json"


def raiz_do_projeto(inicio: Path | str | None = None) -> Path | None:
    """A pasta do repositório PRINCIPAL: a worktree lê o local de lá (medido)."""
    inicio = Path(inicio or Path.cwd())
    try:
        r = subprocess.run(
            ["git", "-C", str(inicio), "rev-parse", "--path-format=absolute",
             "--git-common-dir"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return Path(r.stdout.strip()).parent


def _projeto(projeto) -> Path | None:
    if projeto is _DETECTAR:
        return raiz_do_projeto()
    if projeto is None:
        return None
    return raiz_do_projeto(projeto) or Path(projeto).resolve()


def camadas(projeto=_DETECTAR, alvo: Path | None = None) -> list[tuple[str, Path]]:
    """Da menos para a mais específica — a última que declara, vence."""
    lista = [("máquina", alvo or settings())]
    raiz = _projeto(projeto)
    if raiz is not None:
        lista += [("projeto", raiz / ".claude" / "settings.json"),
                  ("local do projeto", raiz / LOCAL)]
    return lista


# ------------------------------------------------------------------- leitura

def _ler(alvo: Path) -> dict | None:
    """O JSON do settings, `{}` se não existe, `None` se está ilegível."""
    if not alvo.exists():
        return {}
    try:
        dados = json.loads(alvo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dados if isinstance(dados, dict) else None


def _numero(valor) -> int | str | None:
    """`200000`, `200k`, `1m`, `"auto"`. `None` se não dá para ler."""
    texto = str(valor).strip().lower().replace("_", "")
    if texto == "auto":
        return "auto"
    mult = 1
    if texto.endswith("k"):
        texto, mult = texto[:-1], 1000
    elif texto.endswith("m"):
        texto, mult = texto[:-1], 1_000_000
    try:
        return int(float(texto) * mult)
    except ValueError:
        return None


def canonico(modelo: str) -> str:
    """O nome do modelo como chave de `modelSettings`.

    O Claude Code casa a chave canônica com as grafias datada, `[1m]`, Bedrock e
    Vertex (dito no esquema do binário). Aqui, o mesmo, por remoção.
    """
    m = modelo.strip().lower().replace("[1m]", "")
    m = re.sub(r"^(?:[a-z]{2,6}\.)?anthropic\.", "", m)
    m = re.sub(r"-v\d+(?::\d+)?$", "", m)
    m = re.sub(r"[@-]\d{8}$", "", m)
    return m


def _por_modelo(dados: dict) -> dict[str, object]:
    saida = {}
    for nome, conf in (dados.get("modelSettings") or {}).items():
        if isinstance(conf, dict) and conf.get(CHAVE) is not None:
            saida[canonico(nome)] = conf[CHAVE]
    return saida


def resolver(alvo: Path | None = None, *, projeto=_DETECTAR,
             modelo: str | None = None) -> dict:
    """O valor que vale, de onde veio, e o que cada camada declara."""
    lidas = []
    for nome, caminho in camadas(projeto, alvo):
        dados = _ler(caminho)
        lidas.append({"camada": nome, "caminho": caminho,
                      "ilegivel": dados is None, "dados": dados or {}})
    if modelo is None:
        modelo = os.environ.get("ANTHROPIC_MODEL") or next(
            (c["dados"]["model"] for c in reversed(lidas)
             if isinstance(c["dados"].get("model"), str)), None)
    chave_modelo = canonico(modelo) if modelo else None

    notas = [f"{c['caminho']} está ilegível: o Claude Code também não o lê"
             for c in lidas if c["ilegivel"]]
    resultado = {"valor": None, "origem": "nada configurado", "camada": None,
                 "modelo": modelo, "notas": notas, "camadas": lidas}

    valor = os.environ.get(VARIAVEL)
    if valor:
        resultado.update(valor=_numero(valor), origem=f"variável {VARIAVEL}",
                         camada="ambiente")
        return resultado
    for c in reversed(lidas):
        valor = (c["dados"].get("env") or {}).get(VARIAVEL)
        if valor:
            resultado.update(valor=_numero(valor), camada=c["camada"],
                             origem=f"{VARIAVEL} no env de {c['caminho']}")
            return resultado

    for c in reversed(lidas):
        por_modelo = _por_modelo(c["dados"])
        if chave_modelo and chave_modelo in por_modelo:
            resultado.update(valor=_numero(por_modelo[chave_modelo]), camada=c["camada"],
                             origem=f"modelSettings.{chave_modelo} em {c['caminho']}")
            return resultado
        if c["dados"].get(CHAVE) is not None:
            resultado.update(valor=_numero(c["dados"][CHAVE]), camada=c["camada"],
                             origem=f"{CHAVE} em {c['caminho']}")
            if por_modelo and not chave_modelo:
                notas.append(
                    "a mesma camada tem valor POR MODELO ("
                    + ", ".join(f"{k} = {_rotulo(_numero(v))}" for k, v in por_modelo.items())
                    + "), que vale no lugar deste quando a sessão usa esse modelo")
            return resultado
        if por_modelo and not chave_modelo:
            notas.append(
                f"{c['camada']} tem valor só POR MODELO ("
                + ", ".join(f"{k} = {_rotulo(_numero(v))}" for k, v in por_modelo.items())
                + "); sem saber o modelo da sessão, não conto")
    return resultado


def estado(alvo: Path | None = None, *, projeto=_DETECTAR,
           modelo: str | None = None) -> tuple[int | str | None, str]:
    """(valor em tokens ou "auto", de onde veio). `None`: só no limite do modelo."""
    r = resolver(alvo, projeto=projeto, modelo=modelo)
    return r["valor"], r["origem"]


def ligada(alvo: Path | None = None, *, projeto=_DETECTAR) -> bool:
    return estado(alvo, projeto=projeto)[0] is not None


def _rotulo(valor) -> str:
    if valor is None:
        return "só perto do limite do modelo"
    if valor == "auto":
        return "auto (a janela que o Claude Code escolhe para o modelo)"
    if valor >= 1_000_000 and valor % 1_000_000 == 0:
        return f"{valor // 1_000_000} milhão" if valor == 1_000_000 else f"{valor // 1_000_000} milhões"
    return f"{valor // 1000} mil"


# ------------------------------------------------------------------- escrita

def _validar(valor) -> int | str:
    v = _numero(valor)
    if v is None or (v != "auto" and v < MINIMO):
        raise SystemExit(f"valor {valor!r} não serve: use auto, ou pelo menos "
                         f"{MINIMO // 1000}k (ex.: 200k, 400000, 1m).")
    return v


def _gravar(alvo: Path, dados: dict) -> str | None:
    """Grava com backup do original ao lado. Devolve o caminho do backup."""
    backup = None
    if alvo.exists():
        base = f"{alvo.name}.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-antes-autocompact"
        backup, n = alvo.with_name(base), 1
        while backup.exists():
            # Dois `ligar` no mesmo segundo: o segundo backup NÃO pode cobrir
            # o primeiro, que é o único com o arquivo original.
            n += 1
            backup = alvo.with_name(f"{base}-{n}")
        shutil.copy2(alvo, backup)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    temp = alvo.with_suffix(".tmp")
    temp.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(alvo)
    return str(backup) if backup else None


def _fora_do_git(raiz: Path, relativo: str) -> str | None:
    """Garante que o arquivo local não entra num commit do cliente.

    Pelo `.git/info/exclude`, que é da máquina e não altera arquivo nenhum do
    repositório — a mesma escolha do `.agents/` (README, "Instalação").
    """
    try:
        r = subprocess.run(["git", "-C", str(raiz), "check-ignore", "-q", relativo],
                           capture_output=True, timeout=10)
        if r.returncode == 0:
            return None
        comum = subprocess.run(
            ["git", "-C", str(raiz), "rev-parse", "--path-format=absolute",
             "--git-common-dir"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if comum.returncode != 0:
        return None
    exclude = Path(comum.stdout.strip()) / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    atual = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    with exclude.open("a", encoding="utf-8") as f:
        f.write(("" if atual.endswith("\n") or not atual else "\n") + relativo + "\n")
    return str(exclude)


def ligar(valor=PADRAO, alvo: Path | None = None, *, projeto=None) -> str:
    """Grava na máquina (padrão) ou, com `projeto`, no local daquele repo."""
    valor = _validar(valor)
    raiz = _projeto(projeto) if projeto is not None else None
    if raiz is not None:
        alvo = raiz / LOCAL
    alvo = alvo or settings()
    dados = _ler(alvo)
    if dados is None:
        # Ilegível: não reescrever. Perder a config de alguém para gravar uma
        # chave seria o pior desfecho possível.
        raise SystemExit(f"{alvo} está ilegível — não mexi. Corrija o JSON e rode de novo.")
    if dados.get(CHAVE) == valor and not _por_modelo(dados):
        return f"já estava: {CHAVE} = {valor} em {alvo}"
    dados[CHAVE] = valor
    # Valor por modelo no MESMO arquivo venceria o que acabamos de gravar
    # (medido). Deixá-lo seria gravar um número que não vale.
    tirados = _tirar_por_modelo(dados)
    backup = _gravar(alvo, dados)
    feito = f"{CHAVE} = {valor} gravado em {alvo}"
    if tirados:
        feito += f"\n  tirei o valor por modelo do mesmo arquivo ({', '.join(tirados)}), que venceria este"
    if backup:
        feito += f"\n  backup: {backup}"
    if raiz is not None:
        excl = _fora_do_git(raiz, str(LOCAL))
        if excl:
            feito += f"\n  {LOCAL} posto em {excl}, para não entrar em commit"
        feito += "\n  Vale para este repositório, as worktrees dele e as subpastas."
    else:
        r = resolver(alvo)
        if r["camada"] not in ("máquina", None):
            feito += (f"\n  atenção: aqui vale {_rotulo(r['valor'])}, de {r['origem']}, "
                      "que vence o da máquina")
    return feito + ("\n  O Claude Code relê a cada turno (dito no binário 2.1.330, não "
                    "medido numa sessão aberta); se não pegar, reabra a janela.")


def _tirar_por_modelo(dados: dict) -> list[str]:
    tirados = []
    for nome, conf in list((dados.get("modelSettings") or {}).items()):
        if isinstance(conf, dict) and CHAVE in conf:
            conf.pop(CHAVE)
            tirados.append(nome)
            if not conf:
                dados["modelSettings"].pop(nome)
    if "modelSettings" in dados and not dados["modelSettings"]:
        dados.pop("modelSettings")
    return tirados


def limpar(projeto) -> str:
    raiz = _projeto(projeto)
    if raiz is None:
        raise SystemExit("limpar é só do projeto: diga qual com --projeto.")
    alvo = raiz / LOCAL
    dados = _ler(alvo)
    if dados is None:
        raise SystemExit(f"{alvo} está ilegível — não mexi.")
    tinha = dados.pop(CHAVE, None) is not None
    tinha = bool(_tirar_por_modelo(dados)) or tinha
    if not tinha:
        return f"o projeto não tinha valor próprio ({alvo}); já vale o da máquina"
    backup = _gravar(alvo, dados)
    valor, origem = estado(projeto=raiz)
    return (f"tirei o valor do projeto de {alvo}\n  backup: {backup}\n"
            f"  agora vale {_rotulo(valor)} ({origem})")


# ------------------------------------------------------------- recalibragem

def _janelas_do_projeto(raiz: Path, dias: int) -> list[Path]:
    """Os transcritos das janelas PRINCIPAIS do projeto e das worktrees dele.

    O de subagente mora em `<sessão>/subagents/` e fica de fora: quem bate no
    teto e perde o fio no resumo é a janela que a pessoa acompanha.
    """
    pasta = base_claude() / "projects"
    if not pasta.is_dir():
        return []
    limite = time.time() - dias * 86400
    prefixo = str(raiz).rstrip("/")
    achados = []
    for arquivo in pasta.glob("*/*.jsonl"):
        try:
            if arquivo.stat().st_mtime < limite:
                continue
            with arquivo.open(encoding="utf-8", errors="replace") as f:
                for _, linha in zip(range(60), f):
                    if '"cwd"' not in linha:
                        continue
                    cwd = json.loads(linha).get("cwd") or ""
                    if cwd == prefixo or cwd.startswith(prefixo + "/") or _mesma_raiz(cwd, raiz):
                        achados.append(arquivo)
                    break
        except (OSError, ValueError):
            continue
    return achados


def _mesma_raiz(cwd: str, raiz: Path) -> bool:
    """Worktree fora da pasta do repositório: só existindo dá para saber."""
    if not cwd or not Path(cwd).is_dir():
        return False
    return raiz_do_projeto(cwd) == raiz


def medir_janela(transcrito: Path) -> dict:
    """Pico de contexto e as compactações automáticas de uma janela."""
    pico, compactacoes = 0, []
    with transcrito.open(encoding="utf-8", errors="replace") as f:
        for linha in f:
            if '"compact_boundary"' in linha:
                try:
                    r = json.loads(linha)
                except ValueError:
                    continue
                meta = r.get("compactMetadata") or {}
                if r.get("subtype") == "compact_boundary" and meta.get("trigger") == "auto":
                    compactacoes.append(int(meta.get("preTokens") or 0))
            elif '"usage"' in linha and '"assistant"' in linha:
                try:
                    uso = (json.loads(linha).get("message") or {}).get("usage") or {}
                except ValueError:
                    continue
                pico = max(pico, sum(int(uso.get(k) or 0) for k in (
                    "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")))
    return {"pico": pico, "compactacoes": compactacoes}


def sugerir(medidas: list[dict], atual) -> tuple[int | None, str]:
    """A regra, inteira aqui para ser lida: (valor sugerido ou None, porquê)."""
    if len(medidas) < 3:
        return None, (f"só {len(medidas)} janela(s) medida(s): pouco para mudar. "
                      "Fique no valor atual e meça de novo depois de mais uso.")
    picos = sorted(m["pico"] for m in medidas)
    p90 = picos[min(len(picos) - 1, int(len(picos) * 0.9))]
    bateram = sum(1 for m in medidas if m["compactacoes"])
    janela = atual if isinstance(atual, int) else None
    if janela is None:
        # Sem valor (só no limite) ou "auto": o número que vale não é nosso.
        if p90 < DEGRAUS[0] * 0.8:
            return DEGRAUS[0], (f"9 em 10 janelas ficaram abaixo de {p90 // 1000} mil; "
                                f"compactar em {DEGRAUS[0] // 1000} mil não as corta e "
                                "barateia as que crescem")
        return None, "sem um número fixo para comparar; meça e decida pelo que viu"
    if bateram / len(medidas) >= 0.25:
        acima = next((d for d in DEGRAUS if d > janela), None)
        if acima is None:
            return None, f"{bateram} de {len(medidas)} janelas compactaram, e já está no teto"
        return acima, (f"{bateram} de {len(medidas)} janelas compactaram sozinhas. Se o "
                       "resumo está perdendo o fio, suba um degrau. Cada degrau relê "
                       "mais contexto em toda resposta: custo maior, menos corte")
    if bateram == 0 and janela > DEGRAUS[0] and p90 < janela * 0.5:
        abaixo = max([d for d in DEGRAUS if d < janela and d >= p90 * 1.25] or [DEGRAUS[0]])
        return abaixo, (f"nenhuma janela compactou e 9 em 10 ficaram abaixo de "
                        f"{p90 // 1000} mil: dá para descer sem cortar ninguém")
    return None, (f"{bateram} de {len(medidas)} janelas compactaram; o valor atual "
                  "serve. Nada a mudar.")


def recalibrar(projeto=_DETECTAR, dias: int = 30, aplicar: bool = False) -> tuple[str, int | None]:
    raiz = _projeto(projeto)
    if raiz is None:
        raise SystemExit("não achei o repositório: rode de dentro dele, ou use --projeto.")
    atual, origem = estado(projeto=raiz)
    janelas = _janelas_do_projeto(raiz, dias)
    medidas = [medir_janela(j) for j in janelas]
    medidas = [m for m in medidas if m["pico"]]
    linhas = [f"projeto: {raiz}",
              f"vale hoje: {_rotulo(atual)} ({origem})",
              f"janelas principais medidas nos últimos {dias} dias: {len(medidas)}"]
    if medidas:
        picos = [m["pico"] for m in medidas]
        cortes = [p for m in medidas for p in m["compactacoes"]]
        linhas += [f"  pico de contexto: mediana {int(statistics.median(picos)) // 1000} mil, "
                   f"maior {max(picos) // 1000} mil",
                   f"  compactaram sozinhas: {sum(1 for m in medidas if m['compactacoes'])} "
                   f"janela(s), {len(cortes)} vez(es) no total"
                   + (f", em torno de {int(statistics.median(cortes)) // 1000} mil" if cortes else "")]
    sugestao, porque = sugerir(medidas, atual)
    linhas.append(f"sugestão: {porque}")
    if sugestao is not None and sugestao != atual:
        comando = f"python3 {Path(__file__).resolve()} ligar --projeto {raiz} --valor {sugestao}"
        linhas.append(f"  valor sugerido: {_rotulo(sugestao)}")
        if aplicar:
            linhas.append(ligar(sugestao, projeto=raiz))
        else:
            linhas.append(f"  para aplicar só neste projeto: {comando}")
    return "\n".join(linhas), sugestao


# --------------------------------------------------------------- comandos

def principal(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    cf = sub.add_parser("conferir")
    cf.add_argument("--projeto")
    cf.add_argument("--modelo")
    lg = sub.add_parser("ligar")
    lg.add_argument("--valor", default=str(PADRAO))
    lg.add_argument("--projeto")
    lp = sub.add_parser("limpar")
    lp.add_argument("--projeto", required=True)
    rc = sub.add_parser("recalibrar")
    rc.add_argument("--projeto")
    rc.add_argument("--dias", type=int, default=30)
    rc.add_argument("--aplicar", action="store_true")
    args = p.parse_args(argv)

    if args.cmd == "ligar":
        print(ligar(args.valor, projeto=args.projeto))
        return 0
    if args.cmd == "limpar":
        print(limpar(args.projeto))
        return 0
    if args.cmd == "recalibrar":
        texto, _ = recalibrar(args.projeto or _DETECTAR, args.dias, args.aplicar)
        print(texto)
        return 0

    r = resolver(projeto=args.projeto or _DETECTAR, modelo=args.modelo)
    if r["valor"] is None:
        print(f"compactação só perto de 1 milhão ({r['origem']}). "
              f"Para compactar em {PADRAO // 1000} mil: python3 {Path(__file__).resolve()} ligar")
    else:
        print(f"compactação em {_rotulo(r['valor'])} ({r['origem']})")
    if r["camada"] in ("projeto", "local do projeto"):
        print("  é o valor DESTE projeto; o `/autocompact` grava na máquina e não o vence")
    for nota in r["notas"]:
        print(f"  nota: {nota}")
    return 1 if r["valor"] is None else 0


if __name__ == "__main__":
    for _fluxo in (sys.stdout, sys.stderr):
        if hasattr(_fluxo, "reconfigure"):
            try:
                _fluxo.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    sys.exit(principal())
