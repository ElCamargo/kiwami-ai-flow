# interfone

O canal entre sessoes de IA. Substitui o `canal.mjs`, que continua funcionando
enquanto as outras frentes nao migram.

    node interfone.mjs                     # a ajuda inteira

## Por que ele existe

O `canal.mjs` foi desenhado para **uma sessao por papel**. Em 09/09/2026 duas
sessoes assumiram o papel `app` ao mesmo tempo, e tres defeitos apareceram
no mesmo dia:

| | O que acontecia | O que o interfone faz |
| --- | --- | --- |
| **Leitura destrutiva** | `ler` movia o arquivo para `_lidos`. **O primeiro leitor consumia a mensagem e o segundo nunca a via** — sem erro, sem rastro | `ler` **imprime e marca**. A marca e' por sessao, num arquivo proprio de cada uma. Arquivar virou ato deliberado, e **recusa** enquanto alguem nao leu |
| **Um registro por papel** | O `atalho:` nomeava a sessao errada com confianca | `_sessoes/<papel>/` guarda **um arquivo por sessao**, com `visto_em`. `enviar` diz quantas sessoes ha' no destino e **quais estao frias** |
| **Sem endereco de sessao** | O jeito de dizer "isto e' para o chat-mobile" era escrever na linha de assunto, em prosa que a ferramenta nao le' | `--para-sessao`. Quem divide o papel ainda ve' com `--todas`: saber o que o outro recebeu importa |

E um quarto, que era ausencia e nao defeito: **nada tocava**. Uma mensagem ficava
horas ate' alguem lembrar de olhar.

## Como uma janela entra — e por que isso deixou de depender de memoria

Ate 09/09/2026 a ferramenta morava numa pasta solta, fora de todo
repositorio, e **nada em lugar nenhum a mencionava**. Uma sessao inteira do
`ai-flow` trabalhou um dia sem saber que ela existia. A causa nao foi
desatencao: nao havia o que ler.

Hoje o harness pergunta sozinho. Tres hooks globais, em `~/.claude/settings.json`:

| Evento | O que acontece |
| --- | --- |
| `SessionStart` | descobre o papel do repositorio e **manda o assistente perguntar** se voce quer entrar |
| `SessionStart` (ja dentro) | sem plantao vivo, imprime a receita do `esperar --plantao` (3.5.0) |
| `UserPromptSubmit` | entrega as mensagens novas, e renova o sinal de vida |
| `SessionEnd` | da baixa da sessao |

**O papel vem de tres lugares, nesta ordem:** `.interfone.json` na raiz do
repositorio (a decisao explicita), o `repositorio` de cada papel no
`topologia.json` (a inferencia — os repos ja mapeados nao precisam de arquivo
nenhum), e por ultimo voce, respondendo a pergunta. Quando voce responde,
`entrar` **grava o arquivo**, e a janela seguinte ja entra sabendo.

    interfone entrar                  # o papel vem do repositorio
    interfone entrar <papel>          # entra num papel que ja existe, e grava
    interfone entrar <papel> --novo   # cria o papel, com este repo como casa
    interfone recusar                 # nao nesta janela, e nao pergunte de novo
    interfone ligar <a> <b> --mao-dupla   # quem pode falar com quem

## O que ele NAO faz, e nao vai fazer

**Ele nao toca, e o hook nao pergunta.** Arquivo em pasta nao acorda ninguem, e
hook imprime — nao abre dialogo. A pergunta e' feita pelo **assistente**, a
partir do texto que o hook injeta no contexto: isso e' conselho, e conselho
falha. A defesa e' o lembrete **voltar a cada mensagem** enquanto nao houver
decisao gravada, entrar ou recusar. Assim o esquecimento custa uma mensagem, e
nao a sessao inteira.

A **entrega da caixa**, essa sim, e' mecanismo: chega a cada mensagem sua, sem
ninguem lembrar de rodar nada. **So' a cada mensagem sua:** a janela parada nao
acorda quando chega coisa nova. Quem precisa acordar sozinha deixa um
`interfone esperar` em segundo plano (ver "Esperar resposta").

