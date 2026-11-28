#!/usr/bin/env bash
# Instala o comando `fila` em ~/.local/bin: a fila de comandos pesados da
# máquina, de qualquer terminal, IDE ou script.
#
#     bash tools/process-guard/instalar_fila.sh
#
# Depois:  fila npm test   |   fila estado   |   fila -h
#
# Por que existe: até a 2.84.0 a fila só valia dentro do Claude Code, onde o
# gancho do Bash a impõe. O `npm test` que a pessoa roda no terminal, ou que o
# botão da IDE dispara, entrava junto com a suíte de uma sessão, e eram duas
# suítes jest ao mesmo tempo: o caso de 01/10/2026.
#
# O que ele faz, e o que nunca faz:
# - escreve ~/.local/bin/fila (um diferente, se havia, vira `.anterior-<data>`);
# - grava no comando o caminho deste pacote, para quando não há plugin no
#   cache do Claude Code; havendo, vale a versão mais nova dos dois;
# - NÃO mexe no ~/.claude/settings.json, nem em alias, nem no PATH.
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-}" in
  -h|--help) sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
  "") ;;
  *) echo "opção desconhecida: $1" >&2; exit 2 ;;
esac

verde()   { printf '  \033[32mok\033[0m       %s\n' "$1"; }
amarelo() { printf '  \033[33matenção\033[0m  %s\n' "$1"; }

# O python3 que RODA, e não só o que existe: o /usr/bin/python3 do macOS é um
# stub do Xcode, que sem as ferramentas de linha de comando sai com erro.
# Medido nesta instalação, num PATH com /usr/bin na frente.
PY="$(command -v python3 2>/dev/null || true)"
if [[ -z "$PY" ]] || ! VERSAO_PY="$("$PY" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null)"; then
  echo "fila precisa do python3, e o do PATH (${PY:-nenhum}) não roda." >&2
  exit 1
fi
verde "python $VERSAO_PY em $PY"

mkdir -p "$HOME/.local/bin"
LANCADOR="$HOME/.local/bin/fila"
NOVO="$(mktemp)"
# O caminho entra pelo repr do Python: aspas ou espaço na pasta não quebram.
# O shebang vira o python que acabou de rodar: a IDE e o cron chamam com um
# PATH mínimo, e o `env python3` deles pode achar o stub.
"$PY" - "$AQUI/fila" "$AQUI/fila_pesada.py" "$NOVO" "$PY" <<'PY'
import sys
fonte, reserva, saida, py = sys.argv[1:]
texto = open(fonte, encoding="utf-8").read()
marca = 'RESERVA = ""'
assert texto.count(marca) == 1, "a linha RESERVA sumiu do lançador"
texto = texto.replace(marca, f"RESERVA = {reserva!r}")
if " " not in py:
    texto = texto.replace("#!/usr/bin/env python3\n", f"#!{py}\n", 1)
open(saida, "w", encoding="utf-8").write(texto)
PY
if [[ -f "$LANCADOR" ]] && ! cmp -s "$NOVO" "$LANCADOR"; then
  cp -p "$LANCADOR" "$LANCADOR.anterior-$(date +%Y%m%d-%H%M%S)"
  amarelo "comando fila diferente: o antigo ficou como fila.anterior-*"
fi
mv "$NOVO" "$LANCADOR"
chmod +x "$LANCADOR"
verde "comando em ~/.local/bin/fila"

ACHADO="$("$LANCADOR" --onde 2>/dev/null || true)"
[[ -n "$ACHADO" ]] && verde "a regra vem de ${ACHADO/#$HOME/~}"

case ":$PATH:" in
  *":$HOME/.local/bin:"*)
    OUTRO="$(command -v fila 2>/dev/null || true)"
    if [[ -n "$OUTRO" && "$OUTRO" != "$LANCADOR" ]]; then
      amarelo "outro \`fila\` vem antes no PATH: $OUTRO"
    fi ;;
  *) amarelo "~/.local/bin não está no PATH: acrescente ao ~/.zshrc  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac

echo
echo "Pronto. Experimente:  fila estado   e depois   fila npm test"
