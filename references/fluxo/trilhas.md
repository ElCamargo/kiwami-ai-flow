# Fluxo · As trilhas

Parte do contrato do fluxo, fora do núcleo. O núcleo é o `FLOW.md`, que
toda skill lê; este arquivo se lê quando o step precisa do que está aqui.

## As trilhas

A trilha é decidida uma vez, no step 1, com o usuário, e fica gravada na
atividade. O step 1 mostra três — `curta`, `sistema`, `completa` — e as outras
ficam atrás de "outras…"; todas valem, e as métricas contam cada uma. Quatro
foram aposentadas na 3.17.0 — ver *Trilhas aposentadas*, adiante. A trilha
existe para o fluxo não virar cerimônia: dez steps para um botão que não
desabilita é como o processo morre.

| Trilha | Quando usar | Steps |
| --- | --- | --- |
| `completa` | Feature nova, com análise de negócio a revisar | 1 → 2 → 3 → 5 → 6 → 7 → 8 → 9 → 10 |
| `sistema` | Card claro, sem análise de negócio a revisar | 1 → 3 → 5 → 6 → 7 → 8 → 9 → 10 |
| `curta` | Bug, ajuste, correção pontual | 1 → 8 → 9 → 10 |
| `revisao` | Revisar o trabalho de outra pessoa, num card que não é seu | 1 → 2 → 4 → 9 → 10 |
| `backend` | A metade de trás de um card, entregue antes da tela | 1 → 2 → 3 → 5 → 8 → 9 → 10 |
| `frontend` | A metade da frente, depois que a de trás fechou | 1 → 2 → 3 → 5 → 6 → 7 → 8 → 9 → 10 |

A trilha `curta` não passa por especificação nem por tela, e por isso também não
passa pelos portões 5 e 7 — eles existem para validar exatamente o que ela não
produz. Sobra o portão 10, que é o aceite.

Na trilha `curta`, o step 9 roda `code-reviewer`, `quality-reviewer` e
`security-reviewer`. As duas frentes que ficam de fora são as que conferem
contra especificação — e a `curta` não produz nenhuma.

**Isso é dito no `iniciar` desde 2.42.0, e não era.** O aviso genérico se deriva
de *"a trilha produz o que o conferidor ausente olharia"*, e a `curta` não
produz nada — então ela saía muda. Só que havia o que dizer, e não é sobre
portão: **o step 9 dela cobre três das seis dimensões, e as duas que faltam são
as únicas que respondem *"é isto que foi pedido?"*.** A `curta` não tem baseline
de documento; a linha de comparação é o código de antes mais o card. Medido nas
quatro `curta` que chegaram ao portão 10 até 15/09/2026: o achado que mudou
decisão veio de execução ou de qualidade, **nunca** de leitura contra
especificação. Por isso dispensar a frente de execução aqui não é perder uma
dimensão — é ficar sem nenhuma. O `security-reviewer`
não lê especificação: parte da stack e do diff, e um ajuste de uma linha numa
rota é exatamente onde um vazamento entre clientes entra em produção.

### A trilha `revisao` — conferir o trabalho de outra pessoa

As outras quatro **produzem** software. Esta não: ela confere o que já foi
entregue, num card que não é seu, contra o que o card pediu.

O cenário: você precisa revisar a entrega de outro dev e **não sabe** se ele
revisou negócio, se especificou, se leu o Figma, se implementou tudo, nem se a
qualidade é a que vocês querem. Refazer o trabalho para descobrir custaria mais
que ele ter feito de novo.

**O card é a âncora, porque é a única peça do conjunto que não saiu das mãos
dele.** Se o dev escreveu SDDs, elas entram como *objeto de revisão*, nunca como
fonte da verdade: uma especificação que leu o card errado produz código fiel ao
erro, e conferir código contra ela só prova coerência interna. É o mesmo buraco
que faz o step 9 ter duas frentes separadas em vez de uma.

Por isso o step 2 roda sempre aqui, mesmo com documentação do outro lado: ele lê
o card e produz a **baseline** — a lista do que dá para cobrar. O step 4
confronta com ela o que o dev escreveu, se escreveu; quando não há documento, a
ausência é achado do relatório e a trilha segue.

**Três coisas que a forma da trilha garante, sem depender de ninguém lembrar:**

| Ela não | Por quê |
| --- | --- |
| **conserta** | não tem step 8, então o step 9 não tem a quem devolver — os achados saem em relatório, e quem conserta é o dono do card |
| **escreve no card dele** | publicar crítica no card de outra pessoa é decisão dela; o step 1 lê o board e não anexa nada |
| **para o seu trabalho** | roda em **worktree da branch que o dev entregou**, nunca na árvore em que você está implementando |

A worktree não é conforto, é necessidade: duas frentes do step 9 escrevem em
disco — a de qualidade insere mutantes no código-fonte, a de execução cria
fixtures. A branch é dele, a worktree é sua, e nela não se commita nem se faz
push.

Doutrina inteira em `references/foreign-review.md`, lida pelos steps 1, 2, 4 e 9
quando a trilha é `revisao`.

