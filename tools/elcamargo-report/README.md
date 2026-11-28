# elcamargo-report

Markdown → PDF para a fronteira com humano: o relatório que volta ao analista de
negócio, o anexo do card.

**Não é uma skill, é um tool.** Renderizar PDF é código determinístico; não gasta
contexto e sai igual toda vez. As skills chamam por linha de comando.

## Por que a entrada é Markdown

Markdown é o formato canônico do fluxo inteiro: toda skill escreve, toda skill
lê. O `implemented-sdd-reviewer` precisa *ler* a SDD para conferir a
implementação — PDF não é diffável nem greppável.

O gerador de relatórios que serviu de base para este tem o
conteúdo de cada relatório como um módulo Python. Funciona lá, com poucos
relatórios escritos à mão. Aqui, oito skills emitem relatório em toda atividade;
Markdown é o único formato que oito produtores conseguem emitir de forma
consistente.

## Ambiente

ReportLab só é necessário na fronteira humana. Instale num venv descartável,
para não registrar dependência no ambiente do projeto:

```bash
python3 -m venv ~/.cache/elcamargo-ai-flow/venv && ~/.cache/elcamargo-ai-flow/venv/bin/python -m pip install reportlab pypdfium2
```

## Uso

```bash
~/.cache/elcamargo-ai-flow/venv/bin/python generate.py relatorio.md
~/.cache/elcamargo-ai-flow/venv/bin/python generate.py relatorio.md -o saida.pdf --conferir
```

| Flag | Efeito |
| --- | --- |
| `-o`, `--saida` | PDF de destino. Padrão: mesmo nome, `.pdf` |
| `--rodape` | Sobrescreve o rodapé do front matter, e o da empresa |
| `--conferir` | Renderiza cada página em PNG para inspeção visual |
| `--estrito` | Falha se algum caractere não couber na fonte |

## A empresa que assina o PDF

Todo PDF leva no rodapé a **razão social e o CNPJ** de quem o assina, lidos de
`[documento.fornecedor]` no `config.toml` do projeto:

```toml
[documento.fornecedor]
nome = "<nome de exibição>"            # capa e cláusula de confidencialidade
razao_social = "<como está no cartão CNPJ>"
cnpj = "<00.000.000/0000-00>"
endereco = ""                          # vazio, se o endereço for residencial
```

Os dois layouts usam isso. No `especificacao` ele sempre valeu. No `relatorio`,
que é o que os steps anexam ao card, o rodapé era só o texto livre do front
matter, e saía **sem** a empresa quando ninguém o escrevia. Agora a razão social
é o padrão, e quem escolhe o próprio rodapé o mantém:

`--rodape` › `rodape:` do front matter › `[documento.fornecedor]`

Sem `razao_social` o rodapé do `relatorio` sai como saía, e sem CNPJ sai só a
razão social. Fora de um projeto, sem config, o gerador não falha: segue sem a
empresa.

**Estes dados não moram neste repositório.** Razão social, CNPJ e endereço são
dado de empresa: ficam no `.agents/config.toml` de cada projeto, que não é
versionado.

## Front matter

```markdown
---
titulo: Revisão da análise de negócio
subtitulo: Cadastro de produtos e regras por categoria
atividade: 1042
tipo: revisao-negocio
versao: 2
data: 2026-08-26
autor: Business Analysis Reviewer
objetivo: Apontar ambiguidades antes que a análise vire especificação.
conclusao: Quatro pontos bloqueiam; dois exigem decisão do negócio.
mudancas: Reescrita a seção 3 após a resposta do analista.
projeto: Acme
cliente: Initech
rodape: Acme | Atividade 1042
---
```

`titulo`, `objetivo` e `conclusao` são **obrigatórios** e o gerador recusa o
documento sem eles. Não é burocracia: é a pirâmide aplicada mecanicamente. Os
dois abrem o documento, antes da seção 1 — a resposta antes da evidência. Uma
skill que não consegue enunciar a conclusão numa frase não terminou de pensar.

