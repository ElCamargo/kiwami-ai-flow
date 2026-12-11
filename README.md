# Elcamargo AI Flow

Modelo de trabalho com IA: da análise de negócio até a entrega revisada, com
portões humanos nos pontos em que a decisão é de gente.

**Este repositório é a ferramenta.** Ele não conhece projeto nenhum: tudo que é
específico entra pelo `config.toml` de quem instala. O que mora aqui é doutrina,
skills, subagentes e ferramentas de comando — nunca estado de atividade.

- **[FLOW.md](FLOW.md)** — o contrato: os steps, as trilhas, as obrigações de
  cada skill. Comece por aí.
- **[config.curto.toml](config.curto.toml)** — o config com que o projeto nasce;
  **[config.example.toml](config.example.toml)** é a referência de todas as chaves.
- **[CHANGELOG.md](CHANGELOG.md)** — o que mudou em cada versão.
- **[references/](references/)** — o manual do ofício, e em
  [`references/rationale/`](references/rationale/) o porquê de cada skill.

## Convenções

**Nome de arquivo e de pasta em inglês, sempre.** O conteúdo é em português;
o caminho é o que se digita, e a ferramenta pode ser usada fora daqui.

Isto **não** vale para chave de config (`[catraca]`, `[perfis]`, `[metricas]`),
nome de subcomando (`painel`, `superficie`) nem rótulo de conferência
(`--ferramenta perfis`). Esses são API: renomeá-los quebraria o `config.toml` e
os arquivos de atividade de todo projeto já instalado — e a única coisa que os
protege é esta linha estar escrita.

## O que tem aqui

```
elcamargo-ai-flow/
├── FLOW.md               o contrato do fluxo
├── config.curto.toml     o config com que o projeto nasce
├── config.example.toml   todas as chaves, com a explicação: o esquema
├── install.sh            symlinks + validação
├── skills/               as que têm porta de entrada
│   ├── elcamargo                               a porta: resolve onde a atividade está
│   ├── elcamargo-config                        configura o projeto por conversa
│   ├── elcamargo-board-git-management          step 1
│   ├── elcamargo-business-analysis-reviewer    step 2
│   ├── elcamargo-system-analyst                step 3
│   ├── elcamargo-system-analysis-reviewer      step 4 (só na trilha revisao)
│   ├── elcamargo-ux-reviewer                   step 6
│   ├── elcamargo-developer                     step 8
│   └── elcamargo-development-reviewer          step 9
├── agents/               só rodam como subagente de um step
├── references/           o manual do ofício — o que os componentes sabem
│   ├── fluxo/            o contrato do fluxo, partido por assunto
│   ├── specialties/      o que cada subagente sabe da SUA frente
│   └── rationale/        o porquê de cada skill
└── tools/                conferência mecânica, em Python sem dependência
```

`python3 tools/flow-state/flow_state.py fluxo` lista os steps e as trilhas
valendo; `ls agents tools` mostra o resto. Os números não ficam escritos aqui
porque mudam a cada versão.

Os steps 5, 7 e 10 não têm componente: são portões humanos, e quem os
atravessa é a pessoa, rodando `avancar`.

**As ferramentas, por papel:**

| Papel | Ferramentas |
|---|---|
| Estado e configuração | `flow-state`, `config-wizard`, `doctor`, `anchor`, `handoff`, `board`, `attach` |
| Antes de especificar | `already-exists`, `briefing`, `prior-work`, `citations`, `matrix`, `figma` |
| Travas da execução | `orchestrator-guard`, `gate-guard`, `process-guard`, `tree-guard`, `watch`, `dispatch-guard`, `shadow-leg` |
| Conferência da entrega | `ratchet`, `honesty`, `profiles`, `outcome`, `doc-mask`, `public-origin` |
| Medida e relatório | `metrics`, `elcamargo-report`, `audit-package` |
| Da máquina, instalação à parte | `interfone` |

`references/` é o que separa este pacote de um checklist. Cada SKILL.md diz o
que **fazer**; as referências dizem o que **saber** — as perguntas a fazer, a
forma de uma boa especificação, a postura quando o projeto não declara convenção
nenhuma, a escala de severidade comum a todos os revisores. É delas que vem a
diferença entre um componente que passa nos portões e um que faz um bom
trabalho.

Os agentes são **agent definitions**, não skills, porque só rodam como subagente
do step que os contém, ou da janela que dispara um step
(`elcamargo-step-runner`). Agent não entra no contexto principal; skill entra, e
cada skill a mais custa descoberta em toda sessão.

## Instalação

Como plugin do Claude Code, que é o caminho normal:

```bash
claude plugin marketplace add ElCamargo/elcamargo-ai-flow
claude plugin install elcamargo-ai-flow@elcamargo
```

Depois, no projeto, rode `/elcamargo-config`: ele detecta o board pelo host do
`git remote`, escreve o `.agents/config.toml` e confere com o doutor. Num
repositório sem config, a própria porta (`/elcamargo`) passa pela
configuração antes: pergunta só o que o repositório não responde e termina
propondo o grafo, a janela de contexto e os workers do projeto.

