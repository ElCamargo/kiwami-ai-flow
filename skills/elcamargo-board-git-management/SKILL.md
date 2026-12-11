---
name: elcamargo-board-git-management
description: "Step 1 do fluxo de desenvolvimento com IA. Abre uma atividade: lê o card ou a demanda sem card, decide a trilha com o usuário, cria o arquivo de estado e entrega para o próximo step. Também é chamada pelos demais steps para commitar. Use quando o usuário quiser iniciar ou retomar uma atividade, perguntar `qual a próxima atividade?`, `em que passo eu estava?`, ou pedir para começar o fluxo num card. Lê o card em Azure Boards, GitHub, ou nenhum dos dois. Delega ao gerenciador de Git do projeto tudo que ele já resolve."
---

# Step 1 · Board e Git

Abre a atividade e coloca o fluxo em movimento. Nada mais.

Esta skill **não implementa Git nem board**. Ela acrescenta o que é do fluxo: a
trilha, o arquivo de estado e a entrega ao próximo step.

> [!atencao] Se a trilha é `revisao`, leia isto antes de qualquer coisa
> **`$PACOTE/references/foreign-review.md`.** Ela roda em worktree da branch do
> dev: não produz software, não commita, não faz push, não escreve no card
> dele. Ver a seção 4.

Quem lê o board é, nesta ordem: a **skill de Git do projeto**, se `[git] skill`
estiver declarada — ela manda, e faz do jeito dela; senão, o **leitor do
pacote**, que fala Azure Boards e GitHub e devolve a mesma forma dos dois:

```bash
python3 $PACOTE/tools/board/board.py ler <id>
python3 $PACOTE/tools/board/board.py comentarios <id>
python3 $PACOTE/tools/board/board.py listar
```

Com `[board] tipo = "nenhum"`, ou sem a chave, ele pede o texto do card — e o
fluxo **não trava** por isso. Ausência declarada é aceita; inventar o conteúdo
de um card que não se consegue ler, não.

`criar` não existe em board nenhum — ver abaixo.

## O ofício

- **`$PACOTE/references/check-first.md`** — as três verificações antes de abrir a atividade (seção 2).
- **`$PACOTE/references/rejection-memory.md`** — o que o produto já decidiu não fazer, e como consultar.
- **`$PACOTE/references/rationale/elcamargo-board-git-management.md`** — o porquê destas regras, com os casos medidos.

## Antes de qualquer coisa

Leia `elcamargo-ai-flow/FLOW.md`. Ele é o contrato — steps, trilhas e as
obrigações de todo step.

Resolva os caminhos assim, nunca por caminho relativo:

```bash
# Onde a ferramenta mora: plugin, senão cópia no projeto, senão cache do plugin (por quê: references/fluxo/estado.md).
PACOTE="${CLAUDE_PLUGIN_ROOT:-}"
[ -d "$PACOTE" ] || PACOTE="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.agents/elcamargo-ai-flow"
[ -d "$PACOTE" ] || PACOTE="$(ls -d "$HOME"/.claude/plugins/cache/*/elcamargo-ai-flow/*/ 2>/dev/null | sort -V | tail -1)"
[ -d "$PACOTE" ] || { echo "não achei o elcamargo-ai-flow. Instale com: claude plugin install elcamargo-ai-flow@elcamargo" >&2; }
F="$PACOTE/tools/flow-state/flow_state.py"
C="$PACOTE/tools/flow-state/config.py"
```

```bash
python3 $F status <id>
```

## Delegação

Leia `git.skill` do config do projeto:

```bash
python3 $C git.skill
```

**Se houver skill declarada, ela manda.** Invoque-a para ler o board, entender o
card, criar branch, commitar, abrir PR — tudo que ela já faz, com os portões
dela. Não reimplemente, não contorne, não crie nome de branch por conta própria.

Se não houver skill declarada, **você é o gerenciador de Git do projeto** — o
comportamento padrão abaixo vale.

### Comportamento padrão, sem skill de projeto

**Descobrir a atividade.** Pergunte ao usuário o identificador e o que a demanda
é. Se o projeto tem rastreador (GitHub, GitLab, Jira, Azure) e há CLI
autenticada, leia o item de lá — `gh issue view`, `glab issue view`. Sem CLI,
peça ao usuário o texto e os anexos. **Nunca invente o conteúdo de um card que
você não leu.**

