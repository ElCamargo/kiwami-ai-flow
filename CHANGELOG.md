# Changelog

Cada versão diz o que mudou e, quando a mudança corrige um defeito, o que o
defeito fazia. A família de defeito que mais se repete aqui tem nome: **a
ferramenta entrega algo que parece completo e não é** — um total que soma
zero em silêncio, um portão que passa sem ter conferido, um número velho
servido como novo. Toda correção dessa família ganha um teste que a reprova.

## 3.22.0 — 14/12/2026

**CI que não gasta o pool compartilhado.** O `configure.py otimizar` ganhou o
item `ci`. Ele lê os pipelines do repositório (Azure Pipelines, GitHub
Actions, GitLab, Bitbucket) e aponta cinco coisas:

- teste sem filtro de caminho;
- teste com `docs` inteiro excluído;
- `batch` no pipeline que implanta;
- a suíte repetida no deploy;
- pasta lida por teste excluída do gate.

Só lê: a mudança é commit do projeto, e o filtro na política de PR é pedido a
quem administra o repositório.

- **`configure.py ci-pastas`** responde qual subpasta de `docs/` algum teste
  ou script lê. As `[livre]` entram no filtro do gate; as `[lida]` continuam
  disparando. Sai 1 se um pipeline que testa já exclui uma pasta lida, e por
  isso serve de passo do próprio pipeline.
- **Citar não é ler.** Comentário, markdown, frase de mensagem e `e2e/specs/`
  não prendem `docs/specs`. Em código, conta o caminho como string inteira
  num `import`, ou junto de uma API de leitura. O erro que sobra é rodar a
  suíte a mais, nunca a menos.
- **Arquivo na raiz de `docs/` lido por alguém** aparece à parte: ele prova
  que `docs` inteiro nunca sai do gate.
- **`references/ci-pipeline.md`** traz as regras:
  - a suíte uma vez por mudança (PR e gate);
  - `batch` só no gate: no deploy, uma execução parada à espera de aprovação
    segurou o staging por 18h35;
  - teto de workers, nunca subir: `maxWorkers=50%` levou uma suíte de
    231–530 s para 63 s;
  - cache só medido;
  - medir antes e depois pela duração por job;
  - nunca apagar, pular ou amostrar teste.
- **Conferido em três repositórios reais** (só leitura). Num deles, o filtro
  que o time adotou à mão é exatamente o que o `ci-pastas` lista.

*Conteúdo vindo do pacote de origem 3.21.0, de 14/12/2026; aqui ele é a 3.22.0 porque a 3.21.1 (`prefixos_casos`) já estava publicada.*

## 3.21.1 — 13/12/2026

**`[handoff] prefixos_casos`: o projeto que numera o caso de outro jeito.**