Atualizar é `claude plugin update elcamargo-ai-flow@elcamargo`.

### Alternativa: cópia dentro do projeto

1. Copie `elcamargo-ai-flow/` para o `.agents/` do projeto.
2. Rode `/elcamargo-config`, ou `python3 elcamargo-ai-flow/tools/config-wizard/configure.py iniciar --raiz .`, e ajuste.
3. Rode `elcamargo-ai-flow/install.sh` para criar os symlinks de skills e agents.
4. Confira: `python3 elcamargo-ai-flow/tools/flow-state/flow_state.py fluxo`.

O `.agents/` fica fora do versionamento do projeto — é ferramental de IA, não
entregável. O jeito que funciona é `.git/info/exclude`, que é local e não altera
nenhum arquivo do repositório do projeto.

### No Windows

O interpretador do venv do PDF fica em `Scripts\python.exe`, e não em
`bin/python` como nos comandos acima.

**Rode a suíte antes de confiar.** O pacote é medido em macOS e Linux; três
defeitos de plataforma só apareceram quando alguém rodou no Windows — a trava do
estado não existia, a saída morria em `cp1252` e a leitura de `git` decodificava
pela região. Estão consertados, e o que ainda não tem prova está dito em
[`references/windows.md`](references/windows.md).

## O interfone

`tools/interfone/` é o canal entre sessões de IA: duas janelas, de repositórios
diferentes, trocam mensagens por arquivos locais. **Ele não é ligado pelo plugin
nem pelo `install.sh`** — vale para a máquina inteira, e instala-se à parte:

```bash
bash tools/interfone/instalar.sh
```

O instalador copia o programa para `~/.interfone/`, cria o comando `interfone` e
acrescenta três hooks ao `~/.claude/settings.json` global, sem duplicar nem mexer
nos de outras ferramentas. Exige Node. O passo a passo está em
[`tools/interfone/INSTALAR.md`](tools/interfone/INSTALAR.md) e o funcionamento em
[`tools/interfone/INTERFONE.md`](tools/interfone/INTERFONE.md).

## A fila de comandos pesados, também fora do Claude Code

Dentro do Claude Code, o gancho do Bash põe o teste e o build na fila da máquina
(`tools/process-guard/fila_pesada.py`). No seu terminal, na IDE ou num script,
nada põe. Para entrar na mesma fila de lá, instale o comando `fila`, uma vez por
máquina:

```bash
bash tools/process-guard/instalar_fila.sh
```

Depois, `fila npm test`, `fila 'npm run build && npm test'` ou `fila estado`.
O comando não muda o `settings.json` e acompanha a versão mais nova do plugin
sozinho. `fila -h` mostra o resto.

## Dependências

**Nenhuma para o fluxo.** Os scripts de estado e config usam só a stdlib do
Python 3.11+ (`tomllib`).

O gerador de relatórios precisa de ReportLab, e só é chamado na fronteira com
humano. Instale num venv descartável, para não registrar dependência no ambiente
do projeto:

```bash
python3 -m venv ~/.cache/elcamargo-ai-flow/venv \
  && ~/.cache/elcamargo-ai-flow/venv/bin/python -m pip install reportlab pypdfium2
```

## Estado

Uma atividade é um arquivo em `<.agents>/atividades/<id>.md`, nunca uma linha num
arquivo compartilhado — worktrees paralelas escreveriam no mesmo lugar.

`<.agents>` é sempre o do repositório principal. Nunca resolva por caminho
relativo; use o script, que já trata os três casos que enganam:

```bash
python3 tools/flow-state/flow_state.py caminho
```

Os três: uma worktree não carrega `.agents` (é untracked, e vive só no
repositório principal); `.agents` é um repositório Git próprio, então de dentro
dele o `git rev-parse` descreve o repositório errado; e fora de qualquer
repositório vale `ELCAMARGO_AGENTS_DIR`.

## Teste

```bash
python3 tools/flow-state/test_smoke.py                  # estado
python3 tools/flow-state/test_package.py                # coerência do pacote
python3 tools/handoff/test_smoke.py                       # formato de passagem
~/.cache/elcamargo-ai-flow/venv/bin/python tools/elcamargo-report/test_smoke.py
```

O primeiro roda o ciclo inteiro num diretório temporário, sem tocar no estado
real. O segundo confere o que só quebraria na hora de rodar o fluxo: nome de
skill que não bate com a pasta, step sem componente, agent que ninguém chama.
O `install.sh` roda os dois.

O `elcamargo-report` é a única que precisa do venv: ela depende do `reportlab`,
e rodá-la com o `python3` do sistema falha por import — o que se lê como suíte
quebrada e não é.

## Licença e manutenção

[MIT](LICENSE). Use, adapte e redistribua a sua cópia à vontade.

Este repositório é mantido só pelo autor. Relato de problema por issue é
bem-vindo; pull request não é aceito — quem quiser mudar a ferramenta faz isso
no próprio fork.