**Branch.** Antes de criar, veja o padrão que o repositório já usa:

```bash
git branch -a --sort=-committerdate | head -20
```

Siga o padrão que estiver ali. Sem padrão discernível, use
`tipo/id_resumo_curto`, com `tipo` em `feat`, `fix`, `chore`, `docs`,
`refactor`. Confirme o nome com o usuário antes de criar.

**Base.** Ramifique da branch padrão atualizada, nunca da branch em que você
está por acaso. Confirme qual é a padrão (`git symbolic-ref refs/remotes/origin/HEAD`)
e traga-a antes.

**Commit.** Veja o formato dos últimos commits (`git log --oneline -20`) e siga.
Sem padrão, use `tipo(escopo): assunto no imperativo`, com corpo explicando **por
que**, não o que. Uma mudança coesa por commit.

**Nunca commite sem autorização daquela etapa**, nunca use `--force`, nunca faça
`reset`, `stash` ou `checkout` que descarte alteração que não é sua. Antes de
qualquer coisa, `git status --short`.

**PR.** Só quando o usuário pedir. Título igual ao do commit principal, corpo com
o que muda, como validar e o vínculo com o card. Você **nunca** faz merge nem
aprova: declara que está liberado e para.

## Fluxo

### 1. Descobrir a atividade

Delegue à skill de Git do projeto. O resultado precisa ser: um identificador,
um título, e o entendimento da demanda.

Uma demanda pode chegar **sem card** — pedido direto, ou algo que a análise
descobriu. Use um identificador descritivo (`ajuste-rodape-relatorio`) e siga
normalmente.

**Nunca crie card.** O board é do solicitante. Se a demanda parecer merecer
card, diga isso ao usuário e deixe a decisão com ele.

Uma atividade pode agrupar **mais de um card** quando os documentos se
complementam. Nesse caso use o card principal como identificador e registre os
demais no título e na nota.

**Leia os comentários do card, não só o corpo.** É onde o analista responde
dúvida e registra mudança de decisão. Uma listagem de cards traz o corpo e
**não traz os comentários** — se você só olhou a listagem, não leu o card.

### 2. Verificação prévia

Siga `$PACOTE/references/check-first.md`, na ordem: rejeitado antes,
implementado, e — só para bug — a alegação se confirma.

O resultado **muda a trilha**, então ele vem antes de escolhê-la. Comece pelo
comando:

```bash
python3 $PACOTE/tools/already-exists/already_exists.py --demanda <texto ou arquivo> --card <id>
```

| Resultado | O que fazer |
| --- | --- |
| Conceito já rejeitado | Mostre a decisão antiga e **pergunte se ainda vale**. Não recuse sozinho. |
| Já implementado | Aponte onde está. A atividade encerra antes de abrir. |
| **Complemento** de algo que já existe | **Declare a base e o delta na nota.** O escopo de todos os steps seguintes é o delta, não o módulo. |
| Bug não reproduz | Não abra trilha `curta`. Volte ao reportador com o que você tentou. |
| Sem detalhe para tentar | Pergunte antes de abrir. É o sinal mais forte de que falta informação. |
| Confirmado | Siga, e registre o caminho de código na nota de abertura. |

A verificação é **rasa** — só confirma que é real. Causa raiz é trabalho do
step 8.

### 3. Verificar se a atividade já existe

```bash
python3 $F status <id>
```

Se a atividade já existe, **não reabra**. Diga em que step ela está e pergunte
se o usuário quer retomar dali.

### 4. Decidir a trilha — a pergunta da pessoa

Três trilhas cobrem quase tudo. Mostre essas, com a recomendada marcada, e
**pergunte**; não escolha sozinho.

| Trilha | Quando | Aprovações humanas |
| --- | --- | --- |
| `curta` | Bug, ou ajuste pontual (texto, validação, uma regra) sem tela nova. Sem SDD: o 8 registra a causa e o 9 confere | 10 (entrega) |
| `sistema` | Card claro que muda contrato, modelo de dados ou mais de um módulo | 5 (spec), 7 (telas), 10 |
| `completa` | Feature nova, ou análise de negócio que alguém precisa revisar | 5, 7, 10 |

