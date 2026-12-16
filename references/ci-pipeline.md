# Pipeline de CI: a suíte uma vez por mudança, num pool que é de todos

Quando os agentes de build são compartilhados entre projetos, cada execução
desnecessária é fila para o projeto ao lado. O custo do CI quase nunca está na
suíte. Ele está em rodá-la mais vezes do que a mudança pede, ou em segurar o
agente esperando algo que não é teste.

Esta referência diz como montar o pipeline de um projeto novo, ou arrumar um
existente, sem gastar o pool. O `configure.py otimizar` lê os pipelines do
repositório e aponta o que foge daqui (item `ci`). O `configure.py ci-pastas`
responde a pergunta que decide o filtro de caminho. Nenhum dos dois edita o
YAML: a mudança é commit do projeto, revisada como qualquer outra.

## A regra que não se negocia

**Nunca apagar, pular ou amostrar teste para o CI ficar rápido.** Tudo abaixo
corta execução repetida ou espera, nunca cobertura. Se uma mudança daqui faz
algum teste deixar de rodar em alguma mudança de código, ela está errada.

## 1. A suíte roda uma vez por mudança

Os lugares certos para a suíte são dois:

- **o PR**, que prova a mudança antes do merge;
- **um gate na branch principal**, que prova o resultado do merge.

O pipeline que implanta **só builda e publica**. Ele consome o que o gate já
provou. Teste que hoje roda só no deploy (integração, contrato, e2e de fumaça)
**muda para o gate antes** de sair do deploy. Nunca saia antes de existir no
gate, senão some.

O `otimizar` avisa quando mais de um pipeline testa e um deles também
implanta.

## 2. Filtro de caminho: liste pastas, nunca `docs` inteiro

Merge só de documentação não precisa da suíte. O filtro existe para isso, mas
ele é uma lista de pastas, e não `docs/**`:

- **Pasta que algum teste lê continua disparando.** Fixture, vetor de
  contrato, schema e a receita que um teste executa moram em `docs/` em muito
  projeto. Excluir a pasta inteira deixa passar a mudança que quebra esses
  testes.
- **Pasta nova dispara até alguém conferir.** O filtro é uma lista de
  exclusão explícita. O que não está nela roda a suíte. Errar para o lado de
  rodar a mais é o erro aceitável.
- **No pipeline que implanta, excluir `docs` inteiro pode.** Ele não testa.
  Confira antes que nenhuma imagem copia `docs/`, procurando `COPY` no
  Dockerfile e o que o `.dockerignore` deixa passar.

Quem decide a lista é o comando, não a memória:

```bash
python3 $PACOTE/tools/config-wizard/configure.py ci-pastas --raiz .
```

Ele marca cada subpasta como `[lida]` (com quem lê) ou `[livre]`. O filtro do
gate lista só as `[livre]`. Arquivo solto na raiz de `docs/` lido por algum
teste ou script aparece à parte, e prova que `docs` inteiro nunca sai do gate.
O comando sai com código 1 se algum pipeline que testa já exclui uma pasta
lida. Rode de novo quando alguém criar pasta nova.

O comando erra de propósito para o lado seguro. Arquivo que lê disco e cita a
pasta conta como leitor, mesmo quando só usa o caminho como dado. Citação em
comentário, em markdown ou numa frase de mensagem não conta.

### O filtro na política de PR

No pipeline, o filtro é YAML do projeto. Na **política de branch** que dispara
o build do PR, ele é configuração do repositório. Mudar exige a permissão de
editar políticas (no Azure DevOps, `EditPolicies`; sem ela, o erro é
`TF401027`).

Isso é **pedido a quem administra o repositório**, com a lista de pastas que
o `ci-pastas` deu. Nunca contorne: não troque a política por um pipeline
paralelo, nem desligue a exigência do build.

## 3. `batch` só no gate

`batch` junta os merges que chegam enquanto uma execução roda, e é o que faz
o gate da branch principal custar uma execução por rajada, e não uma por
merge. Ele **é certo no gate**.

No pipeline que implanta, `batch` faz a execução seguinte esperar a anterior
terminar, inclusive a espera por aprovação de produção. Já se mediu uma
execução parada aguardando aprovação de produção segurar o staging por
**18h35**. Nenhum merge daquele intervalo chegou ao ambiente de teste. Deploy
sem `batch`; se precisar serializar, que seja por ambiente.

O `otimizar` avisa pipeline que implanta e tem `batch`.

## 4. Teto de workers, nunca subir

Em agente compartilhado, a CPU que o job enxerga não é dele. Mais workers que
a parte real do agente só trocam teste por troca de contexto. O ajuste é um
**teto**:

- Jest: `--maxWorkers=50%`
- Vitest: `--maxWorkers=50%`
- pytest-xdist: `-n` com número fixo, e não `auto`

Medido: com `maxWorkers=50%`, a mesma suíte passou de 231–530 s, variando com
a carga do agente, para **63 s** estáveis. Nunca suba o número por conta
própria. Se o agente for grande de verdade, quem administra o pool diz quanto
cabe.

O `recursos.max_workers_teste` do `config.toml` é o mesmo teto para a máquina
de quem desenvolve.

## 5. Cache só medido

Cache de dependência (`Cache@2`, `actions/cache`) às vezes custa mais para
restaurar e salvar do que a instalação que ele evita, sobretudo com lockfile
grande e rede rápida até o registro. Adote só com a medida das duas versões
lado a lado, e meça de novo quando o lockfile mudar muito.

## 6. Medir antes e depois, por job

O número que vale é a **duração de cada job na timeline do build**, e não a
duração total da execução. A total inclui fila, e a fila depende dos outros
projetos. Para cada mudança no pipeline:

1. anote a duração por job de algumas execuções antes, porque uma só não
   basta com carga variável;
2. faça a mudança, num commit só para ela;
3. anote as mesmas durações depois e ponha as duas no PR.

No Azure DevOps a timeline vem de `_apis/build/builds/{id}/timeline`. No
GitHub Actions, de `gh run view --json jobs`. Mudança sem o antes e o depois
é palpite, e palpite de CI costuma piorar o pool sem ninguém ver.

## Ordem para um projeto novo

1. Gate na branch principal com `batch`, a suíte inteira e o filtro com as
   pastas `[livre]` do `ci-pastas`.
2. PR com a mesma suíte e o mesmo filtro. O filtro da política é pedido ao
   admin.
3. Deploy sem teste e sem `batch`, disparado pelo sucesso do gate.
4. Teto de workers em cada comando de teste.
5. Cache só depois de medir.
6. `configure.py otimizar` de novo: o item `ci` tem de sair `pronto`.
