# Changelog

Cada versão diz o que mudou e, quando a mudança corrige um defeito, o que o
defeito fazia. A família de defeito que mais se repete aqui tem nome: **a
ferramenta entrega algo que parece completo e não é** — um total que soma
zero em silêncio, um portão que passa sem ter conferido, um número velho
servido como novo. Toda correção dessa família ganha um teste que a reprova.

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

- **O defeito.** O pacote lê o interpretador em `~/.cache/elcamargo-ai-flow/venv`
  (`install.sh`, `generate.py`), mas o README mandava criar em
  `~/.cache/elcamargo-flow/venv`. Quem seguisse o texto via "reportlab ausente"
  em todo `install.sh`, sem saber por quê. O README também chamava a pasta da
  instalação por cópia de `elcamargo-flow/`, nome que as skills não procuram.
- **O que mudou.** Só documentação: o caminho do venv (com `pypdfium2`), a nota
  de que no Windows o interpretador fica em `Scripts\python.exe`, o nome certo da
  pasta e o `/elcamargo-config` na instalação por cópia, e a frase do `fila`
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
- **O teste.** Nove checagens em `tools/elcamargo-report/test_smoke.py`: o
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

**O pacote passa a se chamar Elcamargo AI Flow** (極み, "o ápice") e nasce num
repositório novo, sem o histórico anterior.

Quebra compatibilidade de nome, e só de nome:

| Antes | Agora |
| --- | --- |
| plugin `<antigo>-ai-flow@<antigo>` | `elcamargo-ai-flow@elcamargo` |
| skills e agents `<antigo>-*` | `elcamargo-*` |
| variáveis `<ANTIGO>_*` | `ELCAMARGO_*` |
| `tools/<antigo>-report` | `tools/elcamargo-report` |
| `.<antigo>/` no projeto | `.elcamargo/` |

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