**Recomende pelo tamanho, não pelo hábito.** A trilha é a maior decisão de
custo: cada step a mais é um contexto inteiro lido de novo. Na dúvida entre
duas, recomende a menor e diga o que faria subir. Se o desfecho do passo 2 foi
complemento, diga o delta ao recomendar.

O risco **sobe** a trilha, nunca a desce: superfície de risco tocada
(autenticação, permissão, dado pessoal, pagamento, migração, privilégio de
infraestrutura) num ajuste pequeno pede `sistema`, porque é a SDD que diz à
frente de segurança o que conferir.

**Outras…** é a quarta opção do card, sem detalhe. Abra só se a pessoa pedir,
ou se a demanda já for claramente uma delas:

| Trilha | O que muda |
| --- | --- |
| `revisao` | A entrega de outra pessoa: worktree a partir da branch dela, nada anexado ao card dela. Ver `$PACOTE/references/foreign-review.md` |
| `backend` / `frontend` | Um card em duas atividades, `<id>-backend` e `<id>-frontend`, cada uma com branch e PR; a da frente só abre depois de a de trás concluir, e o card fica `Aguardando frontend` até lá. Ver `$PACOTE/references/half-delivery.md` |

**Na `revisao`, o caso é um comando**, rodado de dentro da worktree, mesmo
quando alguém já tiver dito o caso, com a saída registrada no histórico:

```bash
python3 $PACOTE/tools/prior-work/prior_work.py --base origin/<base-do-pr>
```

**O risco é calculado, não perguntado.** Passe o checklist do `fluxo` pelo
card. Sem superfície tocada, abra com `--risco padrao`, sem pergunta. Com
superfície, abra com `--superficies '<lista>'`: o risco sai `alto`, e é a
única vez que a pessoa responde sobre ele — na mesma pergunta da trilha,
nomeando a superfície. Se ela disser que não é alto, `--risco padrao` com o
motivo na nota. `baixo` só quando a pessoa pedir.

### 5. Abrir a atividade

```bash
python3 $F iniciar <id> --titulo '<título>' --trilha <trilha> \
  [--risco padrao | --superficies '<lista>'] \
  --nota '<entendimento + resultado da verificação>'
```

**O lugar da atividade nasce `PENDENTE`** — branch e worktree. Não é
esquecimento: quem roda o `iniciar` pode não estar na árvore da atividade.

**O `avancar` do passo seguinte preenche sozinho**, se você o rodar de dentro da
árvore onde o trabalho vai acontecer. Rodando de outro lugar, declare:

```bash
python3 $F iniciar <id> --titulo '...' --trilha <trilha> \
  --branch <branch> --worktree <caminho>
```

### 6. Entregar ao próximo step

```bash
python3 $F avancar <id> --nota '<o que o próximo step recebe>'
```

Depois entregue o próximo step e pare:

```
Atividade 1042 aberta na trilha completa. Card lido, 3 anexos.

Próximo: 2 · Revisor de Negócio
    /elcamargo 1042
```
**Rode-o você não.** Você roda dentro de um step-runner, e quem emenda o
próximo é a janela que te disparou, num runner novo: o handoff é por arquivo,
para o step seguinte ler o artefato, não o raciocínio de quem escreveu. Se você
roda direto numa janela, sem runner, quem dispara é o usuário.


## Quando outro step chama esta skill para commitar

Os demais steps chamam esta skill no fim do trabalho deles. Nesse caso:

1. Delegue o commit à skill de Git do projeto, com os portões dela.
2. Não mexa no estado da atividade — quem avança é o step que chamou.
3. Devolva o resultado e nada mais.

## Nunca faça

- Criar card, tarefa, bug ou qualquer work item no board.
- Mover card, mudar coluna, estado ou responsável.
- Completar, aprovar ou fazer merge de PR.
- Commit, push ou PR sem a autorização daquela etapa.
- Escolher a trilha sem perguntar, ou abrir `alto` sem a pessoa confirmar.
- Abrir atividade de bug sem ter tentado reproduzir.
- Recusar um pedido por conta própria porque ele já foi rejeitado antes — mostre
  a decisão e pergunte.
- Executar o próximo step do fluxo.
- Tocar em alteração local que não é sua.