- **O defeito.** O `cruzar` só lia `CT-NN` e `CA-NN` na prosa (e `CT<n>`/`CA<n>`,
  desde a 3.9.0). Um projeto cuja SDD chama o critério de aceite de `SRC-01`
  parecia não ter caso nenhum: numa SDD real de 19 critérios, o `lint` da
  passagem passou e o `cruzar` recusou os 19 ("CT-01 está na passagem e não
  está na prosa"). Com `estruturado` ligado, a saída do step 3 de toda
  atividade desse projeto seria recusada. Era o mesmo defeito da 3.9.0, com
  outro prefixo.
- **A correção.** Nova chave `[handoff] prefixos_casos = ["SRC"]`. O `cruzar`
  passa a ler esses prefixos além de `CT`/`CA`, e `SRC-07` vale `CT-07` pelo
  número, como já valia `CA34175-07`. Prefixo mal formado é ignorado, e config
  ilegível vale lista vazia: o cruzamento nunca morre por causa do config.
- **O contrato de casos do step 8.** Sem isto, a segunda trava apareceria logo
  depois: a passagem numera `CT-NN`, mas o teste do projeto cita `SRC-NN`, e o
  `conferir-testes` marcaria todo caso sem prova. Agora o teste que cita
  `SRC-07` prova o `CT-07`. E o `casos gerar` numa prosa sem `CT`/`CA` contrata
  os casos do prefixo do projeto, o que antes devolvia "nada a contratar".
- **O que não mudou.** Sem a chave, nada muda. A passagem continua `CT-NN`, o
  `lint` continua recusando id fora do padrão, e caso que falta de um lado
  continua recusado.
- **Testes.** `tools/handoff/test_smoke.py` ganhou onze verificações: o
  `cruzar` sem e com a chave, a deriva ainda pega, prefixo inválido e config
  quebrado, o contrato provado por teste que cita `SRC`, a prosa em `SRC` com
  contrato, e a saída do step 3 pelo `avancar`, com e sem a chave.

## 3.21.0 — 11/12/2026

**A ferramenta se chama Kiwami.** Aqui ela se chamava `elcamargo-ai-flow` desde a
2.5.1, e `/elcamargo` ficava estranho no app: Elcamargo é o nome da empresa, e a
ferramenta tem o nome que o autor escolheu para ela (極み, "o ápice").

- **O que mudou, tudo de uma vez:** o plugin é `kiwami-ai-flow@kiwami`; a porta é
  `/kiwami`; as skills e os agentes são `kiwami-*`; `tools/kiwami-report`; as
  variáveis `KIWAMI_*`; `~/.config/kiwami-ai-flow/`; a fila em `~/.kiwami/`; o
  padrão da catraca em `.kiwami/catraca.json`; a pasta
  `.agents/kiwami-ai-flow`; e o repositório `ElCamargo/kiwami-ai-flow` (o GitHub
  redireciona o endereço antigo).
- **O que não mudou:** o autor, a licença, a razão social e o CNPJ do rodapé dos
  PDFs, que vêm do `config.toml` de cada projeto. O conteúdo do pacote é o da
  3.20.0.
- **Migrar.** Desinstale o plugin antigo (`elcamargo-ai-flow@elcamargo`), adicione
  o marketplace `ElCamargo/kiwami-ai-flow` e instale `kiwami-ai-flow@kiwami`. Quem
  guardou a lista de termos proibidos em `~/.config/elcamargo-ai-flow/` a move
  para `~/.config/kiwami-ai-flow/`. Um projeto que aponta a catraca para
  `.elcamargo/catraca.json` continua funcionando: é chave do `config.toml`.

## 3.20.0 — 11/12/2026

**A porta agora se chama `kiwami`.** A pessoa digita `/kiwami 1061` no lugar
de `/kiwami-ai-flow 1061`, e o seletor mostra `kiwami-ai-flow:kiwami` no
lugar do nome repetido `kiwami-ai-flow:kiwami-ai-flow`. A porta também se
destaca das skills `kiwami-<step>`, que ela diz para não chamar pelo nome.

- **Esperou o teste da trilha `curta`, que já passou:** são 213 atividades
  `curta` concluídas pela porta nos três projetos, de 09/09 a 10/12.
- **Só a metade da skill mudou.** O plugin continua `kiwami-ai-flow`, e com
  ele o comando de instalação, o marketplace, o cache e o `.agents/kiwami-ai-flow`.
- **Também mudaram:** a âncora reconhece `/kiwami <card>`, o modo
  `/kiwami orquestrar` e a lista da janela mestra; os steps imprimem
  `/kiwami <id>` no fim; o `install.sh` tira o link quebrado do nome antigo
  antes de ligar.
- **A atividade antiga não muda:** o "Próximo: `/kiwami-ai-flow <id>`" gravado
  nela é texto. Quem digitar o nome antigo depois de reiniciar a janela usa
  `/kiwami`.
- **Sincronização.** As entradas 3.2.2 a 3.2.4, mais abaixo, são deste
  repositório; a 3.2.4 (interfone) é a mesma correção da 3.4.1.

## 3.19.0 — 10/12/2026

**Simplificação: a `rapida` aposentada.** Ela ficou escondida na 3.17.0 para
ser medida de novo. Teve seis usos, todos concluídos, e o último foi em 08/10.
Desde então não teve nenhum: das 81 atividades abertas desde novembro, 43 são
`curta`, 30 `sistema`, 7 `completa` e 1 `backend`.

- **Dos seis usos, quatro foram rapida de fato:** demandas pequenas num mesmo
  projeto, em cinco dias, de 3 a 13h, com 0 ou 1 volta no step 9. Uma delas
  não tinha tela e dispensou o step 6. Os outros dois entraram pelo meio: uma
  reabertura em fatias e uma `sistema` que trocou de trilha para pular o
  portão 7.
- **O substituto é a `sistema`.** A `rapida` era a `sistema` sem os portões 5
  e 7. Na pressa, o portão se pula com `avancar --step <n> --forcar --nota`, e
  a nota fica no histórico para o portão 10 achar. A `ultra-rapida`
  aposentada também passa a apontar para a `sistema`.
- Como na 3.17.0, a atividade antiga continua legível e as métricas a contam.
- Saem a seção da trilha em `trilhas.md`, que já estava desatualizada (falava
  em "quatro steps a menos" e no par 3↔4), e as menções a ela nas skills dos
  steps 1 e 3, no auditor do step 3 e na justificativa do step 1.
- Teste: pular o portão com `--forcar` e nota passa, e a nota fica escrita.

## 3.18.0 — 10/12/2026

**Simplificação: o config nasce curto.** O projeto novo recebia as 715 linhas
do `config.example.toml`, 89 chaves, das quais 71 valem o padrão e nenhum step
trava sem elas. Quem abria o arquivo não sabia o que era decisão sua.

- **`config.curto.toml`**, 18 chaves: projeto, board, git, docs, stack, gates
  (lint, teste, build) e componentes. É o que o `install.sh` e o
  `configure.py iniciar` copiam.
- **O exemplo completo continua o esquema.** O `definir` só aceita chave que
  esteja nele, e traz a chave que falta no projeto com a explicação junto. O
  `/kiwami-config` segue perguntando bloco a bloco.
- **Nada muda para quem já tem config.** O padrão de cada chave fora do curto
  é o mesmo no código e no exemplo, então omitir é o mesmo que declarar o
  padrão. A exceção é `documento.classificacao`: o projeto novo não carimba
  mais "Pública" nos PDFs sem alguém ter decidido.
- Teste: o curto é recorte do exemplo (nenhuma chave a mais, nenhum valor
  diferente do padrão) e contém toda chave essencial do roteiro do `/kiwami-config`.

## 3.17.0 — 10/12/2026

**Simplificação: quatro trilhas aposentadas.** As trilhas escondidas atrás de
"outras…" foram medidas antes de decidir: 435 atividades em três projetos.

| Trilha | Usos | Destino |
| --- | --- | --- |
| `curta` | 248 | fica |
| `sistema` | 107 | fica |
| `completa` | 46 | fica |
| `backend` / `frontend` | 18 / 2 | ficam |
| `rapida` | 6 | fica escondida; medir de novo |
| `revisao` | 2 | fica |
| `construcao` | 4, todas com `--forcar` | **aposentada** → `curta` |
| `ultra-rapida` | 2 | **aposentada** → `rapida` |
| `especificacao-completa` / `-sistema` | 0 / 0 | **aposentadas** → `completa` / `sistema` |

- **Aposentar não é apagar.** `iniciar` e `avancar --trilha` recusam a trilha
  aposentada e dizem qual usar no lugar. A atividade antiga continua legível,
  avança e conclui pelos steps dela, e as métricas a contam: apagar a trilha
  tornaria o histórico ilegível. A tabela `TRILHAS_APOSENTADAS` guarda os
  steps e o substituto.
- **Sai junto o que só existia para elas:** o par especificação → construção
  (herança dos artefatos, sufixos, guarda da metade anterior, a etiqueta
  `Aguardando desenvolvimento` e a chave `board.tag_aguardando_dev`), os avisos
  próprios das quatro e a recusa de risco `alto` em trilha que implementa sem
  step 9 — nenhuma trilha viva faz isso mais. O par `backend`/`frontend` fica
  como estava.
- `--trilha` deixa de ser lista fechada no argparse, para a recusa poder
  explicar em vez de só listar as opções.
- Testes: cada aposentada é recusada com o substituto, a recusa não deixa
  arquivo, nenhuma trilha viva implementa sem step 9, e uma atividade antiga em
  `especificacao-completa` e em `construcao` é lida, avança e conclui. O
  controle da baseline do step 9 passou a comparar artefatos, sem depender do
  par aposentado.
- Pacote: 218 KB, teto baixado a 223887 bytes.

## 3.16.0 — 10/12/2026

**Simplificação, fase 3: as ferramentas pela porta.** Três pares de ferramenta
que a pessoa (ou o modelo) tinha de lembrar de chamar na ordem certa passam a
ter uma entrada só. Os módulos ficam onde estão, com os testes deles, e o
gancho da fila não muda de caminho.

- **`flow_state.py guarda <id> --inicio | --fim`.** O step 9 mandava rodar
  cinco comandos à mão: marcar a árvore, marcar os processos, ligar o
  amostrador de memória e, ao consolidar, conferir os dois, parar o amostrador
  e olhar a sobra. Agora são dois. O `guarda` chama `tree_guard.py` e
  `process_guard.py` na ordem, **roda todos mesmo quando um falha** (parar no
  primeiro deixaria a árvore marcada e a memória sem amostrador) e diz quem
  pediu atenção. Cada guarda continua gravando a própria conferência.
- **O vigia usa o critério do `dispatch-guard`.** As duas ferramentas davam
  respostas opostas para a mesma frente: o `watch` julgava pelo relógio (vinte
  minutos sem escrever, travado) e o `dispatch-guard` pelo modo do último
  disparo. Agora o `watch` aplica o disparo por cima do relógio: frente parada
  dentro de um disparo bloqueante está `esperando retorno`, por mais que
  demore; frente cujo último disparo foi em segundo plano está `TRAVADO` aos
  dois minutos, porque a notificação não chega ali. O relógio só decide quando
  não há disparo a ler. `watch.py --raiz .` olha também as frentes aninhadas.
  Nos transcritos deste projeto, nenhuma frente que dispara recebe mais
  veredictos opostos.
- **O `gates` roda a lente de honestidade.** Varre os testes do repositório
  (`.only`, pulo estático, asserção trivial, dublê do próprio módulo) e, se o
  portão `test` rodou, conta no log dele quantos casos não rodaram. O resultado
  vai para `<id>-gates/honestidade.json`, como procedência `estrutural`: não
  reprova o portão e não entra no `resumo.json`, que o `--conferir` lê como
  lista de portões. O step 8 e a frente de qualidade leem o arquivo em vez de
  rodar o comando.

O pacote encolheu de 224.537 para 224.313 bytes.

## 3.15.0 — 10/12/2026

**Simplificação, fase 2: o custo de contexto.** O plano era juntar as regras
que as seis frentes do step 9 repetem numa referência comum e trocar o texto
por ponteiro. **A medição mudou o plano.** Nos transcritos reais, as frentes
abrem as referências que o próprio agente lista em poucos disparos: a escala
de severidade em 30–45%, a especialidade em 20–30%, o padrão de evidência em
cerca de 15%, as demais quase nunca. Ponteiro num agente é seguido uma vez em
três. Trocar regra inline por ponteiro economizaria bytes e perderia regra.

O que mudou, então:

- **As regras essenciais das frentes ficam inline.** A varredura da classe e a
  volta de verificação não viraram ponteiro.
- **O ofício das frentes vira gatilho.** Em vez de uma lista de leituras, a
  especialidade é lida antes de começar e cada outra referência tem a hora
  dela: *ao dar o nível*, *antes de afirmar*, *se o diff tocar CPF ou CNPJ*,
  *se o dossiê trouxer o registro de classes*. Os agentes cresceram 0,8 KB, e
  é o preço de dizer quando.
- **O corte foi no corpo das skills**, que é relido a cada turno do step. O
  step 9 caiu de 37,1 KB para 33,9 KB: o perfil enxuto não repete a tabela que
  o `avancar` já imprime, as trilhas `backend` e `frontend` ficam no gatilho e
  apontam para `half-delivery.md`, que já tinha o detalhe, e o amostrador de
  memória perde o relato histórico. *Entregue o portão como perguntas* encolheu
  nos steps 4, 6 e 9 e aponta para a regra inteira no `FLOW.md`.
- **Os modelos de fecho dizem o cargo e a porta.** O do step 2 ainda mandava
  `/{proxima-skill}`; os dos steps 3, 4 e 6 citavam a skill interna. Todos
  passam a `Próximo: <n> · <cargo>` e `/kiwami-ai-flow <id>`.

**Defeito corrigido, existente desde a 3.0.0:** nos steps 6 e 9, a seção
*Entregue o portão como perguntas* estava **dentro** do bloco de código do
modelo de fecho. O modelo lia a regra como texto a imprimir para a pessoa, não
como regra a seguir. A seção saiu do bloco, e o auditor do pacote passa a
reprovar título `##` ou `###` dentro de bloco de código numa skill — nas
referências é legítimo, porque lá os blocos são modelos de documento.

Teto de tamanho: de 227.733 para 224.537 bytes.

## 3.14.0 — 10/12/2026

**Simplificação, fase 1: menos perguntas, mesmo rigor.** O que a pessoa vê
encolhe; o que o fluxo confere continua igual.

- **Trilhas.** O step 1 mostra três (curta, sistema, completa) e recomenda uma
  pelo tamanho. As outras oito ficam atrás de "outras…", no `fluxo` e na
  skill, e continuam funcionando e sendo medidas: a decisão de quais ficam
  vem dos números, não do palpite.
- **Risco calculado.** `--superficies` sem `--risco` deixou de ser erro: o
  fluxo abre em `alto` e diz que essa é a pergunta que a pessoa confirma.
  Sem superfície, `padrao`, sem pergunta. Para baixar, `risco <id> --nivel
  padrao --nota`. Trilha sem step 9 com superfície marcada continua recusada.
- **Um comando só.** Todo fecho de step diz "Próximo: 9 · Revisor da Entrega"
  e `/kiwami-ai-flow <id>`, em vez do nome interno da skill.
- **Padrões em silêncio.** O modelo da janela e o `/compact` viraram aviso de
  uma linha, não pergunta. O instalador não pergunta mais sobre compactação:
  avisa e aponta `/kiwami-config otimizacao` ou `--compactar`. Na
  otimização, workers é aplicado e avisado; grafo e janela ainda pedem o sim.
  O step 6 acha o link do Figma no card ou em `frontend.prototipos` e só
  pergunta se não achar. Escrever no Figma continua pedindo a cada vez.
- **Configuração.** A skill responde por `/kiwami-config`. A primeira
  configuração é uma confirmação em bloco e no máximo duas perguntas
  (`docs.specs`, `frontend.componentes`). `fluxo.steps` e `anexos.backend`
  deixaram de ser essenciais: ausentes, valem o padrão.
- **Palavras.** "Portão" fica só para o que a pessoa aprova (5, 7, 10). Lint,
  teste e build são "verificações"; o check-first é a "verificação prévia";
  as duas travas do Figma são "o projeto permite" e "você permite". Nenhuma
  chave nem comando mudou de nome.
- **Adiado.** Separar o `config.example.toml` em um exemplo curto e um
  avançado ficou para depois: o assistente valida as chaves contra esse
  arquivo e vários testes o leem.
- **Catraca.** O que entra em contexto baixou de 229.219 para 227.733 bytes.

## 3.13.0 — 10/12/2026

**Simplificação, fase 0: limpeza.** É a primeira de quatro fases. O pacote só
crescia: cada achado virava regra nova, e nenhuma saía.

- **O defeito.** O nome da trilha `rapida` levava uma marca de empresa e
  viajava no pacote. A lista de termos proibidos não pegava porque conferia só
  o nome completo. O README dizia 9 steps, 3 trilhas e 17 ferramentas, e havia
  10, 11 e 30. O texto que o modelo lê contava a história das versões ("desde a
  2.69.0", "até a 2.68.0"). E o bloco que acha o pacote repetia 14 linhas de
  comentário em cinco arquivos.
- **O que mudou.** A trilha passou a se chamar "Fluxo Rápido", e a marca entrou
  na lista de termos da máquina. O README tem um inventário sem contagens, as
  ferramentas agrupadas por papel, e manda para o `flow_state.py fluxo`, que é
  a fonte dos números. As skills, os agentes e o `FLOW.md` dizem só o que vale
  hoje. O bloco do pacote tem uma linha de comentário, e o motivo das três
  tentativas está em `references/fluxo/estado.md`.
- **A catraca de tamanho.** O `audit_package.py` passa a reprovar quando o que
  entra em contexto (skills, agentes e `FLOW.md`) passa do teto gravado em
  `tools/audit-package/size-baseline.json`. Quem inclui algo tira algo do
  mesmo tamanho, ou roda `--subir 'motivo'` e o motivo fica no diff.
  `--registrar` só baixa o teto. O teto de partida é de 229.219 bytes.
- **Teste.** O `test_smoke` do auditor cobre o teto ausente, o crescimento, a
  recusa de subir sem motivo, o `--subir` e a descida. A auditoria do pacote já
  roda dentro do `test_package`.

## 3.12.0 — 10/12/2026

**O documento diz o estado, não a história.**

- **O defeito.** Um documento que só recebe emendas passa a contar como chegou
  ao estado atual. Num projeto, o `AGENTS.md` repetia a mesma contagem três
  vezes, cada parágrafo corrigindo o anterior com data. Uma especificação
  mantinha a linha riscada acima da linha que vale. E o índice de memória
  passou do teto de carga e perdeu a última linha.
- **A regra.** `references/documentation-state.md` traz quatro pontos. O corpo
  diz o que vale hoje, e a história fica no git. Quando o fato muda, a frase é
  reescrita em vez de emendada. Cada fato tem uma fonte só. O índice de memória
  tem uma linha por entrada, e entrada superada é apagada. `CHANGELOG`, ADR e
  registro de atividade ficam de fora, porque são história por natureza.
- **Quem confere.** O step 8 aplica a regra no documento que alterou, dentro da
  lente de código. A frente de código do step 9 ganhou a lente `Documentação`.
  O achado é `baixa`, e só vira `alta` quando as duas versões já se
  contradizem. Assim a regra não acrescenta volta de revisão por gosto.
- **Teste:** `documento_diz_o_estado` segura que o 8 e a frente de código
  apontem a referência.

## 3.11.0 — 07/12/2026

**A regra estrutural da especificação vira portão.**

- **O que faltava.** Uma especificação afirma coisas sobre a forma do código,
  como "só o cliente do socket monta pedido ao Docker" ou "a tela não importa o
  banco". Até aqui quem conferia era um modelo, lendo, no step 9. Nada impedia o
  step 8 de entregar a violação, e nada garantia que a revisão a visse.
- **A seção `[[invariante]]` da passagem.** O step 3 escreve a regra com `id`,
  `texto`, `regra` (`proibido` ou `exigido`), `padrao` (regex por linha),
  `onde` (globs relativos à raiz), `exceto` e `requisitos`. O lint recusa
  regex que não compila, glob absoluto ou com `..`, e requisito que não existe.
  Um glob que não casa arquivo nenhum é vermelho nas duas regras: regra que não
  olha nada não prova nada.
- **O comando** `handoff.py invariantes <passagem> --raiz .` confere sem
  modelo. Ele pula `.git`, `node_modules`, `.agents` e `__pycache__`, e no
  vermelho mostra arquivo:linha.
- **O gate `invariantes`.** Quando a atividade tem passagem registrada com
  invariante viva, o `flow_state gates` roda esse gate logo depois do lint, sem
  chave em `[gates]`. Vermelho segura o 8→9 como qualquer gate. Diferente dos
  outros, ele não aceita `nao-coberta`: a regra vem da especificação, então
  regra errada se resolve com delta na passagem ou escalada `contradicao`, não
  com dispensa no step 8.
- **Quem lê o quê.** O step 3 roda a conferência contra o código de hoje: um
  `proibido` que já quebra é achado da análise. O 8 recebe a regra inteira. A
  frente de segurança recebe a invariante que atende requisito de risco e julga
  se o padrão cobre o caminho de um atacante. A de qualidade quebra a regra de
  propósito e confere que o gate fica vermelho: se continuar verde, o padrão
  está frouxo.
- **Medido numa passagem real** (a mesma da 3.10.0), com três invariantes do
  requisito das rotas do socket: só o cliente abre o socket; o cliente não
  constrói verbo de escrita além de POST, ação destrutiva nem o parâmetro `t`;
  e o id passa pelo padrão de 64 hex. Contra o repositório, as três valem: 218
  arquivos em 0,27 s. Numa cópia com duas violações plantadas (um `DELETE` no
  cliente e um `POST` montado em outro arquivo), as duas ficam vermelhas com
  arquivo:linha. A fatia `seguranca` foi de 5.574 para 6.559 bytes.
- **O que a prova achou antes do portão.** Ao tentar escrever o "só" do
  requisito como regra, apareceu que o cliente também monta `inspect` e a
  consulta de versão, vindos de outras atividades. A frase do requisito ficou
  mais estreita que o código. É o achado que o step 3 agora procura ao rodar a
  conferência.
- **O que não prova.** É padrão de texto por linha. Pega a forma, não o fluxo
  de dados: um pedido montado por concatenação em várias linhas, ou por
  reflexão, passa. Por isso a frente de segurança continua julgando a regra.
- **Medido numa atividade real, do step 3 ao 10** (card 1106, trilha
  `sistema`, risco alto, 26 casos). A chave entrou no meio do step 3, então só
  os steps 8 e 9 contam limpos. O step 3 escreveu 4 invariantes, e o gate rodou
  verde em 0,2 s no step 8. As cinco frentes da volta 1 receberam o comando da
  fatia, não o caminho da SDD. Abriram a prosa só por `grep` na seção citada,
  sem ler o documento inteiro. O mecanismo funciona.
- **A economia não apareceu no custo.** A atividade custou $369,90, contra a
  mediana de $85 das 19 atividades `sistema` do mesmo projeto em prosa. O
  tamanho explica a maior parte. Foram 5 entradas no step 9: o portão 10
  devolveu três vezes para corrigir todo achado baixo antes do merge, por
  decisão da pessoa. Mais $75 foram de trabalho fora dos steps (termo de
  aceite, guia). Por entrada, o step 9 ficou em $22,60 e o 8 em $16,90. As
  atividades de porte parecido ficaram entre $17 e $31 no 9, e a 1107, a
  maior em prosa, em $25,60 no 8 — a mesma faixa.
- **Por que não caiu.** A frente do step 9 custou $4,59 por agente, com 100k de
  contexto médio por turno, contra $3,80 e 93k na 1107. O pico ficou entre
  87k e 222k, e quem enche o contexto é o código lido e a execução, não a
  especificação. A fatia corta a parte que já era pequena. A passagem se paga
  pelo que confere (cruzar, invariantes, casos), não pelo token que economiza.
  Uma atividade só não fecha mediana.

## 3.10.0 — 07/12/2026

**Privilégio de infraestrutura vira superfície de risco.**

- **O que faltava.** Na prova da 3.9.1, a fatia `seguranca` de uma SDD real saiu
  com 2,5 KB. O risco principal da atividade era escrita no socket do Docker, e
  ele ficou de fora. Nenhuma das cinco superfícies alcançava privilégio no host
  ou na nuvem. Sem superfície, o requisito não levava `risco`, e a fatia, que
  filtra por `risco`, não o via. O mesmo buraco existia no checklist do step 1:
  uma demanda de infraestrutura não tinha como ser marcada.
- **A superfície nova.** `infraestrutura`, com onde olhar: socket do Docker,
  container privilegiado, IAM, pipeline de CI/CD, rede exposta, segredo de
  ambiente. Ela vale em todo lugar onde o vocabulário vale: o
  `--superficies` do `iniciar`, o checklist do `fluxo`, o `risco` da passagem
  e a fatia da segurança.
- **O catálogo da frente de segurança** (`references/specialties/security.md`)
  ganhou a seção "Infraestrutura e privilégio": socket montado, container como
  root, permissão de nuvem com curinga, segredo do CI exposto a fork, porta de
  banco para fora, segredo que fica na camada da imagem. Caminho até root no
  host entra no `bloqueia`.
- **O step 1** cita privilégio de infraestrutura entre as superfícies que sobem
  a trilha de um ajuste pequeno.
- **Teste de deriva.** O `test_package` confere que a lista de reserva do
  `handoff.py` e o `trilhas.md` têm as mesmas superfícies do `flow_state`.
- **Medido na mesma prova da 3.9.1.** Remarcamos a passagem real (54 casos)
  com a superfície nova: três requisitos do socket ganharam `infraestrutura` (o
  contêiner permitido, a listagem que o confirma, as rotas que o cliente sabe
  construir), e o que proíbe valor de variável, chave e dado clínico no log
  ganhou `infraestrutura` e `dados-pessoais`.

  | Fatia `seguranca` | Antes | Depois |
  | --- | --- | --- |
  | Requisitos | 1 | 5 |
  | Decisões | 3 | 4, com a que diz que o socket equivale a root no host |
  | Mudanças | 2 | 6, com o cliente do socket |
  | Bytes | 2.515 | 5.574 |

  O risco principal agora chega à frente de segurança pela fatia, que continua
  com 4% dos 140 KB da prosa. A passagem inteira cresceu 126 bytes; o lint
  segue limpo e o `cruzar` acha os mesmos 54 casos. As outras fatias não
  mudaram, salvo a `dev`, que cresceu os mesmos 126 bytes.

## 3.9.1 — 07/12/2026

**O `cruzar` da passagem lê o caso numerado com a atividade.**

- **O defeito.** O `cruzar` só lia `CT-NN` e `CA-NN` na prosa. Um projeto que
  numera o caso com a atividade (`CA34175-01`) parecia não ter caso nenhum. Na
  prova da 3.8.0 contra uma SDD real (140 KB, 54 casos), a passagem passou
  limpa no lint. Mesmo assim, o `cruzar` a recusou com 54 erros "está na
  passagem e não está na prosa". No modo `estruturado`, isso seguraria a saída
  do step 3 de toda atividade desse projeto.
- **A correção.** Quando o id da atividade começa por número, o `cruzar` lê
  também `CT<n>-NN` e `CA<n>-NN`. Os três formatos viram o mesmo `CT-NN` da
  passagem. Com a correção, a mesma SDD real fecha: são os mesmos 54 casos.
- **Medido na mesma prova.** O `medir` deu 140.076 bytes na prosa e 45.321 na
  passagem, 68% menor. Cada leitor recebe uma fatia:

  | Leitor | Bytes |
  | --- | --- |
  | `dev` | 41.852 |
  | `negocio` | 27.608 |
  | `sdd` | 22.249 |
  | `qualidade` | 17.321 |
  | `runtime` | 16.310 |
  | `codigo` | 13.421 |
  | `seguranca` | 2.515 |

  São bytes, não tokens, e a qualidade da implementação a partir da fatia
  ainda não foi medida.
- **O que ficou à vista e não muda aqui.** A fatia `seguranca` dessa SDD saiu
  com 2,5 KB porque o vocabulário de risco não tem superfície para privilégio
  de infraestrutura (escrita no socket do Docker). O risco principal da
  atividade não chegou à frente de segurança pela fatia. Mudar o vocabulário
  de risco mexe no checklist do step 1 e fica para decisão. Até lá, vale o que
  `references/handoff-format.md` já diz: a fatia encurta a leitura e não
  proíbe abrir a prosa.
- **Testes.** O `test_smoke` do handoff cobre o caso `CA<atividade>-NN`, numa
  atividade `4321-backend`: o `cruzar` fecha, e o caso a mais na prosa continua
  sendo pego.

## 3.9.0 — 07/12/2026

**Mutação como portão, e a trilha recomendada pelo tamanho.**

- **Mutação como portão.** Nova chave `[gates] mutacao`, por exemplo
  `npx stryker run --incremental` com `thresholds.break` no config do Stryker.
  O `break` é o que faz o comando sair com erro abaixo da nota; sem ele o
  portão nunca fica vermelho.
  - Ela entra em `ORDEM_DOS_GATES` por último, porque é a mais lenta.
  - O step 8 a roda com os outros portões. Vermelha, ela segura o 8→9 como
    qualquer gate, mesmo com `--forcar`.
  - A frente de qualidade lê `gate:mutacao`:
    - vermelho: cada sobrevivente vira um achado de procedência `execução`;
    - verde: prova só o que a ferramenta mutou, e a mutação de comportamento
      continua à mão;
    - não declarado: a mutação à mão de sempre.
  - Sem a chave, nada muda.
- **Por quê.** A mutação à mão é a prova mais forte da frente de qualidade
  (cinco mutações que deixaram 1582 casos verdes), mas dependia de a frente
  lembrar de fazê-la. Declarada, ela vira o mesmo portão mecânico do lint.
- **Trilha pelo tamanho.** O step 1 recomenda a trilha pelo que a demanda é:
  - bug confirmado ou ajuste pontual sem tela nova → `curta`, sem SDD;
  - mudança de contrato, de modelo de dados ou de mais de um módulo →
    `sistema`;
  - feature nova ou análise de negócio a revisar → `completa`.

  O risco sobe a trilha e nunca a desce. Na dúvida, recomenda a menor e diz o
  que a faria subir. É a maior decisão de custo da atividade: a `completa` num
  ajuste de uma linha gasta a cota de uma feature.
- **Testes.** O `test_smoke` declara `mutacao` antes do `lint` no arquivo e
  confere que ela roda depois. Confere também que, vermelha, ela é nomeada,
  deixa o sobrevivente no log e segura o 8→9. O `test_package` confere a
  ordem, o exemplo, a frente de qualidade, o `test-honesty.md` e a
  recomendação do step 1.

## 3.8.0 — 07/12/2026

**Formato de passagem: o que o step 3 entrega ao 8 e ao 9 para modelo ler.**

- **O que mudou.** Nova chave de projeto `[handoff] formato`, `prosa` (padrão,
  nada muda) ou `estruturado`. No `estruturado`:
  - o step 3 escreve a SDD em prosa como sempre, para o portão humano, e
    também `<id>-passagem.toml` no formato `kiwami-handoff/1`, registrado como
    artefato `--tipo passagem`. O arquivo tem requisitos, decisões com o porquê
    obrigatório, mudanças por arquivo, casos com Dado/Quando/Então e perguntas.
  - O `avancar` que sai do step 3 roda o `lint` da passagem e o `cruzar`: todo
    CT/CA da prosa existe na passagem, e o contrário. Se não fecham, a saída é
    recusada. Duas fontes só valem se dizem o mesmo, e a deriva entre elas é o
    risco que o modo traz.
  - O step 8 lê `handoff.py ler <passagem> --para dev` e gera o contrato de
    casos da passagem (`matrix.py casos gerar --sdd <passagem>`).
  - O step 9 passa a cada frente só a fatia dela. A segurança recebe só o que
    toca superfície de risco. O runtime recebe só os casos de integração e e2e.
  - A volta de correção escreve um delta (`base`, `status`), e o `juntar`
    produz a versão cheia.
- **A ferramenta.** `tools/handoff/handoff.py` tem os comandos `lint`,
  `cruzar`, `ler --para`, `render`, `juntar` e `medir`. O `lint` recusa:
  - campo, seção ou vocabulário fora do esquema;
  - referência que não resolve, ou requisito sem caso;
  - decisão sem porquê;
  - texto acima do limite, ou código colado;
  - pergunta que bloqueia.

  A especificação está em `references/handoff-format.md`.
- **Por quê.** A SDD de sistema é lida uma vez por quem a escreve e sete vezes
  depois. Prosa não tem fatia: cada frente pagava o documento inteiro, e o
  contexto acumulado é o que a cota queima.
- **O que não está medido.** A economia de ponta a ponta ainda não foi medida:
  ninguém comparou o step 8 lendo a fatia com ele lendo a prosa. Fica declarada
  como experimento. O `medir` reporta bytes, não tokens.
- **Testes.** O novo `tools/handoff/test_smoke.py` cobre:
  - as regras do lint, as fatias por papel e o render determinístico;
  - a ida e volta do TOML e o delta;
  - o contrato de casos gerado da passagem e o `conferir-testes`;
  - o aviso no `artefato` e a recusa na saída do 3, inclusive pelo `cruzar`.

  O `test_package` confere que o tipo, a especificação, os papéis e as skills
  andam juntos.

## 3.7.0 — 07/12/2026

**Perfil de cota: a máquina decide quanto o fluxo gasta.**

- **O que mudou.** Nova chave `[cota] perfil`, `padrao` ou `enxuto`, lida só
  na camada da máquina ou na da organização (`configure.py definir cota.perfil
  enxuto --maquina`; `KIWAMI_PERFIL_COTA` vence para uma janela). Sem ela, nada
  muda. O `enxuto` faz duas coisas:
  - o step 8 dispara em Sonnet, e a linha `disparo:` diz que foi o perfil;
  - o step 9 escolhe as frentes pelo risco do step 1. No risco alto rodam
    todas. No padrão rodam `code`, `quality` e `security`, mais `runtime` se a
    trilha especificou tela. No baixo rodam `code` e `quality`. A de negócio
    sai quando a de SDD também roda.
  - O `avancar` para o 9 e o `status` imprimem quem sai e por quê, e o
    histórico grava na nota da mesma entrada. Quem sai vira `nao-coberta` com
    o motivo, e o dossiê pode trazer uma frente de volta, nunca tirar outra.
- **Por quê.** Numa máquina de plano pessoal a cota semanal acabava em dois
  dias. A medição de 21 dias deu 83% do custo em Opus, 65% em subagentes e 40%
  em escrita de cache. O step 3, o consolidador do 9 e as frentes ficam em
  Opus: são eles que tornam seguro o Sonnet do 8. O step 1 e a janela mestra
  ficam em Sonnet, não Haiku: custam pouco e operam git e board.
- **Testes.** O `test_smoke` cobre o perfil na máquina, na variável e
  declarado no projeto (onde é ignorado), o valor desconhecido (que avisa e
  vale `padrao`), as frentes por risco, e o `avancar`/`status` ponta a ponta,
  conferindo que a marca não cria linha nova no histórico. O `test_package`
  trava `MODELO_NO_ENXUTO == {8: "sonnet"}`.

## 3.6.0 — 03/12/2026

**Interfone: o plantão pode acordar com toda mensagem.**

- **O que mudou.** Com `"plantao_acorda": "tudo"` no `~/.interfone/config.json`
  (ou `INTERFONE_PLANTAO_ACORDA=tudo` no ambiente), o `esperar --plantao` acorda
  também com a mensagem informativa, e não só com pergunta, urgência ou
  resposta. Sem a chave, nada muda.
- **Por quê.** Em 03/12/2026 um pedido de trabalho chegou de outra janela sem
  `--requer-resposta` e ficou parado até a pessoa voltar a digitar. Quem recebe
  preferiu ser acordado a depender de quem envia marcar a mensagem.
- **Testes.** O `test_smoke` arma um plantão com a opção e confere que a
  informativa o acorda; o caso de sempre, sem a opção, continua provando que
  ela não acorda.

## 3.5.1 — 02/12/2026

**Interfone: o `esperar` não morre calado.**

- **O defeito.** Encerrado por sinal, o `esperar` saía sem uma linha. Em
  02/12/2026 a espera de uma janela foi morta por fora, por um `pkill` largo
  demais rodado em outra janela durante um teste, e terminou com saída vazia. A
  janela só soube pela falha da tarefa, e nada dizia que era para rearmar. A
  sugestão da correção veio da própria janela, pelo interfone.
- **A correção.** Com `SIGTERM`, `SIGINT` ou `SIGHUP`, o `esperar` (plantão,
  `--responde-a` ou comum) imprime o sinal e a receita para rearmar antes de
  sair; o plantão continua soltando o posto. `SIGKILL` não dá para tratar, e
  esse caso segue coberto pelo posto de pid morto, que o próximo plantão toma.
- **Testes.** O `test_smoke` encerra um plantão com `SIGTERM` e um `esperar`
  comum com `SIGHUP`, e confere a linha e a receita. Os dois reprovam com o
  código da 3.5.0.

## 3.5.0 — 02/12/2026

**Interfone: plantão — uma espera por janela, que só acorda pelo que pede ação.**

- **O problema.** A regra da 3.1.0 ("só arme o `esperar` com `--responde-a`")
  acabou com o vigia que acordava a janela para dizer "nada", mas a deixou
  surda entre dois prompts: a pergunta de outro papel, que não responde a nada
  desta janela, esperava a pessoa voltar a digitar. A proposta do meio-termo
  veio de uma janela vizinha pelo próprio interfone.
- **`esperar --plantao`.** Em segundo plano, termina só com pergunta
  (`requer_resposta`), urgência ou resposta a uma mensagem desta janela. O
  informativo, e o que a janela já viu num prompt, ficam para o hook.
- **Um plantão por janela.** O posto mora em `_esperas/<sessao>.json`, criado
  de forma exclusiva; pid na mesma máquina, `visto_em` de outra. O segundo
  plantão da mesma janela sai na hora. Posto de processo morto é tomado, e o
  plantão solta o posto ao acordar, ao vencer e por sinal.
- **Duas janelas do mesmo papel não acordam as duas.** A mensagem do papel é
  do plantão vivo mais antigo, que a reivindica em `_esperas/_acordou/`; os
  outros a põem na linha de base.
- **Quem diz para armar.** `entrar`/`registrar` imprimem a receita; o hook de
  início a repete enquanto não houver plantão vivo; o de mensagem lembra uma
  vez por sessão. `enviar --requer-resposta` diz que o plantão já cobre a
  resposta, quando há um. Ao acordar, o plantão imprime a receita para rearmar.
- **Testes.** O `test_smoke` cobre: informativa não acorda; pergunta, urgência
  e resposta acordam; segundo plantão recusado; posto solto ao acordar e por
  sinal; posto de pid morto tomado; o mais antigo de dois acorda e o outro
  segue; a receita no início e o lembrete único. Com o código da 3.4.1, o
  teste trava no segundo plantão, que não é recusado.

## 3.4.1 — 01/12/2026

**Interfone: subagente não recebe a caixa da janela.**

- **O defeito.** Um subagente chega aos hooks com o mesmo `session_id` da
  janela, e o harness dispara `SessionStart` dentro dele quando o contexto
  dele compacta. O hook tratava o subagente como a janela: entregou a ele a
  mensagem nova e a marcou como anunciada. No prompt seguinte a janela só via
  "1 não lida(s) — já listadas nesta sessão", de uma mensagem que nunca viu
  listada. Aconteceu em 01/12/2026 com o subagente do step 8 de uma janela e
  uma mensagem vinda de outro papel. O mesmo caminho daria baixa da janela no fim
  de um subagente.
- **A correção.** O hook se cala quando a entrada traz `agent_id`, ou quando
  o `transcript_path` está em `subagents/`: não entrega, não marca, não dá
  baixa. O `test_smoke` simula a compactação do subagente e o fim dele, e
  reprova sem a guarda.

## 3.4.0 — 27/11/2026

**Config em camadas, segunda parte: o que é do computador mora na máquina.**

- **Limites da fila em `[recursos.memoria]`.** Os seis números do portão e da
  vigia (`swap_ativo_mb_s`, `folga_min_pct`, `swap_teto_gb`, `vigia_s`,
  `swap_crescimento_gb`, `folga_critica_pct`) podem morar na camada da
  máquina, com o nome da variável sem o `KIWAMI_`. A variável de ambiente
  continua vencendo. A seção **só** é lida na máquina ou na organização:
  a fila é uma por máquina, e um projeto com régua própria faria duas suítes
  na mesma fila serem julgadas por limites diferentes. Valor que não é
  número, ou config da máquina quebrado, avisa e vale o padrão: a fila nunca
  morre por config. `KIWAMI_SWAP_FORCAR` não tem chave.
- **O token do Figma segue a pasta da máquina.** `figma.py` e a detecção de
  capacidade procuram o `figma-token` em `$KIWAMI_CONFIG_DIR` quando ela é
  definida, pela mesma função do `config.py`. Sem a variável, o lugar é o de
  sempre (`~/.config/kiwami-ai-flow/`).
- **Workers na máquina.** O `otimizar` do `/kiwami-config` lê o
  `max_workers_teste` de todas as camadas e propõe gravar na máquina, com o
  `definir ... --maquina` novo. Só propõe no projeto quando o projeto já
  declara o número, porque ali ele vence. A camada da máquina nasce só com o
  cabeçalho e a chave pedida, sem copiar o exemplo.
- **`max_workers_teste` vem comentada no exemplo.** Declarada, todo projeto
  novo dizia 2 e escondia o número da máquina. O padrão continua 2. Projeto
  que já tem a linha ativa segue com o próprio valor; apagá-la passa a valer
  o da máquina.
- **`definir` recusa no projeto a chave que só a máquina lê**, e diz para
  usar `--maquina`, sem tocar o arquivo.

## 3.3.0 — 26/11/2026

**Config em camadas: organização, máquina e projeto.**

- **O defeito.** Só existia o `.agents/config.toml` de cada projeto. O que é da
  empresa ou da pessoa (marca, fornecedor, ajustes do computador) precisava ser
  repetido em cada repositório, e commitado lá. Um projeto que não repetia
  ficava sem: os PDFs de um deles saíam sem logo nem capa, mesmo com a marca
  nesta máquina, porque nada apontava para ela.
- **As camadas.** O `config.py` junta, chave por chave, a organização
  (`$KIWAMI_ORG_CONFIG` ou `~/.config/kiwami-ai-flow/organizacao.toml`), a
  máquina (`~/.config/kiwami-ai-flow/config.toml`) e o projeto, que vence e
  continua sendo o único obrigatório. Todas as ferramentas que leem por
  `obter` herdam as camadas sem mudança. Vazio (`""`, `[]`) não declara: o
  `logo = ""` que o exemplo deixa no projeto não apaga a marca da máquina.
- **Caminho vale a partir de quem o declara.** `logo`, `capa` e
  `marca_cabecalho` declarados numa camada de fora são relativos à pasta
  daquela camada. No projeto, continuam relativos à raiz do repositório.
- **`config.py ver [chave]`.** Lista as camadas, cada chave efetiva e de qual
  camada ela veio.
- **O doutor confere o config juntado**, e não só o arquivo do projeto, e diz
  no cabeçalho quais camadas de fora estão valendo.
- **Nenhum teste lê o `~/.config` de verdade.** Cada `test_*.py` aponta
  `KIWAMI_CONFIG_DIR` para uma pasta vazia, e o `test_package.py` reprova o
  arquivo de teste que não aponta.
- **Ainda não.** O token do Figma e os limites do swap (`KIWAMI_SWAP_*`,
  `KIWAMI_FOLGA_*`, `KIWAMI_VIGIA_S`) continuam lidos como antes; passam para a
  camada da máquina na segunda parte. `briefing.py` e `already_exists.py`
  leem o arquivo do projeto direto, e só chaves de projeto (`gates`, `docs`,
  `stack`).

## 3.2.4 — 03/12/2026

**Interfone: subagente não recebe a caixa da janela.**

- **O defeito.** Um subagente chega aos hooks com o mesmo `session_id` da janela
  que o abriu, e o harness dispara `SessionStart` (source `compact`) dentro dele
  quando o contexto dele compacta. `hook()` não os diferenciava: entregava ao
  subagente a mensagem nova da caixa e a gravava em `anunciadas/`. No prompt
  seguinte, a janela via só "já listadas nesta sessão" de uma mensagem que nunca
  viu. Pelo mesmo caminho, o `SessionEnd` de um subagente daria baixa da janela.
  Visto em 01/12/2026, com um subagente do step 8.
- **A correção.** `hook()` sai sem fazer nada quando a entrada traz `agent_id` ou
  quando o `transcript_path` está numa pasta `subagents/`, antes de ler o
  registro. O teste reproduz as duas formas e falha sem a guarda. O
  `INTERFONE.md` ganha esse parágrafo e o aviso de que a janela parada não
  acorda sozinha: quem precisa disso deixa um `interfone esperar` em segundo plano.

## 3.2.3 — 29/11/2026

**O README mandava criar o venv do PDF no caminho que o pacote não usa.**

- **O defeito.** O pacote lê o interpretador em `~/.cache/kiwami-ai-flow/venv`
  (`install.sh`, `generate.py`), mas o README mandava criar em
  `~/.cache/elcamargo-flow/venv`. Quem seguisse o texto via "reportlab ausente"
  em todo `install.sh`, sem saber por quê. O README também chamava a pasta da
  instalação por cópia de `elcamargo-flow/`, nome que as skills não procuram.
- **O que mudou.** Só documentação: o caminho do venv (com `pypdfium2`), a nota
  de que no Windows o interpretador fica em `Scripts\python.exe`, o nome certo da
  pasta e o `/kiwami-config` na instalação por cópia, e a frase do `fila`
  sobre não mexer no `settings.json`.
- **O que não muda.** Nenhum código.

## 3.2.2 — 28/11/2026

**O relatório que o step anexa ao card saía sem a empresa que assina.**

- **O defeito.** Só o layout `especificacao` lia `[documento.fornecedor]`. O
  `relatorio` — o que os steps 2, 3, 6 e 9 anexam ao
  card — tinha como rodapé o texto livre do front matter, e nenhuma skill o
  preenche. Resultado: o PDF saía sem razão social e sem CNPJ, e nada avisava.
- **O que mudou.** A razão social e o CNPJ do config viram o rodapé padrão do
  `relatorio`. A ordem é `--rodape` › `rodape:` do front matter ›
  `[documento.fornecedor]`: quem escolhe o próprio rodapé o mantém. Sem razão
  social o PDF sai como saía, e fora de um projeto, sem config, o gerador não
  falha.
- **O teste.** Nove checagens em `tools/kiwami-report/test_smoke.py`: o
  padrão aparece, `--rodape` e o front matter o vencem, sem config nada é
  inventado, e CNPJ sem razão social não vira rodapé solto.
- **O que não muda.** Razão social, CNPJ e endereço continuam fora deste
  repositório: moram no `config.toml` de cada projeto.

## 3.2.1 — 26/11/2026

**Interfone: pronto para o teste em pasta de rede com duas maquinas.**

- **`test_rede.py`.** Duas ou mais maquinas, cada uma rodando o teste na mesma
  pasta compartilhada, se encontram por arquivos e disputam ao mesmo tempo
  registro, travas, mensagens grandes (com a caixa varrida durante a escrita),
  grupo de consumidores, topologia e baixas. A lider escreve um `RELATORIO.md`
  com montagem, relogios e o que passou. `--simular` roda duas maquinas nesta, e
  o `test_smoke.py` passou a rodar essa simulacao. Uma copia com a trava
  exclusiva sabotada reprova — o teste pega o que diz pegar. O teste num
  compartilhamento real ainda nao rodou.
- **O que a rede faz e o disco nao.** Rename por cima de arquivo aberto por outro
  cliente SMB pode ser recusado: a escrita tenta de novo por ate' ~1 s e nunca
  deixa temporario. A porta da topologia passou de 50 tentativas (~1 s) para
  10 s de prazo com espera sorteada, porque em rede cada volta custa mais.
  `INTERFONE_MAQUINA` da' nome a maquinas com o mesmo hostname de fabrica.

## 3.2.0 — 26/11/2026

**Interfone: pasta em rede com varias maquinas podia perder registro, decisao ou trava.**

- **O defeito.** O registro, as decisoes e as travas eram tres JSON unicos, e
  toda escrita era *ler, alterar, regravar* sob uma trava de pasta cuja idade se
  media pelo relogio de cada maquina. Com a pasta compartilhada entre
  computadores de relogios diferentes, duas maquinas podiam ambas tomar a trava
  por velha, e a ultima a gravar apagava a escrita da primeira — sem erro.
- **A correcao: um escritor por arquivo.** `_sessoes/<papel>/<sessao>.json`,
  `_decisoes/<sessao>.json` e `_travas/<recurso>.json`. Cada janela so' escreve o
  que e' seu; travar e' criar o arquivo com exclusividade (`O_CREAT|O_EXCL`,
  atomico em disco local, SMB e NFS); toda escrita — inclusive a de mensagem —
  vai para um temporario e e' renomeada, entao ninguem le' arquivo pela metade.
  Arquivo alheio ilegivel conta como ausente. So' o `topologia.json`, que muda
  por acao humana, segue sob trava de pasta, agora medida pelo relogio do disco.
- **Migracao sozinha, uma vez.** Os tres JSON antigos viram as pastas novas e
  ficam como `<nome>.json.migrado-3.2.0`; nada e' apagado.
- **Teste.** Doze janelas registrando em paralelo nao perdem nenhuma; oito
  sessoes disputando a mesma trava deixam exatamente uma vencedora; temporario
  de outra maquina na caixa e' ignorado; trava de topologia velha e' retomada e
  a fresca, respeitada; os JSON da 3.1.0 migram com o arquivo novo valendo mais.
  O teste num compartilhamento SMB real, com dois computadores, fica para a
  etapa seguinte.

## 3.1.0 — 26/11/2026

**Interfone: a janela parava de trabalhar para dizer que nao havia mensagem.**

- **O defeito.** O vigia permanente era um `Monitor` rearmado por rotina. O
  `Monitor` tem teto de 30 minutos, e cada estouro acorda a janela — um turno
  inteiro, pago com o contexto acumulado — para dizer *"a caixa segue sem
  mensagem nova"*. Uma tarde de espera virava dezenas de turnos vazios.
- **A correcao: `interfone esperar`.** So' termina quando a mensagem chega: a
  primeira nova do papel ou, com `--responde-a <id>`, a resposta aquela pergunta.
  Encerra tambem se a janela sair do registro, e tem teto (`--max`, um dia). Usa
  `fs.watch` com varredura de reserva a cada 30 s, que e' o que funciona em pasta
  de rede. Roda como tarefa de fundo, que acorda uma vez; nunca como `Monitor`.
  Quem envia com `--requer-resposta` recebe a receita pronta.

**Interfone: janela nova herdava a caixa inteira como nao lida.**

- **O defeito.** Os lidos eram por janela. Uma janela nova do papel `ai-flow`
  acusava 34 pendentes quando so' uma ainda pedia algo — as outras 33 ja' tinham
  sido lidas ou respondidas por janelas irmas. Pendencia que nao e' pendencia
  ensina a ignorar a linha do interfone.
- **A correcao: a mensagem e' tratada pelo papel** (*consumer group*). Ler uma
  informativa, responder com `--responde-a` ou rodar `interfone feito` grava
  `<papel>/feitas/<id>.json` (criado com `wx`, um escritor por arquivo, sem
  trava) e a mensagem some da caixa de todas as janelas do papel. Mensagem com
  `requer_resposta` nao se fecha com `ler`. O historico se reconstroi uma vez a
  partir dos lidos e das respostas existentes. Medido numa copia do canal: 34 → 1.
- **Vencida.** Em aberto ha mais de 7 dias deixa de ser listada e vira uma linha
  de contagem, anunciada uma vez. Nada e' apagado: `caixa --todas` ainda mostra.
- `status` diz `TRATADA pelo papel` ou `em aberto`; `arquivar` nao pede
  `--forcar` para mensagem tratada.

## 3.0.1 — 25/11/2026

**Interfone: a janela viva sumia do registro, e so' as mortas apareciam.**

- **O defeito.** O `SessionEnd` (fechar a janela, fechar o app, `/clear`) tira
  a sessao do `sessoes.json`, mas a decisao `entrou` fica. A janela reaberta
  continuava recebendo a caixa pelo hook e nunca voltava ao registro: o sinal
  de vida so' renovava quem ja estava la'. Resultado: `quem` dizia "ninguem
  registrado" para uma sessao que recebia mensagem, e o `status` listava como
  destinatarias as FRIAS de janelas mortas por crash, que nunca davam baixa.
- **A correcao.** O hook de mensagem e a `caixa` recolocam no registro quem
  entrou, e o `visto_em` passa a medir o ultimo prompt. Registro sem sinal ha
  mais de 3 dias e' podado.
- **Colisao de nome.** Dois caracteres de id hexadecimal sao 256 nomes, e duas
  janelas do mesmo repositorio ja dividiam nome, caixa e baixa. A decisao
  guarda o id da janela; se o nome curto e' de outro id, a nova usa quatro
  caracteres. Os nomes existentes nao mudam.
- `tools/interfone/test_smoke.py` ganhou os tres casos; os sete testes novos
  reprovam a 3.0.0.

## 3.0.0 — 25/11/2026

**O pacote passa a se chamar Kiwami AI Flow** (極み, "o ápice") e nasce num
repositório novo, sem o histórico anterior.

Quebra compatibilidade de nome, e só de nome:

| Antes | Agora |
| --- | --- |
| plugin `<antigo>-ai-flow@<antigo>` | `kiwami-ai-flow@kiwami` |
| skills e agents `<antigo>-*` | `kiwami-*` |
| variáveis `<ANTIGO>_*` | `KIWAMI_*` |
| `tools/<antigo>-report` | `tools/kiwami-report` |
| `.<antigo>/` no projeto | `.kiwami/` |

O formato do `config.toml`, os arquivos de atividade e os subcomandos não
mudaram.

- **A marca é da organização, não do pacote.** O gerador de PDF não traz logo,
  foto nem nome de fornecedor. Quem gera declara em `[documento.fornecedor]`:
  `nome`, `razao_social`, `logo`, `capa` e `marca_cabecalho`, com caminhos
  relativos à raiz do projeto. Sem eles, a capa sai com o fundo navy e sem
  logo, e o documento sai assim mesmo.
- **Nenhum dado de cliente ou de pessoa viaja no pacote.** Os casos medidos
  que justificam cada regra continuam no código, com os projetos anonimizados
  (`acme-portal`, `acme-app`, `globex-gateway`). Exemplos e testes usam
  `exemplo.test` e nomes fictícios.
- **Distribuição por zip.** O README traz a instalação de uma máquina a partir
  do zip, sem repositório hospedado.
