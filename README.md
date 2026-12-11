# Kiwami AI Flow

*Read this in [Português](README.pt-BR.md).*

**A working model for AI-assisted development: from business analysis to a reviewed delivery, with human gates exactly where a human decision belongs.**

Kiwami (極み, "the pinnacle") is a plugin for [Claude Code](https://claude.com/claude-code). It turns "ask the AI to build it" into a process you can trust on complex projects: every task is specified before it is coded, reviewed by independent agents, checked by mechanical tools that cannot be talked out of a verdict, and documented as a by-product of the work.

It is built around one observation: **the dangerous failure of AI-assisted development is not the obvious error, it is the delivery that looks complete and is not** — a total that silently sums to zero, a gate that passes without having checked anything, an old number served as new. Most of this repository exists to make that failure impossible to miss.

> This repository is the tool, not a project. It knows nothing about your product: everything specific comes in through the `config.toml` of whoever installs it. What lives here is doctrine, skills, subagents and command-line tools — never task state.

## The flow

Ten steps, three of them human gates (5, 7 and 10). Not every task takes every step: the **track** is chosen by the size and the risk of the work.

```mermaid
flowchart LR
    S1["1 · Board<br/>reads the card"] --> S2["2 · Business<br/>review"]
    S2 --> S3["3 · System<br/>analysis"]
    S3 --> G5{{"5 · GATE<br/>Is the spec right?"}}
    G5 --> S6["6 · UX<br/>screens"]
    S6 --> G7{{"7 · GATE<br/>Is the look right?"}}
    G7 --> S8["8 · Developer"]
    S8 --> S9["9 · Delivery<br/>review"]
    S9 --> G10{{"10 · GATE<br/>Accepted?"}}
```

| Track | Path | Use it for |
|---|---|---|
| `curta` (short) | 1 → 8 → 9 → 10 | A small, well-understood change |
| `sistema` | 1 → 3 → 5 → 6 → 7 → 8 → 9 → 10 | A feature that needs a written spec |
| `completa` (full) | 1 → 2 → 3 → 5 → 6 → 7 → 8 → 9 → 10 | A vague business request that needs analysis first |
| `backend` / `frontend` | with the gates that apply | One card, two deliveries |
| `revisao` (review) | 1 → 2 → 4 → 9 → 10 | Checking work someone else produced |

Risk is a second axis: if the diff touches authentication, payments, personal data, a migration, a public contract or infrastructure, the security review becomes mandatory and cannot be skipped.

`python3 tools/flow-state/flow_state.py fluxo` prints the steps and tracks currently in force.

## Principles

1. **Hand-off between steps is by file, never by conversation.** A step reads files, writes files and ends. The next step receives the artifact, not the reasoning. This is what lets you pause for days and resume in another session or worktree.
2. **One step, one fresh subagent.** Context that accumulates is context that costs and drifts. Each step starts lean and reads only what it needs.
3. **The AI proposes, a person decides at the gates.** A skill never crosses a gate by itself. The gate arrives as a question (at most four clickable cards, real options checked against the code), never as a document to skim.
4. **Verification is mechanical, not a matter of opinion.** Tools that read the diff, the tests and the config produce a verdict the model cannot argue with: a ratchet that blocks *new* failures while tolerating known ones, a detector for `.only`, static skips and trivial assertions, a check that the tests actually prove the requirements.
5. **Independent review.** The implementer never reviews itself. Step 9 fans out to six parallel reviewers (code, implemented SDD, implemented business behaviour, security, quality, and one that actually runs the app and uses it like a QA).
6. **Documentation is a by-product, not a chore.** Specifications (SDDs), traceability matrices and reports are produced by the steps, in Markdown, and exported to PDF only at the boundary with a human.
7. **Measure it.** Every step records time, tokens, checks and outcomes, and a dashboard rolls them up from project to activity to step to agent.

## What is in the box

```
kiwami-ai-flow/
├── FLOW.md               the contract of the flow
├── config.curto.toml     the config a new project starts with (18 keys)
├── config.example.toml   every key, explained: the schema
├── skills/               the entry points
│   ├── kiwami                          the door: finds where the task is
│   ├── kiwami-config                   configures a project by conversation
│   └── kiwami-<step>                   one skill per step
├── agents/               subagents that only run inside a step
├── references/           the craft manual: what the components know
└── tools/                mechanical checks, plain Python (stdlib only)
```

**The tools, by role:**

| Role | Tools |
|---|---|
| State and configuration | `flow-state`, `config-wizard`, `doctor`, `anchor`, `handoff`, `board`, `attach` |
| Before specifying | `already-exists`, `briefing`, `prior-work`, `citations`, `matrix`, `figma` |
| Execution guards | `orchestrator-guard`, `gate-guard`, `process-guard`, `tree-guard`, `watch`, `dispatch-guard`, `shadow-leg` |
| Delivery checks | `ratchet`, `honesty`, `profiles`, `outcome`, `doc-mask`, `public-origin` |
| Measurement and reports | `metrics`, `kiwami-report`, `audit-package` |
| Machine-wide, installed separately | `interfone` |

A few worth knowing about:

- **`doc-mask`** keeps CPF/CNPJ-style identifiers out of the model's context, so a document number never travels in a prompt.
- **`ratchet`** lets a legacy codebase adopt strict gates: known failures are frozen, *new* ones block.
- **`honesty`** catches tests that cannot fail.
- **`board`** reads the task from Azure Boards or GitHub Issues, whichever the repository's `git remote` points to — or from neither.
- **`kiwami-report`** turns Markdown into a PDF for the human boundary, with your company name and registration number in the footer, read from each project's config.
- **`interfone`** is a small local channel between AI sessions in different repositories (separate install, machine-wide).

## Install

As a Claude Code plugin:

```bash
claude plugin marketplace add ElCamargo/kiwami-ai-flow
claude plugin install kiwami-ai-flow@kiwami
```

Then, in your project, run `/kiwami-config`. It detects the board from the `git remote`, the gates from your manifest and the stack from your dependencies, asks only about what is a real decision, writes `.agents/config.toml` and verifies it with the doctor.

Start a task with `/kiwami <card>`, with free text, or with nothing at all to resume where you stopped.

Update with `claude plugin update kiwami-ai-flow@kiwami`.

**Alternative, without the plugin:** copy `kiwami-ai-flow/` into the project's `.agents/` folder, run `kiwami-ai-flow/install.sh` to create the symlinks for skills and agents, and confirm with `python3 kiwami-ai-flow/tools/flow-state/flow_state.py fluxo`. Keep `.agents/` out of version control with `.git/info/exclude`, which is local and changes no tracked file.

### Requirements

- Claude Code
- Python 3.11+ (the flow itself uses only the standard library)
- Node.js, only for the optional `interfone`
- `reportlab` in a throwaway virtual environment, only for PDF reports:

```bash
python3 -m venv ~/.cache/kiwami-ai-flow/venv \
  && ~/.cache/kiwami-ai-flow/venv/bin/python -m pip install reportlab pypdfium2
```

On Windows the virtual environment's interpreter is `Scripts\python.exe`. The package is measured on macOS and Linux; the platform-specific defects found on Windows are fixed, and what still has no proof is listed in [`references/windows.md`](references/windows.md).

## Where to read next

- **[FLOW.md](FLOW.md)** — the contract: steps, tracks, what every skill must do.
- **[config.curto.toml](config.curto.toml)** and **[config.example.toml](config.example.toml)** — what a project declares.
- **[CHANGELOG.md](CHANGELOG.md)** — what changed in each version, and what each defect used to do.
- **[references/](references/)** — the craft manual, and in [`references/rationale/`](references/rationale/) the reasoning behind each skill.

Most of the documentation is written in Brazilian Portuguese, which is the author's working language. File and folder names are in English; configuration keys and sub-command names are intentionally in Portuguese, because renaming them would break the config and activity files of every installed project.

## Tests

```bash
python3 tools/flow-state/test_smoke.py      # the activity state engine
python3 tools/flow-state/test_package.py    # consistency of the package itself
python3 tools/handoff/test_smoke.py         # the hand-off format
```

The first runs the whole cycle in a temporary directory without touching real state. The second checks what would only break at run time: a skill name that does not match its folder, a step with no component, an agent nobody calls. `install.sh` runs both. The report tool is the only suite that needs the virtual environment above.

## License and maintenance

[MIT](LICENSE). Use it, adapt it, redistribute your copy.

This is an open-source project by [Ederson Luiz Camargo](https://github.com/ElCamargo), and it also serves as a portfolio. It is maintained by its author alone: issues are welcome, pull requests are not accepted — if you want to change the tool, fork it.