`mudancas` vira uma caixa âmbar logo abaixo deles. Preencha em toda revisão: o
documento circula, e quem já leu a versão anterior precisa saber o que mudou.

### Capa institucional

A página 1 é a capa do fornecedor: a imagem de fundo, o logo e, no terço
inferior, o ano (tirado de `data`), `titulo`, `subtitulo`, uma régua ciano e,
em linhas separadas, `projeto` e `cliente` — os dois opcionais. A capa não tem
cabeçalho nem rodapé, e a numeração começa na página seguinte, que traz versão,
data, autor, objetivo, conclusão e mudanças.

Um título longo quebra em linhas que sobem em direção ao logo; a régua, o
projeto e o cliente ficam onde estão. Markdown no front matter (`**`, `` ` ``)
é removido da capa, porque ela é desenhada direto no canvas.

`capa: simples` desliga a capa institucional e volta ao layout de uma página
só de resumo — útil para o relatório interno que não sai da equipe.

**A marca é da organização, não do pacote.** O pacote não traz logo nem foto
de ninguém. Quem gera declara em `[documento.fornecedor]` do `config.toml`,
com caminhos relativos à raiz do projeto:

```toml
[documento.fornecedor]
nome = "Sua Empresa"
logo = "docs/marca/logo.png"            # capa, centralizado
capa = "docs/marca/fundo.jpg"           # capa, sangrado; sem ele, fundo navy
marca_cabecalho = "docs/marca/sinal.png" # cabeçalho da especificação
```

Arquivo ausente ou chave vazia: o espaço fica em branco, e o documento sai
assim mesmo.

## Markdown suportado

| Escreve | Vira |
| --- | --- |
| `## Título` | Seção |
| `### Sub` / `#### Sub-sub` | Subseção |
| `- item` / `1. item` | Lista |
| `\| a \| b \|` | Tabela, com largura de coluna proporcional ao conteúdo |
| ` ```…``` ` | Bloco monoespaçado |
| `---` | Régua |
| `**forte**` `*fraco*` `` `cod` `` | Negrito, itálico, monoespaçado |
| `> [!ok]` `> [!atencao]` `> [!erro]` `> [!nota]` | Caixa verde / âmbar / vermelha / azul |

Linhas `>` consecutivas formam **um** parágrafo, como em Markdown. Uma linha `>`
vazia separa dois.

## Convenções

Herdadas do gerador anterior, que pagou por elas:

**Numere as seções à mão** (`## 1. Sumário executivo`) e **mantenha a numeração
estável entre revisões.** O gerador não renumera de propósito: se ele
renumerasse, inserir uma seção deslocaria todas as seguintes e os comentários já
feitos no card deixariam de fazer sentido.

**Confira a diagramação antes de enviar.** `--conferir` renderiza as páginas em
PNG; olhe as imagens. Título órfão, tabela cortada e viúva no topo de página são
invisíveis no fonte e óbvios na imagem.

**Escreva para quem decide, não para quem implementa.** Explique o porquê antes
do como, e traduza jargão.

**Nunca inclua credencial, token, dado de cliente ou de contribuinte.**

## Caracteres

As fontes padrão do ReportLab usam WinAnsiEncoding. Um caractere fora dela vira
um retângulo preto no PDF pronto — em silêncio, que é onde o gerador anterior encontrou
os deles.

O gerador trata isso sozinho: `→ ✓ ≥ ×` e afins viram equivalentes ASCII, o
resto é aproximado e **reportado no stderr**. Acentuação PT-BR, travessão e `•`
passam intactos. Use `--estrito` quando quiser que um caractere não mapeável
falhe em vez de ser aproximado.

## Arquivos

| Arquivo | Papel |
| --- | --- |
| `style.py` | Paleta, estilos e blocos. Nenhum conteúdo de documento. |
| `markdown_pdf.py` | Front matter, sanitização, parser Markdown, montagem. |
| `generate.py` | CLI e verificação visual. |
| `test_smoke.py` | Verificações de ponta a ponta, incluindo título órfão e capa institucional. |

## Teste

```bash
~/.cache/elcamargo-ai-flow/venv/bin/python test_smoke.py
```
