# O formato de passagem (`kiwami-handoff/1`)

O que o step 3 entrega ao 8 e ao 9 **para modelo ler**. A prosa continua
existindo, para a pessoa que aprova o portão; a passagem é o que o 8 e as seis
frentes do 9 leem, cada um a fatia que lhe cabe.

Ligado por projeto, no `.agents/config.toml`:

```toml
[handoff]
formato = "estruturado"   # padrão: "prosa", o comportamento de antes
```

Se a SDD do projeto não numera o caso como `CT-NN` ou `CA-NN` (um critério que
se chama `SRC-01`, por exemplo), declare o prefixo — sem ele o `cruzar` não vê
caso nenhum na prosa e recusa a saída do step 3:

```toml
[handoff]
formato = "estruturado"
prefixos_casos = ["SRC"]   # SRC-07 na prosa é o CT-07 da passagem, pelo número
```

A passagem continua numerando `CT-NN`. A chave diz ao `cruzar`, ao
`casos gerar` (numa prosa sem `CT`/`CA`) e ao contrato de testes como o projeto
chama o mesmo caso: o teste que cita `SRC-07` prova o `CT-07`.

## Por que existe

A SDD de sistema é lida uma vez por quem a escreve e **sete vezes** depois: o
step 8 e as seis frentes do step 9. Prosa não tem fatia — a segurança, que quer
o que toca superfície de risco, paga o documento inteiro, e o runtime, que quer
os casos de tela, também. Numa atividade medida a SDD sozinha tinha ~140 KB, e
o contexto acumulado é o que a cota queima (ver `references/metrics.md`).

A passagem não muda o que a análise decide. Muda o **tamanho de cada leitura**
e torna checável por máquina o que antes era leitura: todo requisito tem caso,
toda decisão tem o porquê, toda referência resolve, e a regra estrutural que a
especificação afirma se confere no código.

## As cinco regras

| Regra | O que diz | Quem garante |
| --- | --- | --- |
| 1. Contrato de leitura | cada leitor recebe só os campos do papel dele | `handoff.py ler --para <papel>` |
| 2. Referência, nunca cópia | cite `arquivo:linha`, id, commit, ADR — não cole | o `lint` recusa bloco de código e texto acima do limite |
| 3. Versão em delta | a volta de correção escreve só o que mudou | `handoff.py juntar base delta` |
| 4. Esquema fechado | seção, campo e valor de vocabulário fixo | `handoff.py lint` |
| 5. Legível para gente | o mesmo TOML vira o mesmo markdown, sem modelo no meio | `handoff.py render` |

## O esquema

TOML (a biblioteca padrão do Python lê; o config do fluxo já é TOML).

```toml
formato = "kiwami-handoff/1"
tipo = "sdd-sistema"          # ou "sdd-negocio"
atividade = "1234"
versao = 1
# base = 1                    # só num delta: a versão sobre a qual ele vale

[[requisito]]
id = "R-01"                   # R-NN
texto = "O total do pedido considera o cupom."
origem = "sdd-negocio RN-02"  # de onde veio — o id de lá, não o texto
risco = ["pagamento"]         # as superfícies de risco do flow_state

[[decisao]]
id = "D-01"
escolha = "Calcular no serviço de pedido."
porque = "API pública e tela precisam do mesmo total."   # OBRIGATÓRIO
alternativas = ["calcular no front"]
adr = "docs/adr/0012.md"
requisitos = ["R-01"]

[[mudanca]]
id = "M-01"
arquivo = "src/pedido/servico.ts"
acao = "alterar"              # criar | alterar | remover
requisitos = ["R-01"]
descricao = "aplicar o cupom em calcularTotal"

[[caso]]
id = "CT-01"                  # o mesmo número do CT da prosa
requisito = "R-01"
dado = "pedido de 100 com cupom de 10%"
quando = "salvar"
entao = "o total é 90"
tipo = "unit"                 # unit | integracao | e2e

[[pergunta]]
id = "P-01"
texto = "O cupom vale para frete?"
bloqueia = true               # a bloqueante segura a saída do step 3

[[invariante]]
id = "INV-01"
texto = "Só o serviço de pedido aplica cupom."
regra = "proibido"            # proibido | exigido
padrao = 'aplicarCupom\('    # expressão regular, linha a linha
onde = ["src/**/*.ts"]        # globs a partir da raiz do código
exceto = ["src/pedido/servico.ts", "**/*.test.ts"]
requisitos = ["R-01"]
```

O `lint` recusa: campo obrigatório vazio, id fora do padrão ou repetido, campo
ou seção que não existe, valor fora do vocabulário, referência que não
resolve, **requisito sem caso**, decisão sem `porque`, texto acima do limite
(400 no `texto` e na `descricao`, 300 no `porque` e no `padrao`), bloco de
código colado, pergunta que bloqueia, e invariante com `padrao` que não
compila ou `onde` que sai da raiz. Avisa — sem recusar — o requisito que nenhuma mudança
cita: pode estar atendido pelo que já existe, e então a decisão diz onde.

## Quem lê o quê