### As trilhas `backend` e `frontend` — um card, duas entregas

As outras cinco entregam um card de uma vez. Estas duas o partem em dois, em
tempos diferentes, e existem por um pedido concreto: **adiantar o backend, que
serve o front web e o mobile, para o time mobile não esperar o front web ficar
pronto.** Entre uma metade e outra o card fica bloqueado, com a etiqueta
`Aguardando frontend` posta pelo próprio `concluir`.

**A regra que resume as duas: cada metade ESPECIFICA as duas camadas e
IMPLEMENTA uma.** A que ela não implementa sai especificada, e essa
especificação é o contrato — na `backend`, é o que o time mobile consome sem
estar neste fluxo.

| | `backend` | `frontend` |
| --- | --- | --- |
| implementa | backend | tela |
| não tem | 6 e 7: não há tela para desenhar nem validar | — |
| o step 9 revisa | só a metade entregue | **a entrega inteira** |
| a conferência que segura o `concluir` | `contrato` | `entrega-ponta-a-ponta` |

**A `frontend` roda sempre depois da `backend`** — o `iniciar` confere e recusa
abrir antes, nomeando a atividade que falta. E ela valida a entrega inteira por
aritmética: é a última metade, e não há uma terceira para conferir o conjunto
depois dela.

**O contrato se prova por execução**, não por leitura: entrar no step 9 registra
a conferência como `exigida`, e a `runtime-reviewer` chama cada rota que o
`sdd-frontend` promete. Contrato errado custa o trabalho de outro time, semanas
depois, e nenhuma frente deste pacote estará lá.

Um card vira **duas atividades** — `1081-backend` e `1081-frontend` —, com
branches e PRs separados. Ver `references/half-delivery.md`.

Mudar de trilha no meio exige `--forcar` e uma nota dizendo por quê. Não é
proibido; é registrado. Pular um portão humano na pressa é o mesmo:
`avancar --step <n> --forcar --nota '<por quê>'`, e a nota fica no histórico
para o portão 10 achar o que não foi conferido no meio.

### Trilhas aposentadas

Medidas 435 atividades em três projetos, quatro trilhas saíram na 3.17.0, e a
`rapida` na 3.19.0, depois de dois meses sem uso. O
`iniciar` e o `avancar --trilha` recusam cada uma e dizem qual usar; a
atividade antiga continua legível, avança e conclui pelos steps dela, e as
métricas a contam.

| Trilha | Usos | Use no lugar |
| --- | --- | --- |
| `especificacao-completa` | 0 | `completa` |
| `especificacao-sistema` | 0 | `sistema` |
| `construcao` | 4, todas com `--forcar` | `curta`, registrando a especificação herdada |
| `ultra-rapida` | 2 | `sistema`, que mantém o step 9 |
| `rapida` | 6, a última em 08/10 | `sistema`, pulando o portão com `--forcar` e nota |

Com a `ultra-rapida` foi junto a última trilha que implementava sem step 9 —
e, com ela, a recusa de risco `alto` que existia só para ela.

### O risco — o segundo eixo

A trilha diz **quantos** steps a atividade percorre; o risco diz **quanta
conferência** ela recebe no 9. São perguntas diferentes: uma correção de uma
linha na rota de login é `curta` e é `alto`.

O step 1 **calcula** o risco por um checklist de superfícies — `autenticacao`,
`pagamento`, `dados-pessoais`, `migracao`, `contrato-publico`, `infraestrutura`,
que o `fluxo` imprime com onde olhar. Nenhuma tocada: `padrao`, sem pergunta.
Alguma tocada: `--superficies` sem `--risco` sai `alto`, e só então **a pessoa
confirma**, na mesma pergunta da trilha; se não é alto, `--risco padrao` com o
motivo na nota. Perguntar só onde a resposta muda o que roda.
O `iniciar` grava `risco` e `superficies` no front matter.

| Risco | O que muda |
| --- | --- |
| `alto` | A entrada no 9 grava `seguranca` exigida, e ela **não sai por `nao-coberta`** no `concluir`. O portão `sast` também não sai por `nao-coberta` no 8→9. Sem `[gates] sast` declarado, a entrada no 9 avisa. |
| `padrao` | O de sempre. Atividade sem `--risco` conta como `padrao`, e o `iniciar` avisa. |
| `baixo` | Nada é cortado. É declaração, e as métricas separam por ela. |

**Recusa que o `--forcar` não atravessa:** `baixo` com superfície marcada, que
se contradiz. A saída é mudar o risco ou desmarcar a superfície, e a mudança
fica escrita. `padrao` com superfície marcada e
`baixo` em trilha longa abrem com aviso.

Mudar o risco depois é `risco <id> --nivel <novo> --nota '<por quê>'`. Subir
para `alto` com o 9 já em curso grava a exigência que a entrada no 9 teria
gravado. O `percurso` das métricas conta a taxa de bug por risco, ao lado da
taxa por trilha.

**A perna sombra não liga no risco alto.** Os achados dela não entram na
consolidação: ela mede o revisor, não protege a atividade. O revisor de outro
modelo, que protegeria, é outra mudança.