**Subagente nao e' a janela (3.4.1).** Um subagente chega aos hooks com o mesmo
`session_id` da janela que o abriu, e o harness dispara `SessionStart` dentro
dele quando o contexto dele compacta. Em 01/12/2026 isso entregou ao subagente
do step 8 uma mensagem que era da janela, e a marcou como anunciada: no prompt
seguinte a janela so' viu "ja listadas nesta sessao". Hoje o hook se cala
quando a entrada traz `agent_id` (ou o transcript esta' em `subagents/`): nao
entrega, nao marca, nao da baixa.

**A janela parada nao acorda quando chega coisa nova.** A entrega acontece no
proximo prompt, e sem prompt nao ha entrega. Quem precisa acordar sozinha deixa
um `interfone esperar` em segundo plano.

**Subagente nao e' a janela (3.2.4).** Um subagente chega aos hooks com o MESMO
`session_id` da janela que o abriu, e o harness dispara `SessionStart` (source
`compact`) dentro dele quando o contexto dele compacta. Sem distinguir os dois, o
hook entregava a mensagem nova ao subagente e a gravava em `anunciadas/` — e a
janela, no prompt seguinte, so' via "ja listadas nesta sessao" de algo que nunca
viu. Pelo mesmo caminho, o `SessionEnd` de um subagente daria baixa da janela. O
harness poe `agent_id` na entrada de todo hook que roda num subagente (na janela
principal o campo nao existe), e o transcript dele fica numa pasta `subagents/`:
qualquer um dos dois sinais faz o hook calar, antes de ler o registro.

**Registrado sem entrega e' pior que nao registrado** — parece que alguem esta'
escutando. Era o estado de toda sessao antes destes hooks.

### Anunciar nao e' ler, e confundir os dois custava contexto em todo turno

O hook listava **tudo que a sessao nao tinha aberto com `ler`**. Mas nao se le'
tudo que chega: mensagem de outro assunto fica pendente de proposito, e voltava
listada por extenso **a cada turno, para sempre**.

Medido no `acme-app` em 18/09/2026: **34 despejos, 567.401
bytes**, repetindo as **mesmas onze mensagens de 15/09** — tres dias velhas,
varias ja' resolvidas. O harness injeta ~2 KB de previa por despejo, entao foram
uns **68 KB de contexto** gastos em repeticao pura, numa conta que estourava
limite semanal.

Agora ha **dois** conjuntos por sessao, e eles respondem perguntas diferentes:

| conjunto | responde | quem grava |
| --- | --- | --- |
| `<papel>/lidos/<sessao>.json` | *ela abriu esta mensagem?* | o `ler` |
| `<papel>/anunciadas/<sessao>.json` | *ela ja' viu esta mensagem listada?* | o hook |

O primeiro continua sendo o que o `status` e o `arquivar` consultam — **anunciar
nunca conta como ter lido**, senao `arquivar` passaria a esconder mensagem que
ninguem abriu.

O que o hook imprime agora:

- **chegou coisa nova** — lista as novas por extenso, e resume o resto numa
  linha: `(+149 nao lida(s) ja listada(s) antes, 27 URGENTE(S) — interfone caixa …)`;
- **nada novo** — **uma** linha, com a contagem e os urgentes. Medido no mesmo
  caso: de **28.756 bytes para 153**.

**A linha nao some quando nao ha novidade**, e isso e' escolha: a sessao continua
com mensagem nao lida, e esquecer disso e' pior que uma linha por turno.

**O arquivo se poda sozinho** — grava-se a lista das pendentes de agora, entao id
lido ou arquivado sai na passada seguinte sem ninguem limpar nada.

**E ele falha para o lado barulhento, de proposito.** A leitura dele nao passa
pelo `lerJson`: aquele chama `erro()`, e `erro()` em modo hook faz
`process.exit(0)` — saida de processo **nao e' excecao**, entao `try/catch` em
volta nao pega nada. Com um arquivo corrompido de proposito o hook morria calado,
**zero linhas, canal mudo**. Medido, e consertado: hoje um arquivo ilegivel faz
tudo voltar a ser inedito, o hook lista tudo, e o arquivo se regrava bom na mesma
passada. Uma conveniencia de contexto nao pode ter poder de derrubar a entrega
de mensagem.

**Nao ha tipos de canal**, e a ausencia e' escolha: tres caixas viram tres
lugares para esquecer de olhar. O que existe e' **destino** (papel ou sessao) e
**prioridade** (`--urgente`).

## A caixa e' do papel, e nao da janela (3.1.0)

Ate' a 3.0.1 cada janela tinha os proprios lidos. Uma janela nova do mesmo papel
nascia com a caixa inteira como *nao lida* — e o papel `ai-flow` acusava **34
pendentes** no dia em que so' **uma** ainda pedia algo. Medido em 25/11/2026 numa
copia do canal: das 34, 33 ja tinham sido lidas ou respondidas por janelas irmas.

Agora vale a regra de um *consumer group*: **a mensagem e' tratada pelo papel**, e
uma vez tratada some da caixa de todas as janelas dele.

    <papel>/feitas/<id>.json    { "como": "leu" | "respondeu" | "feito", "por": <sessao>, "em": ... }

| como a mensagem e' tratada | quando |
| --- | --- |
| `leu` | `ler` de mensagem **sem** `requer_resposta` — informativa, ler basta |
| `respondeu` | `enviar --responde-a <id>` por qualquer janela do papel |
| `feito` | `interfone feito <papel> <id>` — tratada por fora, sem resposta escrita |

**Mensagem que pede resposta nao se fecha com `ler`.** O `ler` avisa que ela segue
aberta e diz como fechar. Fechar por engano custaria uma pergunta sem resposta, e
isso e' pior que uma linha a mais.

O arquivo e' criado com `wx` — **um escritor por arquivo, sem trava**. Duas janelas
tratando ao mesmo tempo nao corrompem nada: a segunda so' descobre que a primeira
chegou antes.

**O historico e' reconstruido uma vez.** Papel sem `feitas/` ganha a pasta na
primeira consulta: lida por qualquer janela do papel e sem pedido de resposta,
ou respondida por alguem, conta como tratada. O resto continua aberto.

`caixa` mostra so' o que esta' em aberto; `caixa --todas` mostra tudo, com
`[tratada: como por quem]`. O `status` diz `TRATADA pelo papel` ou `em aberto`, e
o `arquivar` nao pede `--forcar` para mensagem tratada.

### Vencida: sem tratamento ha mais de 7 dias

Mensagem em aberto ha mais de 7 dias **nao e' apagada nem movida** — deixa de ser
listada e vira **uma linha de contagem**, anunciada **uma vez** e depois calada:

    [interfone] nada recente em "app".
      (+40 vencida(s), sem tratamento ha mais de 7 dias — interfone caixa app --todas --sessao <s>)

E' o *dead-letter* de um broker, sem mover arquivo: quem quiser tratar ainda acha
com `caixa --todas`, e a caixa do dia a dia fala so' do que e' recente.

## Travas — e isto nao e' mensagem

*"Estou nesta branch ate' devolver ao step 9"* nao e' recado: e' **estado**.
Mensagem se le' uma vez e esquece; estado se **consulta antes de agir**.

    interfone travas                       # ANTES de encostar em qualquer coisa
    interfone travar app doc/x "ate devolver ao step 9"
    interfone destravar doc/x

`travar` **recusa** recurso que ja' e' de outra sessao, dizendo quem, desde
quando e por que. A colisao de 09/09 — duas sessoes na mesma atividade, e um
worktree deixado no scratchpad de uma sessao alheia — teria sido evitada por uma
consulta de tres segundos.

`travas` marca como **orfa** a trava cuja sessao nao esta mais registrada.

Desde a 3.2.0 cada trava e' **um arquivo** em `_travas/`, e travar e' criar esse
arquivo de forma exclusiva: se duas sessoes tentam ao mesmo tempo, o sistema de
arquivos deixa so' uma criar, e a outra recebe *"ja esta travado"*. Nao ha mais
lista para ler, alterar e regravar.

## Esperar resposta — e nunca vigia permanente (3.1.0)

    interfone esperar [<papel>] --sessao <s> [--plantao | --responde-a <id>] [--max <min>] [--intervalo <s>]

**O vigia permanente custava mais que a mensagem.** O assistente so' volta a agir
com um prompt seu ou quando uma tarefa de fundo **termina**. Um `Monitor` tem
teto de 30 minutos, e cada estouro acorda a janela para dizer *"a caixa segue sem
mensagem nova"* — um turno inteiro, pago com o contexto acumulado, para nada.
Rearmado por rotina, isso vira dezenas de turnos por dia.

O `esperar` inverte a regra: **ele so' termina quando a mensagem chega.**

- **sem `--responde-a`**, a linha de base e' o que esta' em aberto na hora: ele
  acorda com a primeira mensagem **nova** do papel;
- **com `--responde-a <id>`**, acorda so' com a resposta aquela pergunta — e na
  hora, se ela ja' chegou;
- **a janela fechada encerra a espera** (`SessionEnd` tira a sessao do registro),
  e o `esperar` nunca a repoe;
- **`--max`** (padrao 1440 min, um dia) e' o teto. Ao vencer ele sai dizendo para
  **nao rearmar por rotina**.

Por dentro: `fs.watch` na caixa, com 300 ms de folga para o arquivo terminar de
ser escrito, e uma varredura a cada `--intervalo` (padrao 30 s) — que e' o que
funciona quando a pasta esta' em rede e o evento do sistema de arquivos nao chega.
A cada 5 minutos renova o sinal de vida da sessao.

**Rode em segundo plano, como tarefa de fundo — nunca como `Monitor`.** Tarefa de
fundo acorda a janela uma vez, quando termina; e termina so' com mensagem.

**A regra pratica da 3.1.0** era: quem envia com `--requer-resposta` recebe a
receita do `esperar --responde-a`, e fora disso nao se arma espera nenhuma. Ela
deixava a janela surda entre dois prompts para a pergunta de OUTRO papel — que
nao responde a nada desta janela. A 3.5.0 a troca pelo plantao.

## Plantao: uma espera por janela, que so' acorda pelo que pede acao (3.5.0)

    interfone esperar --plantao --sessao <s>

Rodado **em segundo plano** (Bash `run_in_background`, nunca `Monitor`), o
plantao e' o `esperar` com outro criterio. Ele termina so' com:

- **pergunta** — mensagem com `requer_resposta: sim`;
- **urgencia** — `--urgente`;
- **resposta a esta janela** — `responde_a` apontando uma mensagem que ela mandou,
  mesmo que a resposta seja informativa.

**O informativo nao acorda:** fica para o hook do proximo prompt, como sempre. O
que a janela ja' viu num prompt (`anunciadas`) tambem nao.

**Para o informativo acordar tambem (3.6.0),** ponha `"plantao_acorda": "tudo"`
no `~/.interfone/config.json` (ou `INTERFONE_PLANTAO_ACORDA=tudo` no ambiente).
Vale para todas as janelas da maquina: toda mensagem nova para o papel acorda o
plantao, com a mesma regra de quem leva a vez entre duas janelas do papel. O que
a janela ja' viu num prompt continua sem acordar. Sem a chave, o criterio acima.

**Um plantao por janela.** O posto fica em `_esperas/<sessao>.json`, criado de
forma exclusiva. Na mesma maquina, o pid diz se o plantao vive; de outra, o
`visto_em`, renovado a cada 5 minutos. Um segundo `esperar --plantao` da mesma
janela sai na hora dizendo que ja ha plantao. Posto de processo morto e' tomado.
Ao acordar, ao vencer o `--max` e ao receber `SIGTERM`/`SIGINT`/`SIGHUP`, o
plantao solta o posto.

**Nenhum `esperar` morre calado (3.5.1).** Encerrado por `SIGTERM`, `SIGINT` ou
`SIGHUP` — plantao, `--responde-a` ou comum —, ele imprime o nome do sinal e a
receita para rearmar, e a janela acordada pelo fim da tarefa sabe o que fazer.
Antes saia sem uma linha, e a janela ficava surda sem saber. `SIGKILL` nao da'
para tratar: o posto fica com pid morto, e o proximo plantao o toma.

**Duas janelas do mesmo papel nao acordam as duas.** Mensagem para o papel (sem
`para_sessao`) e' do plantao vivo mais antigo, sem contar o de quem a enviou.
Quem acorda a reivindica em `_esperas/_acordou/`; os outros a poem na linha de
base. Se o mais antigo morrer antes de reivindicar, a vez passa ao seguinte.
Resposta a pergunta de outra janela do papel que esta de plantao e' dela.

**Quem diz para armar:**

- o `entrar`/`registrar` imprime a receita;
- o hook de **inicio** (abrir, retomar, compactar) a repete sempre que a janela
  que entrou nao tiver plantao vivo;
- o hook de **mensagem** a lembra **uma vez** por sessao (`_esperas/<sessao>.lembrado`,
  apagado no `sair`) — a cada prompt viraria ruido;
- o `enviar --requer-resposta` diz que o plantao ja cobre a resposta, quando ha
  um; sem plantao, da' a receita dele e a do `--responde-a`.

Ao acordar, o plantao imprime a receita para **rearmar depois de tratar**. Ao
vencer o `--max`, pede para rearmar **uma vez** — diferente do `esperar` comum,
que pede para nao rearmar. O `esperar --responde-a` continua existindo para
quem quer so' uma resposta, e nao se combina com `--plantao`.

### `semear` e o vigia antigo

O `semear` continua existindo para quem ainda usa o vigia por `caixa`, e continua
recusando semear por cima de mensagem pendente. Mas o vigia que ele alimenta e'
justamente o que a 3.1.0 aposenta: prefira o `esperar`.

## O sinal de vida se mantem sozinho

**Olhar a caixa E' o sinal de vida.** Cada `caixa` e cada prompt renovam o
`visto_em` da sessao que chamou, e o `esperar` renova a cada 5 minutos enquanto
espera — o frescor se mantem sem comando nenhum para alguem esquecer.

Antes disto toda sessao aparecia `FRIA` depois de 30 minutos, inclusive as que
estavam trabalhando, e o aviso de frescor virava ruido que se aprende a ignorar.

**Cada prompt tambem e' sinal de vida, e repoe quem foi tirado.** O `SessionEnd`
da baixa ao fechar a janela, mas tambem ao fechar o app e no `/clear`. A janela
reaberta tem o mesmo id e o mesmo nome, e a decisao `entrou` continua valendo:
ate' a 3.0.1 o hook seguia entregando a caixa a ela, mas ninguem a registrava
de novo, e ela sumia do `quem` e do `status` enquanto as FRIAS de janelas
mortas ficavam. Agora o hook de mensagem e a `caixa` recolocam no registro quem
entrou, e o `visto_em` mede o ultimo prompt.

**Registro sem sinal ha mais de 3 dias e' podado** na proxima escrita. Janela que
morre por crash nunca dispara `SessionEnd`; sem poda, ela ficava FRIA para
sempre, e o `arquivar` recusava por causa dela. Quem estiver viva e voltar a
falar e' reposta no primeiro prompt.

**Nome com colisao ganha quatro caracteres.** O sufixo de dois caracteres do id
hexadecimal da' 256 nomes por repositorio, e com 20 janelas ja e' mais provavel
colidir do que nao. A decisao guarda o id inteiro de quem a tomou; se o nome
curto ja e' de outro id, a janela nova vira `<repo>-<4 caracteres>`, e o hook
imprime o `entrar` com esse nome e o `--id`. Os nomes que ja existem nao mudam.

## Onde mora o que

| | |
| --- | --- |
| O programa | `~/.interfone/interfone.mjs` |
| O comando | `~/.local/bin/interfone` — de qualquer pasta |
| Os dados | `~/.interfone/dados/` numa instalacao nova — caixas, `topologia.json`, `_lidos/`, e desde a 3.2.0 `_sessoes/`, `_decisoes/`, `_travas/`. Quem ja tinha caixas noutra pasta continua com elas |
| Os hooks | `~/.claude/settings.json` |
| O papel do repo | `.interfone.json` na raiz dele |

**O programa mudou de lugar; os dados nao.** O `canal.mjs` e as sessoes que
estavam no ar leem aquelas pastas por caminho absoluto, e mover tudo junto
quebraria quem estava rodando. `~/.interfone/config.json` diz onde os dados
estao, e `INTERFONE_RAIZ` sobrepoe — que e' como se testa sem encostar no que
vale. O caminho antigo do programa continua funcionando: virou um repasse.

## Fluxo de um dia

    interfone entrar                                # ou responda a pergunta do inicio
    interfone travas                                # quem esta com o que
    interfone caixa app                        # o que o papel ainda nao tratou
    interfone ler app <id>                     # imprime e marca
    interfone feito app <id>                   # tratada por fora, sem resposta escrita
    echo '...' | interfone enviar app portal 'assunto que diz o que resolve'
    interfone status <id>                           # quem leu, quem nao

**Texto livre entre aspas simples.** Entre aspas duplas o shell trata a crase
como substituicao de comando, e um assunto escrito na nossa voz — *"o `avancar`
falhou"* — chega ao destino **sem a palavra**, sem erro nenhum a conferir.

A sessao vem de `--sessao` ou de `INTERFONE_SESSAO`.

## O que fica igual

Os arquivos moram onde sempre moraram — `<papel>/inbox/`, `_lidos/`,
`topologia.json`. **Nenhuma mensagem foi migrada**, e o `canal.mjs` continua
lendo e escrevendo as mesmas pastas. As duas ferramentas convivem; o que o
`interfone` acrescenta sao `_sessoes/`, `_decisoes/`, `_travas/` e `<papel>/lidos/`
(ate a 3.1.0, `sessoes.json`, `decisoes.json` e `travas.json` — ver abaixo).

O `registro.json` do `canal.mjs` fica onde esta', e o `interfone` **nao o le'
nem o escreve** — ele guarda uma sessao por papel, que e' exatamente a premissa
que quebrou.

## Pasta em rede, varias maquinas — um escritor por arquivo (3.2.0)

Ate a 3.1.0 o registro, as decisoes e as travas eram tres JSON unicos, e toda
escrita era *ler, alterar, regravar* sob uma trava de pasta. Numa maquina so',
funciona. Numa pasta em rede usada por varios computadores, nao: a trava de pasta
media a idade pelo relogio de cada maquina, e duas maquinas com relogios
diferentes podiam ambas achar que a trava da outra estava velha — e a ultima a
gravar apagava o que a primeira tinha escrito.

A 3.2.0 troca isso por **um escritor por arquivo**:

| Antes | Agora |
| --- | --- |
| `sessoes.json` | `_sessoes/<papel>/<sessao>.json` — cada janela so' escreve o seu |
| `decisoes.json` | `_decisoes/<sessao>.json` |
| `travas.json` | `_travas/<recurso>.json` — criado de forma exclusiva |

- **Travar e' criar o arquivo com exclusividade** (`O_CREAT|O_EXCL`), que e'
  atomico no disco local, em SMB e em NFS. Nao ha janela entre conferir e gravar.
- **Toda escrita vai para um temporario e depois e' renomeada.** Outra maquina
  nunca le' um JSON pela metade — nem uma mensagem pela metade, que tambem passou
  a ser escrita assim. O nome do temporario leva maquina, pid e sorteio, porque
  pid se repete entre computadores.
- **Arquivo alheio ilegivel conta como ausente**, nunca como erro: um registro
  sendo escrito do outro lado nao derruba o `quem` deste.
- **A poda apaga registro alheio velho**, e isso e' seguro: uma janela viva
  recria o seu no proximo prompt.
- **So' o `topologia.json` continua sob trava de pasta**, porque muda por acao
  humana (`entrar --novo`, `ligar`). A idade dessa trava agora e' medida pelo
  **relogio do disco** — a data de um arquivo recem-criado nele — e nao pelo da
  maquina.
- O `esperar` continua com `fs.watch`, mas em pasta de rede a notificacao pode
  nao chegar; a conferencia periodica e' o que garante.

**A migracao e' sozinha e acontece uma vez.** Na primeira execucao da 3.2.0, os
tres JSON antigos viram arquivos nas pastas novas e sao renomeados para
`<nome>.json.migrado-3.2.0` — nada e' apagado. Se um arquivo novo ja existe, ele
vale mais que o antigo. Um `esperar` da 3.1.0 que estiver rodando nessa hora
termina com *"saiu do registro"*: basta abri-lo de novo.

**Para usar de mais de uma maquina:**

1. A pasta de dados fica no compartilhamento, e **cada maquina aponta para ela**
   — `~/.interfone/config.json`, `INTERFONE_RAIZ`, ou `--dados <pasta>` na
   primeira instalacao.
2. O `repositorio` de cada papel no `topologia.json` e' um caminho **local**, que
   so' vale na maquina que o gravou. Nas outras, o repo precisa do seu
   `.interfone.json` na raiz.
3. Relogio diferente entre maquinas so' afeta o *"ha N min"* que o `quem` mostra
   (e nunca negativo); nao decide trava nem registro.

**O que ainda nao foi provado:** os testes provam as garantias novas com varios
processos na mesma maquina. Num compartilhamento real, com dois computadores,
ainda nao rodou — o teste para isso esta pronto (abaixo).

### O que a rede faz e o disco local nao (3.2.1)

- **Servidor SMB pode recusar renomear por cima de arquivo que outro cliente esta
  lendo** (`EBUSY`, `EPERM`, `EACCES`). A escrita tenta de novo por ate' ~1 s
  antes de desistir, e nunca deixa o temporario para tras.
- **Cada volta na porta da topologia custa mais em rede.** O limite deixou de ser
  50 tentativas (que acabavam em ~1 s) e virou 10 s de prazo, com espera sorteada
  para quem chegou junto nao voltar junto.
- **Duas maquinas com o mesmo hostname de fabrica** se confundiriam no registro.
  `INTERFONE_MAQUINA=<nome>` da' um nome a cada uma.

### Teste em rede com duas maquinas (`test_rede.py`)

    python3 tools/interfone/test_rede.py --simular     # prova o teste nesta maquina

Para o teste de verdade:

1. Monte o **mesmo** compartilhamento nas duas maquinas (no Mac: Finder, ⌘K,
   `smb://servidor/pasta`) e crie nele uma subpasta vazia, por exemplo
   `interfone-teste`. **Nao** aponte para a pasta do canal de verdade: o teste
   recusa pasta que tenha `topologia.json`.
2. As duas precisam de `node`, `python3` e da mesma versao do pacote (o teste
   confere o sha256 do `interfone.mjs` e reprova se forem diferentes).
3. Rode, com ate' 15 minutos de diferenca entre uma e outra:

       # maquina 1
       python3 tools/interfone/test_rede.py --pasta /Volumes/<share>/interfone-teste --maquina A
       # maquina 2
       python3 tools/interfone/test_rede.py --pasta /Volumes/<share>/interfone-teste --maquina B

4. A maquina A escreve `interfone-teste/r1/RELATORIO.md`, com o que passou, o
   tipo de montagem (smbfs, nfs...), o relogio de cada maquina contra o do disco,
   e se o `esperar` acordou pelo aviso da pasta ou so' pela varredura.
5. Para repetir, `--rodada r2` nas duas. Nada e' apagado; a rodada velha pode ir
   para o lixo.

Ele disputa, ao mesmo tempo e na mesma pasta: 30 registros, 6 travas com 8
candidatas cada, 24 mensagens de ~130 KB com a caixa sendo varrida durante a
escrita, uma mensagem de grupo lida na outra maquina, 16 `ligar` na topologia e
as baixas. Nada encosta no canal de verdade: dados em `<rodada>/canal/`, HOME
temporario, e o programa e' o `interfone.mjs` ao lado do teste. Sabotar a trava
exclusiva numa copia faz o teste reprovar — ele pega o defeito que diz pegar.

Opcional, para provar o relogio: numa segunda rodada, adiante o relogio de uma
das maquinas alguns minutos (desligando o ajuste automatico) e confira que trava
e topologia continuam certas. So' o *"ha N min"* do `quem` deve mudar.