| Papel | Quem | Recebe |
| --- | --- | --- |
| `dev` | step 8 | requisitos (id, texto, risco), decisões com o porquê, mudanças, casos, perguntas, invariantes |
| `codigo` | `code-reviewer` | decisões (com ADR), mudanças, invariantes (só o texto) |
| `sdd` | `implemented-sdd-reviewer` | requisitos, decisões, mudanças, casos e invariantes (só o vínculo) |
| `negocio` | `implemented-business-reviewer` | requisitos com origem, casos com Dado/Quando/Então |
| `qualidade` | `quality-reviewer` | os ids dos requisitos, os casos e as invariantes inteiros |
| `seguranca` | `security-reviewer` | **só** o que toca superfície de risco: os requisitos com `risco`, e as decisões, mudanças e invariantes ligadas a eles |
| `runtime` | `runtime-reviewer` | requisitos e **só** os casos `integracao` e `e2e` |

A fatia encurta a leitura; **não proíbe abrir a prosa.** A frente que precisa
do detalhe abre a seção que a `origem` ou o `adr` citam — a seção, não o
documento.

## Invariantes: a regra que vira portão

O caso de teste prova um comportamento: dado, quando, então. Há regra que não
é comportamento, é **forma do código** — "só o cliente do socket monta rota
`/containers`", "o domínio não importa a camada web", "toda rota nova passa
pelo validador". Até a 3.10.0 essa regra só era conferida lendo, no step 9, e
a leitura que não acha nada não distingue "não existe" de "não olhei ali".

`[[invariante]]` escreve a regra de um jeito que se confere **sem modelo**:
uma expressão regular, aplicada linha a linha, num conjunto de arquivos.

| Campo | O que é |
| --- | --- |
| `regra` | `proibido`: nenhuma linha casa. `exigido`: ao menos uma casa. |
| `padrao` | expressão regular do Python, por linha. `(?i)` no começo ignora caixa. |
| `onde` | globs a partir da raiz do código. `**` atravessa pasta; `*` não. |
| `exceto` | globs tirados do `onde` — o arquivo que PODE, o teste. |
| `requisitos` | os `R-NN` que a regra protege; liga a invariante à fatia da segurança. |

"A não importa B" é `proibido` com o import como padrão e `onde` no módulo A.
`.git`, `node_modules`, `.agents` e `__pycache__` são pulados, a menos que o
glob comece por um deles.

**`onde` que não casa nenhum arquivo é vermelho**, nas duas regras. Um
`proibido` sobre zero arquivos é verdade vazia, e o erro de digitação no
caminho deixaria a regra verde para sempre.

O step 8 a roda como o portão `invariantes`, logo depois do `lint`, **sem
declarar nada em `[gates]`**: a regra é da especificação, atividade por
atividade, e o portão nasce quando a passagem registrada tem invariante.
Vermelho segura o 8→9 como qualquer portão, e `nao-coberta` **também segura**:
regra errada se corrige com delta na passagem ou se escala como `contradicao`,
não se dispensa no step que ela confere.

O que a invariante **não** prova: que o código faz a coisa certa. Prova que a
forma que a especificação afirmou está lá — o mesmo grep que a frente faria,
só que sem esquecer, sem cansar, e com o arquivo e a linha no log.

## O modo `estruturado`, passo a passo

1. **Step 3** escreve a SDD em prosa como sempre, e ao fim escreve
   `<id>-passagem.toml` com os mesmos casos. Registra os dois:
   `artefato <id> --tipo sdd-sistema ...` e `artefato <id> --tipo passagem ...`.
2. O `avancar` que sai do step 3 roda o `lint` da passagem e o **`cruzar`**:
   todo CT/CA definido na prosa existe na passagem, e o contrário. Duas fontes
   só valem se dizem o mesmo; a deriva entre elas é o risco que o modo traz, e
   é ele que este portão segura.
3. **Step 8** lê `handoff.py ler <passagem> --para dev`, e gera o contrato de
   casos **da passagem**: `matrix.py casos gerar --sdd <passagem>`. Os casos já
   vêm com id, requisito e Dado/Quando/Então; a impressão de cada um sai dos
   campos, e mudar o `entao` depois do contrato é o mesmo ALTO da prosa. Com
   invariante na passagem, o `gates` roda também o portão `invariantes`.
4. **Step 9** passa a cada frente o comando da fatia dela no lugar do caminho
   da SDD inteira.
5. A **volta de correção** que muda a especificação escreve um delta
   (`versao = 2`, `base = 1`, cada item com `status = "novo" | "alterado" |
   "removido"`) e o `juntar` produz a versão cheia, que passa pelo mesmo lint.

## Comandos

```bash
H=$PACOTE/tools/handoff/handoff.py
python3 $H lint    <passagem.toml>
python3 $H cruzar  <passagem.toml> --prosa <sdd-sistema.md>
python3 $H ler     <passagem.toml> --para seguranca
python3 $H render  <passagem.toml> [--para <papel>]
python3 $H juntar  <base.toml> <delta.toml> > <cheio.toml>
python3 $H medir   <passagem.toml> --prosa <sdd-sistema.md>
python3 $H invariantes <passagem.toml> --raiz <raiz do código>
```

## O que ainda não está medido

- **A economia de ponta a ponta.** O `medir` diz quanto cada leitura encolhe,
  em bytes. Se o step 8 implementa tão bem lendo a fatia quanto lendo a prosa
  só se sabe rodando os dois na mesma atividade, e isso custa a cota que a
  medição quer poupar. Fica como experimento declarado, não como resultado.
- **Chave em inglês.** As chaves são em português, como o resto do fluxo. A
  hipótese de que chave em inglês custa menos token não foi medida, e a
  diferença em chaves curtas tende a ser pequena perto do conteúdo.
- **Bytes, não tokens.** Token depende do tokenizador. Entre dois textos do
  mesmo idioma a razão de bytes acompanha a de tokens; o número absoluto, não.
