# Documento descreve o estado, não a história

Vale para todo texto que o fluxo escreve ou altera no projeto: `AGENTS.md`,
`CLAUDE.md`, `README`, `docs/`, especificação viva e índice de memória.

## O defeito

Um documento que só recebe emendas passa a contar como chegou ao estado atual,
e não qual é esse estado. Em 10/12/2026, num projeto, o `AGENTS.md` repetia a
mesma contagem de tabelas em três parágrafos, cada um corrigindo o anterior com
data. Uma especificação mantinha a linha riscada logo acima da linha que vale.
E o índice de memória passou do teto de carga, então a última linha deixou de
ser lida. Quem chega lê a história e perde o fato.

## As regras

1. **O corpo diz o que vale hoje.** A história fica no git, no commit e no PR.
   Quando uma decisão precisa ser lembrada, ela vai para uma seção curta de
   decisões, com data e link, e nunca no meio do texto.
2. **Quando o fato muda, reescreva a frase.** Não acrescente um parágrafo ao
   lado do antigo nem risque a linha velha. O motivo da mudança vai no commit.
3. **Cada fato tem uma fonte só.** Se dois documentos dizem a mesma coisa, um
   deles aponta para o outro.
4. **O índice é índice.** Na memória, cada entrada do índice ocupa uma linha, e
   o detalhe fica no arquivo da entrada. Entrada superada é apagada, não marcada
   como antiga.

**Ficam de fora** o que é história por natureza: `CHANGELOG`, ADR, ata e
registro de atividade. Mesmo nesses, não repita no corpo o que outro documento
já diz.

## Quem confere

- **Step 8**, antes de fechar: no documento que alterou, releia o trecho e o
  que está ao redor dele. Procure fato repetido, emenda datada no corpo e linha
  riscada.
- **Frente de código do step 9**: aplica a lente `Documentação` aos documentos
  do diff. O achado é `baixa`, a não ser que a duplicata já se contradiga. Nesse
  caso é `alta`, porque quem ler pode seguir a versão errada.
