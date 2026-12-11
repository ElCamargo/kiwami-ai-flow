#!/usr/bin/env node
/**
 * interfone — o canal entre sessoes de IA, e o que o `canal.mjs` nao dava conta.
 *
 * ## O que quebrou, e por que isto existe
 *
 * O `canal.mjs` foi desenhado para **uma sessao por papel**. Em 2026-09-09 duas
 * sessoes assumiram o papel `app` ao mesmo tempo, e tres defeitos
 * apareceram no mesmo dia:
 *
 *  1. **A leitura era destrutiva.** `ler` imprimia e movia o arquivo para
 *     `_lidos`. Com dois leitores, **o primeiro consumia a mensagem e o segundo
 *     nunca a via** — sem erro, sem rastro. E' o defeito que perde informacao, e
 *     e' o motivo principal deste arquivo existir.
 *  2. **O registro guardava uma sessao por papel.** O `atalho:` impresso ao
 *     enviar nomeava a sessao errada com confianca.
 *  3. **Nao havia como enderecar uma sessao.** O jeito de dizer "isto e' para o
 *     chat-mobile" era escrever o nome na linha de assunto, em prosa que a
 *     ferramenta nao le'.
 *
 * E um quarto, que nao e' defeito da ferramenta e sim ausencia dela: **nada
 * tocava**. Uma mensagem ficava horas na pasta ate' alguem lembrar de olhar.
 *
 * ## As quatro decisoes de desenho
 *
 * **Papel e sessao sao coisas diferentes.** O papel e' estavel — o repositorio,
 * o dominio. A sessao e' efemera e pertence a um papel. O `canal.mjs` os
 * confundia, e por isso nao conseguia representar duas sessoes no mesmo papel.
 *
 * **Ler nao consome.** A marca de leitura e' **por sessao**, num arquivo
 * proprio de cada uma — entao duas sessoes nunca disputam o mesmo arquivo, e o
 * que uma leu nao some para a outra. Arquivar continua existindo, e agora e'
 * **ato deliberado**, nao efeito colateral de ler.
 *
 * **Trava nao e' mensagem.** *"Estou nesta branch ate' devolver ao step 9"* nao
 * e' recado: e' **estado**. Mensagem se le' uma vez e esquece; estado se
 * **consulta antes de agir**. A colisao de 09/09 inteira teria sido evitada por
 * um `travas` consultado antes de encostar na atividade.
 *
 * **Uma caixa so'.** Nao ha tipos de canal, e a ausencia e' deliberada: tres
 * caixas viram tres lugares para esquecer de olhar. O que existe e' **destino**
 * (papel ou sessao) e **prioridade** (`--urgente`), que resolvem o mesmo com um
 * lugar so' de verdade.
 *
 * ## O que este arquivo NAO faz
 *
 * Ele nao toca. Arquivo em pasta nao acorda ninguem, e nenhum truque em Node
 * muda isso. Quem entrega e' o **hook** do harness, a cada prompt. Para a janela
 * parada que espera uma resposta existe o `esperar`, que roda em segundo plano e
 * **so' termina quando ha' mensagem** — o vigia antigo, rearmado a cada prazo,
 * acordava a janela para dizer "nada" (ver `esperar`).
 *
 * Desde a 3.1.0 a mensagem e' tratada **pelo papel**, e nao so' lida por janela:
 * janela nova nao herda a caixa que as irmas ja resolveram (ver `marcarFeita`).
 */

import {
  existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmdirSync, statSync, unlinkSync, watch,
  writeFileSync,
} from 'node:fs';
import { randomBytes } from 'node:crypto';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir, hostname } from 'node:os';

const AQUI = dirname(fileURLToPath(import.meta.url));

/**
 * **O programa mudou de lugar; os dados nao.**
 *
 * Ate 09/09/2026 os dois moravam na mesma pasta, e `RAIZ` era simplesmente o
 * diretorio do arquivo. Isso amarrava a ferramenta a um projeto: ela vivia
 * numa pasta solta, com nome de um dos papeis, e ninguem que abrisse um
 * repositorio novo tinha como topar com ela.
 *
 * O programa foi para `~/.interfone`. Os **dados** ficaram: as caixas, o
 * `topologia.json` e o `_lidos/` continuam onde o `canal.mjs` e as sessoes que
 * ja estao no ar os procuram. Mover os dois junto quebraria quem esta rodando.
 */
function raizDados() {
  if (process.env.INTERFONE_RAIZ) return process.env.INTERFONE_RAIZ;
  const cfg = join(AQUI, 'config.json');
  if (existsSync(cfg)) {
    try {
      const r = JSON.parse(readFileSync(cfg, 'utf8')).raiz;
      if (r) return r.startsWith('~') ? join(homedir(), r.slice(1)) : r;
    } catch { /* config ilegivel cai no padrao de instalacao antiga */ }
  }
  return AQUI; // instalacao antiga: programa e dados na mesma pasta
}

const RAIZ = raizDados();

/**
 * **O que acorda o plantao e' escolha da maquina.** O padrao (`acao`) so'
 * acorda com pergunta, urgencia ou resposta. Com `"plantao_acorda": "tudo"` no
 * `config.json` da instalacao, toda mensagem nova para o papel acorda a janela,
 * inclusive o pedido informativo — quem pediu, em 03/12/2026, preferia ser
 * acordado a descobrir o pedido so' no proximo prompt.
 */
function plantaoAcordaComTudo() {
  if (process.env.INTERFONE_PLANTAO_ACORDA) return process.env.INTERFONE_PLANTAO_ACORDA === 'tudo';
  const cfg = join(AQUI, 'config.json');
  if (!existsSync(cfg)) return false;
  try { return JSON.parse(readFileSync(cfg, 'utf8')).plantao_acorda === 'tudo'; } catch { return false; }
}
const FRESCOR_MIN = 30; // uma sessao sem sinal ha mais que isto esta "fria"
/**
 * Uma sessao sem sinal ha mais que isto sai do registro na proxima escrita.
 *
 * Janela que morre por crash ou kill nunca dispara `SessionEnd`, e sem poda o
 * `sessoes.json` guardava FRIA de setembro em novembro — o `status` listava
 * "nao lida" para gente que nao existia, e o `arquivar` recusava por causa
 * dela. Podar nao perde ninguem vivo: a janela que voltar a falar e' reposta
 * pelo hook no primeiro prompt (ver `reavivar`).
 */
const PODA_DIAS = 3;
/**
 * Mensagem sem tratamento ha mais que isto sai da lista do hook e vira uma linha
 * de contagem. Ela nao some: `caixa --todas` a mostra. Ver `vencida`.
 */
const VENCE_DIAS = 7;

/** O arquivo que diz de que papel ESTE repositorio participa. */
const ARQ_REPO = '.interfone.json';

/**
 * **Um hook que falha atrapalha TODA mensagem.** Ele nunca deve ser o motivo de
 * uma sessao quebrar, entao dentro do modo hook qualquer erro sai como silencio
 * e codigo 0 — inclusive `topologia.json` ilegivel, que e' o caso realista.
 */
let MODO_HOOK = false;
const erro = (m) => {
  if (MODO_HOOK) process.exit(0);
  console.error(`interfone: ${m}`);
  process.exit(1);
};
const agora = () => new Date().toISOString();

/** Leitura de JSON que nunca explode por arquivo ausente ou vazio. */
function lerJson(caminho, padrao) {
  if (!existsSync(caminho)) return padrao;
  const bruto = readFileSync(caminho, 'utf8').trim();
  if (!bruto) return padrao;
  try { return JSON.parse(bruto); } catch { erro(`${caminho} nao e' JSON valido.`); }
}

/**
 * **Leitura de arquivo ALHEIO nunca derruba ninguem.** Desde a 3.2.0 cada janela
 * tem o proprio arquivo de registro, decisao e trava, e quem lista le' os de
 * todo mundo. Um arquivo ilegivel de outra janela — de outra maquina, de outra
 * versao — vale como ausente, e nao como `erro()` para quem so' queria a caixa.
 */
function lerJsonTolerante(caminho) {
  try {
    const bruto = readFileSync(caminho, 'utf8').trim();
    return bruto ? JSON.parse(bruto) : null;
  } catch { return null; }
}

/**
 * O nome curto da maquina. Vai no temporario e no registro: com a pasta em rede,
 * **pid nao e' unico** — duas maquinas tem o processo 4242 ao mesmo tempo.
 * `INTERFONE_MAQUINA` sobrepoe: duas maquinas com o mesmo hostname de fabrica
 * (`MacBook-Pro`) se confundiriam, e o teste de rede simula duas numa so'.
 */
const MAQUINA = (process.env.INTERFONE_MAQUINA || hostname() || 'maquina').split('.')[0].replace(/[^\w-]/g, '-');
const temporarioDe = (caminho) => join(dirname(caminho), `.${basename(caminho)}.${MAQUINA}-${process.pid}-${randomBytes(3).toString('hex')}.tmp`);

/** Nome de arquivo para um nome que pode ter `/` (recurso de trava, sessao passada a mao). */
const seguro = (nome) => encodeURIComponent(String(nome));
const doSeguro = (arquivo) => decodeURIComponent(arquivo.replace(/\.json$/, ''));

/**
 * Rename por cima de arquivo que OUTRA maquina esta lendo pode falhar em SMB: o
 * servidor recusa trocar arquivo aberto (EBUSY, EPERM, EACCES), coisa que disco
 * local nunca faz. A leitura alheia dura milissegundos, entao tentar de novo
 * resolve; desistir deixaria um temporario orfao e a escrita perdida.
 */
const RENAME_DE_NOVO = new Set(['EBUSY', 'EPERM', 'EACCES', 'ETXTBSY']);
function renomear(temp, caminho) {
  for (let tentativa = 1; ; tentativa++) {
    try { return renameSync(temp, caminho); } catch (e) {
      if (!RENAME_DE_NOVO.has(e.code) || tentativa >= 8) {
        try { unlinkSync(temp); } catch { /* ja' nao existe */ }
        throw e;
      }
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 25 * tentativa);
    }
  }
}

function gravarJson(caminho, valor) {
  mkdirSync(dirname(caminho), { recursive: true });
  const temp = temporarioDe(caminho);
  writeFileSync(temp, `${JSON.stringify(valor, null, 2)}\n`);
  renomear(temp, caminho); // rename e' atomico no mesmo sistema de arquivos, inclusive em SMB/NFS
}

/** Os `.json` de uma pasta, lidos com tolerancia. Pasta ausente e' lista vazia. */
function jsonsDa(pasta) {
  if (!existsSync(pasta)) return [];
  return readdirSync(pasta).filter((f) => f.endsWith('.json') && !f.startsWith('.'))
    .map((f) => ({ arquivo: join(pasta, f), nome: doSeguro(f), dado: lerJsonTolerante(join(pasta, f)) }))
    .filter((x) => x.dado);
}

/**
 * **A hora do disco, e nao a desta maquina.** Com a pasta em rede, comparar o
 * `mtime` de um arquivo com o `Date.now()` local mistura dois relogios: uma
 * maquina 5 minutos adiantada via a trava dos outros como "velha" e a tomava.
 * O `mtime` de um arquivo recem-criado e' dado pelo mesmo relogio que deu o
 * `mtime` da trava — o do servidor — e e' contra ele que a idade se mede.
 */
function agoraDoDisco() {
  const sonda = join(RAIZ, `.relogio-${MAQUINA}-${process.pid}-${randomBytes(3).toString('hex')}`);
  try {
    writeFileSync(sonda, '');
    return statSync(sonda).mtimeMs;
  } catch { return Date.now(); } finally { try { unlinkSync(sonda); } catch {} }
}

/**
 * Secao critica por `mkdir`, que e' atomico em POSIX e em SMB/NFS.
 *
 * **Desde a 3.2.0 so' o `topologia.json` usa isto**, e ele muda por decisao de
 * gente (`entrar --novo`, `ligar`), nao a cada prompt. Registro, decisao e trava
 * viraram **um arquivo por escritor** e nao disputam porta nenhuma — que era o
 * que nao aguentava pasta em rede: ler-mudar-gravar um JSON comum entre
 * maquinas perde a escrita de quem gravou primeiro, em silencio.
 */
function comTrava(nome, fn) {
  const porta = join(RAIZ, `.trava-${nome}`);
  // A secao critica dura milissegundos. Uma porta mais velha que isto e' de um
  // processo que morreu no meio — e nao de alguem trabalhando.
  const VELHA_MS = 30_000;
  // Prazo em TEMPO, e nao em tentativas: em pasta de rede cada volta custa dezenas
  // de milissegundos, e 50 voltas acabavam antes de uma fila de janelas andar.
  const PRAZO_MS = 10_000;
  const ate = Date.now() + PRAZO_MS;
  while (Date.now() < ate) {
    try {
      mkdirSync(porta);
      try { return fn(); } finally { try { rmdirSync(porta); } catch {} }
    } catch (e) {
      if (e.code !== 'EEXIST') throw e;
      /**
       * **Retomada de porta vazada.** A versao anterior mandava a pessoa
       * `apague-o`, e isso e' saida morta: num canal com varias sessoes ninguem
       * sabe de quem e' a porta, entao ou se apaga no escuro ou se desiste. E
       * desistir aqui trava `travar` e `registrar` para todo mundo.
       *
       * O criterio e' idade, e nao dono, porque a secao critica **nao dura**: se
       * a porta existe ha mais de 30 s, quem a criou nao esta mais la'.
       */
      try {
        const idade = agoraDoDisco() - statSync(porta).mtimeMs;
        if (idade > VELHA_MS) {
          rmdirSync(porta);
          console.error(`interfone: porta "${nome}" estava vazada ha ${Math.round(idade / 1000)}s e foi retomada.`);
          continue;
        }
      } catch { /* sumiu entre o erro e a leitura: a proxima volta pega */ }
      // 20 a 60 ms, sorteado: quem chegou junto nao volta junto.
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20 + Math.floor(Math.random() * 40));
    }
  }
  erro(`nao consegui a trava "${nome}" em ${PRAZO_MS / 1000}s — ha contencao real, ou um processo a segura ha menos de ${VELHA_MS / 1000}s.`);
}

/**
 * **Os JSON unicos da 3.1.0 viram arquivos por escritor, uma vez.**
 *
 * `sessoes.json`, `decisoes.json` e `travas.json` sao lidos e repartidos em
 * `_sessoes/`, `_decisoes/` e `_travas/`; o original fica como
 * `<nome>.migrado-3.2.0`, para conferencia e para voltar atras. Arquivo que ja
 * existe no formato novo **ganha** do antigo: ele foi escrito depois.
 *
 * Roda sob a porta `migracao` so' enquanto algum dos tres existe — depois disso
 * e' um `existsSync` por processo. Duas janelas migrando juntas nao duplicam
 * nada: a segunda encontra os arquivos ja escritos, e o `rename` dela falha
 * por `ENOENT`, o que e' o desfecho certo.
 */
let migrado = false;
function migrarRegistros() {
  if (migrado) return;
  migrado = true;
  const antigos = ['sessoes', 'decisoes', 'travas'].filter((n) => existsSync(join(RAIZ, `${n}.json`)));
  if (!antigos.length) return;
  const criarSeAusente = (caminho, valor) => {
    if (!existsSync(caminho)) gravarJson(caminho, valor);
  };
  try {
    comTrava('migracao', () => {
      for (const n of antigos) {
        const arq = join(RAIZ, `${n}.json`);
        const d = lerJsonTolerante(arq);
        if (!existsSync(arq)) continue; // outra janela migrou enquanto esperavamos a porta
        if (d && n === 'sessoes') {
          for (const [papel, lista] of Object.entries(d.papeis ?? {})) {
            for (const x of lista) criarSeAusente(caminhoSessao(papel, x.sessao), { ...x, papel });
          }
        }
        if (d && n === 'decisoes') {
          for (const [sessao, x] of Object.entries(d)) criarSeAusente(caminhoDecisao(sessao), x);
        }
        if (d && n === 'travas') {
          for (const t of d.travas ?? []) criarSeAusente(caminhoTrava(t.recurso), t);
        }
        try { renameSync(arq, join(RAIZ, `${n}.json.migrado-3.2.0`)); } catch { /* outra janela ja' renomeou */ }
      }
    });
  } catch { /* migrar e' melhor esforco: o hook nunca morre por isto */ }
}

const topologia = () => lerJson(join(RAIZ, 'topologia.json'), { papeis: {}, arestas: [] });

function exigePapel(papel, onde) {
  const t = topologia();
  if (!papel) erro(`falta o papel em "${onde}". Papeis: ${Object.keys(t.papeis).join(', ')}`);
  if (!t.papeis[papel]) erro(`"${papel}" nao e' papel. Papeis: ${Object.keys(t.papeis).join(', ')}`);
}

function exigeAresta(de, para) {
  if (de === para) return; // duas sessoes do mesmo papel se falam sem aresta declarada
  const ok = topologia().arestas.some(([a, b]) => a === de && b === para);
  if (!ok) erro(`a topologia nao tem a aresta ${de} -> ${para}. Declare-a em topologia.json.`);
}

/** A sessao de quem chama: `--sessao`, ou `INTERFONE_SESSAO`, ou erro. */
function exigeSessao(explicita) {
  const s = explicita || process.env.INTERFONE_SESSAO;
  if (!s) erro('nao sei quem e voce. Passe --sessao <nome> ou exporte INTERFONE_SESSAO.');
  return s;
}

// ─── registro de sessoes ──────────────────────────────────────────────────────

/**
 * **Um arquivo por janela, e so' ela o escreve** (3.2.0).
 *
 *     _sessoes/<papel>/<sessao>.json   { sessao, papel, desde, visto_em, maquina }
 *
 * Ate' a 3.1.0 o registro era um `sessoes.json` unico, lido-mudado-gravado sob
 * uma porta `mkdir`. Numa maquina so' isso aguenta. Com a pasta em rede, a porta
 * vencia pelo `mtime` medido com o relogio de cada maquina, e duas gravacoes
 * cruzadas faziam uma janela sumir do registro sem erro nenhum. Com um arquivo
 * por escritor nao ha o que cruzar: a janela renova o proprio `visto_em` e da' a
 * propria baixa, e quem lista so' le'.
 */
const pastaSessoes = (papel) => join(RAIZ, '_sessoes', seguro(papel));
const caminhoSessao = (papel, sessao) => join(pastaSessoes(papel), `${seguro(sessao)}.json`);

/** Poe a sessao no registro, ou renova o `visto_em` de quem ja esta. */
function marcarPresenca(papel, sessao) {
  migrarRegistros();
  const c = caminhoSessao(papel, sessao);
  const ja = lerJsonTolerante(c);
  gravarJson(c, { sessao, papel, desde: ja?.desde ?? agora(), visto_em: agora(), maquina: MAQUINA });
  sessoesDe(papel); // poda de passagem, como fazia a escrita do JSON unico
}

function registrar(papel, sessao) {
  exigePapel(papel, 'registrar');
  if (!sessao) erro('registrar <papel> <sessao>');
  marcarPresenca(papel, sessao);
  const outras = sessoesDe(papel).filter((s) => s.sessao !== sessao);
  console.log(`registrado: ${sessao} no papel "${papel}".`);
  if (outras.length) {
    console.log(`\nATENCAO: voce NAO esta sozinho neste papel. Tambem estao:`);
    for (const o of outras) console.log(`  ${o.sessao}  ${frescor(o)}`);
    console.log(`\nAntes de encostar em branch ou atividade, rode:  interfone travas`);
  }
  console.log(`\nO interfone NAO toca sozinho. Quem entrega e o hook global, a cada mensagem sua:`);
  console.log(`  interfone hook mensagem      (instalado em ~/.claude/settings.json)`);
  console.log(`Sem o hook, a caixa so' aparece se alguem lembrar de pedir:`);
  console.log(`  interfone caixa ${papel} --sessao ${sessao}`);
  console.log(`Entre dois prompts a janela esta parada, e so' uma tarefa em segundo plano a acorda. Fique de`);
  console.log(`plantao — UM por janela, EM SEGUNDO PLANO (Bash run_in_background, nunca Monitor). Ele so' acorda`);
  console.log(`com pergunta, urgencia ou resposta a voce; o informativo espera o proximo prompt:`);
  console.log(`  ${receitaPlantao(sessao)}`);
}

function tocarSinalDeVida(papel, sessao) {
  try {
    migrarRegistros();
    if (!existsSync(caminhoSessao(papel, sessao))) return; // nao registrada nao ganha frescor por olhar
    marcarPresenca(papel, sessao);
  } catch { /* frescor e' informativo: nunca derruba a leitura da caixa */ }
}

/**
 * **Quem entrou e voltou a falar esta presente, mesmo que alguem o tenha tirado.**
 *
 * O `SessionEnd` dispara ao fechar a janela, mas tambem ao fechar o app e no
 * `/clear` — e da baixa. A decisao `entrou` fica, entao a janela reaberta
 * (mesmo id, mesmo nome) continuava recebendo a caixa pelo hook. So' que o
 * `tocarSinalDeVida` ignora quem nao esta registrado, e nada a registrava de
 * novo: a sessao viva sumia do `quem` e do `status` para sempre, e o que
 * sobrava ali eram as FRIAS de janelas mortas. Relatado por uma sessao
 * vizinha em 25/11/2026.
 *
 * O hook chama isto a cada prompt: o `visto_em` passa a medir atividade real.
 */
function reavivar(papel, sessao) {
  try { marcarPresenca(papel, sessao); } catch { /* presenca e' informativa: nunca derruba o hook */ }
}

/**
 * Quem esta no papel. **A poda acontece na leitura:** registro sem sinal ha mais
 * de `PODA_DIAS` nao e' listado, e o arquivo e' apagado de passagem. Apagar o
 * arquivo de outra janela nao fere o "um escritor por arquivo": se ela estiver
 * viva, o proximo prompt dela o recria.
 */
function sessoesDe(papel) {
  migrarRegistros();
  const limite = Date.now() - PODA_DIAS * 86_400_000;
  const vivas = [];
  for (const { arquivo, dado } of jsonsDa(pastaSessoes(papel))) {
    if (new Date(dado.visto_em).getTime() >= limite) vivas.push(dado);
    else try { unlinkSync(arquivo); } catch { /* outro ja podou */ }
  }
  return vivas.sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
}

function frescor(s) {
  // Relogios de maquinas diferentes: quem esta' adiantado nao aparece "vista ha -2 min".
  const min = Math.max(0, Math.round((Date.now() - new Date(s.visto_em).getTime()) / 60000));
  return min <= FRESCOR_MIN ? `(vista ha ${min} min)` : `(FRIA — sem sinal ha ${min} min)`;
}

function quem(papel) {
  const papeis = papel ? [papel] : Object.keys(topologia().papeis);
  for (const p of papeis) {
    const lista = sessoesDe(p);
    console.log(`${p}: ${lista.length === 0 ? 'ninguem registrado' : ''}`);
    for (const s of lista) console.log(`  ${s.sessao}  ${frescor(s)}`);
  }
}

// ─── mensagens ────────────────────────────────────────────────────────────────

function enviar(de, para, assunto, o) {
  exigePapel(de, 'enviar (de)');
  exigePapel(para, 'enviar (para)');
  exigeAresta(de, para);
  if (!assunto || assunto.trim().length < 8) {
    erro('o assunto precisa ter ao menos 8 caracteres e dizer o que a mensagem resolve.');
  }
  const corpo = readFileSync(0, 'utf8');
  if (!corpo.trim()) erro('o corpo veio vazio (ele e lido do stdin).');

  const remetente = exigeSessao(o.sessao);
  // O id carrega a SESSAO, e nao so o papel: duas sessoes do mesmo papel
  // enviando no mesmo milissegundo sobrescreviam uma a outra em silencio.
  const id = `${agora().replace(/[:.]/g, '-')}-${de}-${remetente}`;
  const destino = join(RAIZ, para, 'inbox');
  mkdirSync(destino, { recursive: true });

  const envelope = [
    '---', `id: ${id}`, `de: ${de}`, `de_sessao: ${remetente}`, `para: ${para}`,
    ...(o.paraSessao ? [`para_sessao: ${o.paraSessao}`] : []),
    `assunto: ${assunto}`, `data: ${agora()}`,
    `prioridade: ${o.urgente ? 'urgente' : 'normal'}`,
    `requer_resposta: ${o.requerResposta ? 'sim' : 'nao'}`,
    ...(o.respondeA ? [`responde_a: ${o.respondeA}`] : []),
    '---', '',
  ].join('\n');

  // Temporario + rename: quem varre a caixa — de outra maquina, inclusive — nunca
  // le' metade de uma mensagem. O temporario comeca com ponto e nao termina em
  // `.md`, entao `mensagens()` nao o enxerga.
  const final = join(destino, `${id}.md`);
  const temp = temporarioDe(final);
  writeFileSync(temp, envelope + corpo.replace(/\s*$/, '') + '\n');
  renomear(temp, final);
  console.log(`enviado: ${id} -> ${para}/inbox${o.urgente ? '  [URGENTE]' : ''}`);

  const lista = sessoesDe(para);
  if (!lista.length) {
    console.log(`AVISO: nenhuma sessao registrada em "${para}". Ninguem vai ler isto tao cedo.`);
  } else {
    const frias = lista.filter((s) => !frescor(s).startsWith('(vista'));
    console.log(`${lista.length} sessao(oes) em "${para}"${frias.length ? `, ${frias.length} FRIA(S)` : ''}:`);
    for (const s of lista) console.log(`  ${s.sessao}  ${frescor(s)}`);
  }
  if (o.paraSessao && !lista.some((s) => s.sessao === o.paraSessao)) {
    console.log(`AVISO: "${o.paraSessao}" nao esta registrada em "${para}". A mensagem foi gravada assim mesmo.`);
  }
  // Responder E' tratar: a mensagem respondida sai da caixa de todo o papel dela.
  if (o.respondeA) {
    const dono = Object.keys(topologia().papeis).find((p) => mensagens(p).some((m) => m.id === o.respondeA));
    if (dono && marcarFeita(dono, o.respondeA, 'respondeu', remetente)) {
      console.log(`${o.respondeA} dada por tratada em "${dono}".`);
    }
  }
  if (o.requerResposta) {
    const posto = plantaoDe(remetente);
    if (posto) {
      console.log(`\nO plantao desta janela (desde ${posto.desde}) ja acorda com a resposta. Nao arme outro esperar.`);
    } else {
      console.log(`\nPara ser acordado quando a resposta chegar, rode EM SEGUNDO PLANO (Bash run_in_background, nao Monitor):`);
      console.log(`  ${receitaPlantao(remetente)}`);
      console.log(`O plantao acorda com esta resposta e com qualquer pergunta ou urgencia para "${de}". So' esta resposta:`);
      console.log(`  interfone esperar --sessao ${remetente} --responde-a ${id}`);
    }
  }
}

const caminhoLidos = (papel, sessao) => join(RAIZ, papel, 'lidos', `${sessao}.json`);
const lidosDe = (papel, sessao) => new Set(lerJson(caminhoLidos(papel, sessao), []));

/**
 * **Anunciar nao e' ler, e confundir as duas coisas custou 68 KB de contexto.**
 *
 * `pendentesDe` responde *"o que esta sessao ainda nao abriu com `ler`"*. O hook
 * usava isso como *"o que ainda nao mostrei"*, e as duas perguntas so' coincidem
 * enquanto a sessao le' tudo que chega. Ela nao le': mensagem endereçada a outro
 * assunto fica pendente de proposito, e volta a cada turno para sempre.
 *
 * Medido numa sessao real do `acme-app` em 18/09/2026:
 * **34 despejos, 567.401 bytes**, repetindo **as mesmas onze mensagens de
 * 15/09** — tres dias velhas, varias ja' resolvidas. O harness injeta ~2 KB de
 * previa por despejo, entao foram ~68 KB de contexto gastos em repeticao pura,
 * numa conta que estourava limite semanal.
 *
 * O conserto e' um segundo conjunto, por sessao: o que ela **ja' viu listado**.
 * Ele nao substitui `lidos` — `lidos` continua sendo o que o `status` e o
 * `arquivar` consultam para saber quem de fato abriu a mensagem, e anunciar nao
 * pode contar como ter aberto.
 *
 * **O arquivo se poda sozinho:** grava-se a lista das pendentes de agora, entao
 * id lido ou arquivado sai na proxima passada sem ninguem limpar nada.
 */
const caminhoAnunciadas = (papel, sessao) => join(RAIZ, papel, 'anunciadas', `${sessao}.json`);
const anunciadasDe = (papel, sessao) => {
  /**
   * **Le sem passar pelo `lerJson`, e isso e' deliberado.**
   *
   * `lerJson` chama `erro()` quando o JSON nao presta, e `erro()` em modo hook
   * faz `process.exit(0)`. Saida de processo **nao e' excecao**: um `try/catch`
   * em volta nao pega nada, e o hook morre calado — medido, com um arquivo
   * corrompido de proposito: zero linhas impressas, canal mudo.
   *
   * Seria a pior troca possivel. Este arquivo e' uma conveniencia de contexto;
   * ele nao pode ter poder de derrubar a entrega de mensagem. Entao aqui a
   * leitura e' propria e falha para o lado barulhento: sem conjunto, tudo volta
   * a ser inedito, o hook lista tudo, e a sessao seguinte regrava o arquivo bom.
   */
  try {
    const caminho = caminhoAnunciadas(papel, sessao);
    if (!existsSync(caminho)) return new Set();
    const bruto = readFileSync(caminho, 'utf8').trim();
    if (!bruto) return new Set();
    const lista = JSON.parse(bruto);
    return new Set(Array.isArray(lista) ? lista : []);
  } catch { return new Set(); }
};

// ─── tratada pelo papel ───────────────────────────────────────────────────────

/**
 * **O papel e' o consumidor; a janela e' so' quem esta de turno.**
 *
 * Ate a 3.0.1 a leitura era marcada por janela, e so' por janela. Como a janela
 * e' efemera, toda janela nova herdava a caixa inteira do papel: em 25/11/2026
 * uma janela recem-aberta do ai-flow recebeu "34 mensagens novas", a mais velha
 * de 11/09, e uma vizinha relatou 347 paradas, quase todas ja resolvidas por
 * outra janela do mesmo papel. Medido nas 34: 17 ja tinham resposta, 16 eram
 * informativas e alguma janela do papel ja as tinha lido. **Uma** estava de fato
 * em aberto. O aviso que lista 34 para mostrar 1 ensina a nao ler o aviso.
 *
 * E' o grupo de consumo dos brokers: a mensagem vai ao papel, e quando UMA
 * janela do papel a trata, ela esta tratada para o papel. Tratar e':
 *  - **ler** uma mensagem que nao pede resposta;
 *  - **responder** (`enviar --responde-a <id>`) a uma que pede;
 *  - **`feito`**, para quem tratou por fora.
 *
 * A marca e' um arquivo por mensagem, `<papel>/feitas/<id>.json`, criado com
 * `wx`: o primeiro que trata grava, os outros nao sobrescrevem, e ninguem
 * precisa de trava. Um escritor por arquivo e' tambem o que deixa a pasta
 * segura num compartilhamento de rede, onde ler-alterar-gravar JSON comum nao e'.
 *
 * As marcas por janela (`lidos/`) continuam: e' o que `ler` e `status` usam para
 * dizer quem de fato abriu.
 */
const pastaFeitas = (papel) => join(RAIZ, papel, 'feitas');

function marcarFeita(papel, id, como, por) {
  try {
    mkdirSync(pastaFeitas(papel), { recursive: true });
    writeFileSync(join(pastaFeitas(papel), `${id}.json`),
      `${JSON.stringify({ como, por: por ?? null, em: agora() })}\n`, { flag: 'wx' });
    return true;
  } catch { return false; } // ja tratada por alguem: o primeiro registro fica
}

function feitaDe(papel, id) {
  try { return JSON.parse(readFileSync(join(pastaFeitas(papel), `${id}.json`), 'utf8')); } catch { return null; }
}

const pedeResposta = (m) => cabecalho(m.texto, 'requer_resposta') === 'sim';

/** Todas as respostas que existem, em qualquer caixa ou no arquivo: id respondido -> quem respondeu. */
function respostasConhecidas() {
  const r = new Map();
  const pastas = [...Object.keys(topologia().papeis).map((p) => join(RAIZ, p, 'inbox')), join(RAIZ, '_lidos')];
  for (const pasta of pastas) {
    if (!existsSync(pasta)) continue;
    for (const f of readdirSync(pasta)) {
      if (!f.endsWith('.md')) continue;
      let texto = '';
      try { texto = readFileSync(join(pasta, f), 'utf8'); } catch { continue; }
      const alvo = cabecalho(texto, 'responde_a')?.trim();
      if (alvo && !r.has(alvo)) r.set(alvo, cabecalho(texto, 'de_sessao') ?? null);
    }
  }
  return r;
}

/**
 * **A caixa que existia antes das marcas nao pode voltar inteira como novidade.**
 *
 * Na primeira vez que um papel e' olhado sem `feitas/`, o que a historia ja
 * prova vira marca: respondida por alguem, ou informativa e lida por alguma
 * janela do papel. Roda uma vez por papel e por maquina-de-dados; depois disso
 * a pasta existe e o custo some.
 */
function materializarLegado(papel) {
  if (existsSync(pastaFeitas(papel))) return;
  try { mkdirSync(pastaFeitas(papel), { recursive: true }); } catch { return; }
  const lidoPor = new Map();
  const pastaLidos = join(RAIZ, papel, 'lidos');
  if (existsSync(pastaLidos)) {
    for (const f of readdirSync(pastaLidos)) {
      if (!f.endsWith('.json')) continue;
      let ids = [];
      try { ids = JSON.parse(readFileSync(join(pastaLidos, f), 'utf8')); } catch { continue; }
      for (const id of Array.isArray(ids) ? ids : []) if (!lidoPor.has(id)) lidoPor.set(id, f.replace(/\.json$/, ''));
    }
  }
  const respondidas = respostasConhecidas();
  for (const m of mensagens(papel)) {
    if (respondidas.has(m.id)) marcarFeita(papel, m.id, 'respondeu', respondidas.get(m.id));
    else if (lidoPor.has(m.id) && !pedeResposta(m)) marcarFeita(papel, m.id, 'leu', lidoPor.get(m.id));
  }
}

/** A data de envio da mensagem; sem cabecalho, a do proprio id. */
function enviadaEm(m) {
  const d = Date.parse(cabecalho(m.texto, 'data') ?? '');
  if (!Number.isNaN(d)) return d;
  const x = /^(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z/.exec(m.id);
  return x ? Date.parse(`${x[1]}T${x[2]}:${x[3]}:${x[4]}.${x[5]}Z`) : Date.now();
}

/**
 * **Vencida nao e' apagada: sai da lista e vira uma linha.** E' o dead-letter
 * dos brokers sem a parte de mover arquivo: ninguem perde nada, e o `caixa
 * --todas` continua mostrando. O que muda e' que o hook para de repetir, a cada
 * prompt, a mesma mensagem de semanas atras.
 */
const vencida = (m) => Date.now() - enviadaEm(m) > VENCE_DIAS * 86_400_000;

/**
 * O que ESTA sessao ainda tem para tratar — a mesma regra em quatro lugares
 * (`caixa`, `semear`, `esperar` e o hook), e por isso um lugar so'. Nao conta:
 * o que ela ja leu, o que o papel ja tratou, o que e' endereçado a outra
 * sessao, e o proprio eco — em 09/09 uma sessao foi acordada pela mensagem que
 * ela mesma tinha mandado, duas vezes.
 *
 * Vencidas CONTAM aqui; quem decide nao lista-las e' quem mostra.
 */
function pendentesDe(papel, sessao) {
  materializarLegado(papel);
  const lidos = lidosDe(papel, sessao);
  return mensagens(papel).filter((m) => {
    if (lidos.has(m.id)) return false;
    const paraSessao = cabecalho(m.texto, 'para_sessao');
    if (paraSessao && paraSessao !== sessao) return false;
    if (cabecalho(m.texto, 'de_sessao') === sessao) return false;
    return !existsSync(join(pastaFeitas(papel), `${m.id}.json`));
  });
}

function feito(papel, id, o) {
  exigePapel(papel, 'feito');
  const sessao = exigeSessao(o.sessao);
  if (!mensagens(papel).some((m) => m.id === id)) erro(`nao achei ${id} na caixa de ${papel}.`);
  if (marcarFeita(papel, id, 'feito', sessao)) return console.log(`tratada: ${id} (vale para todo o papel "${papel}").`);
  const f = feitaDe(papel, id);
  console.log(`ja estava tratada${f ? ` por ${f.por ?? '?'} em ${f.em} (${f.como})` : ''}.`);
}

function marcarLido(papel, sessao, id) {
  const s = lidosDe(papel, sessao);
  s.add(id);
  gravarJson(caminhoLidos(papel, sessao), [...s].sort());
}

function cabecalho(texto, chave) {
  return new RegExp(`^${chave}: (.+)$`, 'm').exec(texto)?.[1];
}

function mensagens(papel) {
  const pasta = join(RAIZ, papel, 'inbox');
  if (!existsSync(pasta)) return [];
  return readdirSync(pasta).filter((f) => f.endsWith('.md')).sort().map((f) => {
    const texto = readFileSync(join(pasta, f), 'utf8');
    return { id: f.replace(/\.md$/, ''), arquivo: join(pasta, f), texto };
  });
}

function caixa(papel, o) {
  exigePapel(papel, 'caixa');
  const sessao = exigeSessao(o.sessao);
  // **Olhar a caixa E' o sinal de vida.** O vigia chama `caixa` a cada 90 s,
  // entao o `visto_em` se renova sozinho e ninguem precisa lembrar de um
  // comando de heartbeat. Sem isto toda sessao aparecia FRIA depois de 30 min,
  // e o aviso de frescor virava ruido que se aprende a ignorar.
  const minha = decisaoDe(sessao);
  if (minha?.estado === 'entrou' && minha.papel === papel) reavivar(papel, sessao);
  else tocarSinalDeVida(papel, sessao);
  const lidos = lidosDe(papel, sessao);
  const todas = mensagens(papel);

  const registrada = sessoesDe(papel).some((s) => s.sessao === sessao);
  if (!registrada) {
    console.log(`AVISO: "${sessao}" nao esta registrada em "${papel}". Rode: interfone registrar ${papel} ${sessao}\n`);
  }

  // A regra do que esta pendente mora num lugar so' (`pendentesDe`): o que ja
  // foi lido por mim, tratado pelo papel, endereçado a outra sessao, ou e' o meu
  // proprio eco, so' aparece com --todas.
  const pendentes = new Set(pendentesDe(papel, sessao).map((m) => m.id));
  let mostradas = 0;
  let vencidas = 0;
  for (const m of todas) {
    const jaLi = lidos.has(m.id);
    const paraSessao = cabecalho(m.texto, 'para_sessao');
    const tratada = feitaDe(papel, m.id);
    const venceu = pendentes.has(m.id) && vencida(m);
    if (!o.todas) {
      if (!pendentes.has(m.id)) continue;
      if (venceu) { vencidas++; continue; }
    }
    mostradas++;
    const marcas = [
      cabecalho(m.texto, 'prioridade') === 'urgente' ? '[URGENTE]' : '',
      pedeResposta(m) ? '[REQUER RESPOSTA]' : '',
      jaLi ? '[lida]' : '',
      tratada ? `[tratada: ${tratada.como}${tratada.por ? ` por ${tratada.por}` : ''}]` : '',
      venceu ? `[vencida: mais de ${VENCE_DIAS} dias sem tratamento]` : '',
      paraSessao ? `[para ${paraSessao}]` : '',
    ].filter(Boolean).join(' ');
    console.log(`${m.id}${marcas ? `  ${marcas}` : ''}`);
    console.log(`  de: ${cabecalho(m.texto, 'de')} · ${cabecalho(m.texto, 'de_sessao') ?? '?'}`);
    const responde = cabecalho(m.texto, 'responde_a');
    if (responde) console.log(`  responde a: ${responde}`);
    console.log(`  ${cabecalho(m.texto, 'assunto')}`);
  }
  if (vencidas) {
    console.log(`(+${vencidas} vencida(s): sem tratamento ha mais de ${VENCE_DIAS} dias. Ver: interfone caixa ${papel} --todas --sessao ${sessao})`);
  }
  if (!mostradas && !vencidas) console.log(o.todas ? 'caixa vazia' : 'nada novo para esta sessao');
}

function ler(papel, id, o) {
  exigePapel(papel, 'ler');
  const sessao = exigeSessao(o.sessao);
  const m = mensagens(papel).find((x) => x.id === id);
  if (!m) erro(`nao achei ${id} na caixa de ${papel}. Ja foi arquivada? veja _lidos/`);
  process.stdout.write(m.texto);
  // NAO move. Marca. E' a diferenca inteira entre esta ferramenta e a anterior.
  marcarLido(papel, sessao, id);
  if (!pedeResposta(m)) { marcarFeita(papel, id, 'leu', sessao); return; }
  if (feitaDe(papel, id)) return;
  console.log(`\n[interfone] Esta pede resposta, e continua aberta para o papel ate ser tratada:`);
  console.log(`  responder:        echo '...' | interfone enviar ${papel} <destino> '<assunto>' --sessao ${sessao} --responde-a ${id}`);
  console.log(`  tratou por fora:  interfone feito ${papel} ${id} --sessao ${sessao}`);
}

function status(id) {
  for (const papel of Object.keys(topologia().papeis)) {
    const m = mensagens(papel).find((x) => x.id === id);
    if (!m) continue;
    const enviada = cabecalho(m.texto, 'data');
    const min = Math.round((Date.now() - new Date(enviada).getTime()) / 60000);
    console.log(`${id}\n  para: ${papel}  ·  enviada ha ${min} min  ·  ${cabecalho(m.texto, 'assunto')}`);
    materializarLegado(papel);
    const f = feitaDe(papel, id);
    console.log(f ? `  TRATADA pelo papel: ${f.como}${f.por ? ` por ${f.por}` : ''} em ${f.em}`
                  : `  em aberto para o papel${pedeResposta(m) ? ' (pede resposta)' : ''}`);
    const lista = sessoesDe(papel);
    if (!lista.length) return console.log('  NINGUEM registrado neste papel — ninguem leu.');
    for (const s of lista) {
      const leu = lidosDe(papel, s.sessao).has(id);
      console.log(`  ${leu ? 'LIDA por  ' : 'nao lida: '} ${s.sessao}  ${frescor(s)}`);
    }
    return;
  }
  erro(`nao achei ${id} em caixa nenhuma.`);
}

function arquivar(papel, id, o) {
  exigePapel(papel, 'arquivar');
  const m = mensagens(papel).find((x) => x.id === id);
  if (!m) erro(`nao achei ${id} na caixa de ${papel}.`);
  // Tratada pelo papel ja' nao esconde nada de ninguem: e' o caso comum, e nao
  // pede --forcar so' porque uma janela irma nunca a abriu.
  materializarLegado(papel);
  const naoLeram = feitaDe(papel, id) ? []
    : sessoesDe(papel).filter((s) => !lidosDe(papel, s.sessao).has(id));
  if (naoLeram.length && !o.forcar) {
    erro(`${naoLeram.length} sessao(oes) ainda nao leram: ${naoLeram.map((s) => s.sessao).join(', ')}.\n` +
         `  Arquivar agora esconde a mensagem delas. Use --forcar se e' isso mesmo que voce quer.`);
  }
  if (naoLeram.length) {
    console.log(`AVISO: arquivando com --forcar, e ${naoLeram.length} sessao(oes) nunca leram: ` +
                `${naoLeram.map((s) => s.sessao).join(', ')}. Para elas a mensagem some.`);
  }
  const lidos = join(RAIZ, '_lidos');
  mkdirSync(lidos, { recursive: true });
  renameSync(m.arquivo, join(lidos, `${papel}--${id}.md`));
  console.log(`arquivada: ${id} -> _lidos/`);
}

/**
 * Semeia a linha de base do vigia — e **recusa** esconder o que nunca foi lido.
 *
 * A receita antiga mandava semear a partir da saida do `caixa`. Quem tivesse
 * mensagem pendente na hora de semear punha-a na linha de base como "ja avisada"
 * **sem nunca te-la lido**: o vigia jamais dispararia sobre ela, e ninguem
 * lembraria de rodar `caixa` — que e' exatamente o buraco que esta ferramenta
 * existe para fechar, chegando por outra porta.
 *
 * O achado e' da sessao `elcamargo-ai-flow-fe`, em 2026-09-09, que escapou por
 * acaso: leu a mensagem pendente antes de semear porque era a que estava
 * tratando.
 *
 * **Uma metade do relato dela nao procede, e conferi:** a caixa **nao** esvazia,
 * e o `status` continua dizendo a verdade — a mensagem segue listada como nao
 * lida. O que se perde e' so' o **aviso**. Como o vigia existe para ninguem
 * precisar lembrar, perder o aviso basta para ser defeito.
 */
function semear(papel, o) {
  exigePapel(papel, 'semear');
  const sessao = exigeSessao(o.sessao);
  const pendentes = pendentesDe(papel, sessao);

  if (pendentes.length && !o.forcar) {
    console.error(`interfone: ha ${pendentes.length} mensagem(ns) que voce nunca leu.`);
    console.error('  Semear agora poe cada uma na linha de base do vigia, e ele NUNCA vai avisar sobre elas.');
    console.error('  Leia-as primeiro, ou use --forcar se voce ja as tratou por fora.\n');
    for (const m of pendentes) console.error(`  ${m.id}  ${cabecalho(m.texto, 'assunto')}`);
    process.exit(1);
  }

  const arquivo = o.arquivo || join(RAIZ, `.vistos-${papel}-${sessao}.txt`);
  writeFileSync(arquivo, mensagens(papel).map((m) => m.id).join('\n') + '\n');
  console.log(`linha de base escrita em ${arquivo} (${mensagens(papel).length} id(s)).`);
  if (pendentes.length) {
    console.log(`AVISO: ${pendentes.length} delas voce NUNCA leu, e o vigia nao vai avisar. Elas continuam no \`caixa\`.`);
  }
  console.log(`Aponte o vigia para esse arquivo.`);
}

// ─── travas ───────────────────────────────────────────────────────────────────

/**
 * **A trava e' a existencia do arquivo** (3.2.0).
 *
 *     _travas/<recurso>.json   { recurso, papel, sessao, motivo, desde, maquina }
 *
 * Criar com `wx` (O_CREAT|O_EXCL) e' atomico no disco local, em SMB e em NFS: de
 * duas janelas que travam o mesmo recurso no mesmo instante, uma cria e a outra
 * recebe `EEXIST` — sem porta, sem ler-mudar-gravar, sem relogio de ninguem.
 * Quem e' dona reescreve o proprio arquivo; soltar e' apagar.
 */
const pastaTravas = () => join(RAIZ, '_travas');
const caminhoTrava = (recurso) => join(pastaTravas(), `${seguro(recurso)}.json`);
function lerTravas() {
  migrarRegistros();
  return jsonsDa(pastaTravas()).map((x) => x.dado).sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
}

function travar(papel, recurso, motivo, o) {
  exigePapel(papel, 'travar');
  const sessao = exigeSessao(o.sessao);
  if (!recurso) erro('travar <papel> <recurso> "<motivo>"  — o recurso e a branch, o worktree ou a atividade');
  if (!motivo || motivo.trim().length < 8) erro('o motivo precisa dizer ate quando e por que.');
  migrarRegistros();
  const c = caminhoTrava(recurso);
  const minha = { recurso, papel, sessao, motivo, desde: agora(), maquina: MAQUINA };
  mkdirSync(pastaTravas(), { recursive: true });
  try {
    writeFileSync(c, `${JSON.stringify(minha, null, 2)}\n`, { flag: 'wx' });
  } catch (e) {
    if (e.code !== 'EEXIST') throw e;
    const dona = lerJsonTolerante(c);
    if (!dona) erro(`"${recurso}" esta sendo travado agora por outra janela (arquivo ainda ilegivel). Rode \`interfone travas\` em instantes.`);
    if (dona.sessao !== sessao) {
      erro(`"${recurso}" ja esta travado por ${dona.sessao} (${dona.papel}) desde ${dona.desde}.\n` +
           `  Motivo: ${dona.motivo}\n  Fale com ela antes. Para assumir mesmo assim: destravar e travar de novo.`);
    }
    gravarJson(c, minha); // a dona renova o motivo: o arquivo e' dela
  }
  console.log(`travado: ${recurso}  por ${sessao}`);
}

function travas() {
  const lista = lerTravas();
  if (!lista.length) return console.log('nenhuma trava. Ninguem reivindicou nada.');
  for (const t of lista) {
    const viva = sessoesDe(t.papel).find((s) => s.sessao === t.sessao);
    const est = viva ? frescor(viva) : '(sessao NAO REGISTRADA — trava provavelmente orfa)';
    console.log(`${t.recurso}\n  ${t.sessao} (${t.papel}) desde ${t.desde}  ${est}\n  ${t.motivo}`);
  }
}

function destravar(recurso, o) {
  const sessao = exigeSessao(o.sessao);
  migrarRegistros();
  const c = caminhoTrava(recurso);
  const dona = lerJsonTolerante(c);
  if (!dona && !existsSync(c)) erro(`"${recurso}" nao esta travado.`);
  if (dona && dona.sessao !== sessao && !o.forcar) {
    erro(`"${recurso}" e de ${dona.sessao}, nao sua. Use --forcar se ela morreu.`);
  }
  try { unlinkSync(c); } catch { /* soltaram junto: o efeito e' o mesmo */ }
  console.log(`destravado: ${recurso}`);
}

// ─── o papel deste repositorio, e a decisao desta sessao ─────────────────────

/**
 * **Por que o papel mora num arquivo do repositorio.**
 *
 * Ate 09/09/2026 o papel era digitado a mao em todo comando, e o mapa de quem
 * e' quem vivia so' no `topologia.json`, dentro da pasta da ferramenta. Quem
 * abrisse um chat num repositorio novo nao tinha como saber que o interfone
 * existia, muito menos de que papel aquele repositorio participava.
 *
 * `.interfone.json` na raiz responde isso onde a pergunta nasce. A janela
 * seguinte ja entra sabendo, sem ninguem lembrar de nada.
 */
function acharArquivoRepo(inicio) {
  let d = resolve(inicio);
  for (;;) {
    const alvo = join(d, ARQ_REPO);
    if (existsSync(alvo)) return alvo;
    const pai = dirname(d);
    if (pai === d) return null;
    d = pai;
  }
}

function papelDoRepo(inicio) {
  const arquivo = acharArquivoRepo(inicio);
  if (!arquivo) return null;
  const d = lerJson(arquivo, {});
  return d.papel ? { papel: d.papel, arquivo, raizRepo: dirname(arquivo) } : null;
}

/**
 * **Zero configuracao para quem ja esta no mapa.** O `topologia.json` ja diz o
 * repositorio de cada papel desde o primeiro dia. Exigir tambem um arquivo no
 * repo para reconhece-lo seria pedir duas vezes a mesma informacao — e deixaria
 * os repositorios ja declarados sem resposta ate alguem escrever o arquivo.
 *
 * O arquivo continua sendo a fonte quando existe: ele e' a decisao explicita, e
 * o mapa e' a inferencia.
 */
function papelPorTopologia(raizRepo) {
  const alvo = resolve(raizRepo);
  for (const [papel, d] of Object.entries(topologia().papeis)) {
    if (!d?.repositorio) continue;
    const r = resolve(d.repositorio);
    if (alvo === r || alvo.startsWith(`${r}/`)) return { papel, repositorio: r };
  }
  return null;
}

function gravarPapelDoRepo(raizRepo, papel) {
  const alvo = join(raizRepo, ARQ_REPO);
  const d = lerJson(alvo, {});
  d.papel = papel;
  d.porque ??= 'De que papel do interfone este repositorio participa. Quem abre um chat aqui entra neste papel.';
  gravarJson(alvo, d);
  return alvo;
}

/**
 * O nome da sessao: o repositorio mais dois caracteres do id da janela.
 *
 * O repositorio sozinho nao serve — foi exatamente a premissa que quebrou no
 * `canal.mjs`, com duas janelas no mesmo papel. Os dois caracteres vem do id
 * que o harness da a' sessao, entao duas janelas do mesmo repo se distinguem, e
 * a MESMA janela reaberta continua com o mesmo nome.
 */
function nomeDeSessao(raizRepo, idSessao, tamanho = 2) {
  const sufixo = (idSessao || '').replace(/[^a-z0-9]/gi, '').slice(0, tamanho);
  if (!sufixo) return null; // sem id nao ha nome: ver `exigeNomeDeSessao`
  return `${basename(resolve(raizRepo))}-${sufixo}`;
}

/**
 * **Nome inventado e' pior que nome ausente.**
 *
 * A primeira versao caia para o sufixo `xx` quando ninguem passava id. Duas
 * janelas do mesmo repositorio viravam a MESMA sessao — a premissa exata que
 * derrubou o `canal.mjs` — e, pior, o nome inventado nao batia com o que o hook
 * calcula do id real: a decisao ficava gravada num nome e a entrega era
 * conferida noutro, cada um em silencio.
 *
 * O id da janela nao e' adivinhavel, mas esta' a' vista de quem chama: o
 * diretorio de scratchpad da sessao termina nele.
 */
function exigeNomeDeSessao(raizRepo, idSessao) {
  const nome = nomeDeSessao(raizRepo, idSessao);
  if (nome) return nome;
  erro('nao sei que janela e voce, e inventar um nome faria duas janelas virarem uma.\n' +
       '  O hook imprime o comando ja' + "'" + ' com o --sessao certo: use aquele.\n' +
       '  Sem ele: os dois primeiros caracteres do id desta sessao (o final do caminho\n' +
       '  do seu scratchpad) sao o sufixo. Ex.: interfone entrar --id <id-da-sessao>');
}

/**
 * A decisao de cada janela, num arquivo dela (3.2.0): `_decisoes/<sessao>.json`.
 * Como no registro, quem decide e' quem escreve, e ninguem mais.
 */
const caminhoDecisao = (sessao) => join(RAIZ, '_decisoes', `${seguro(sessao)}.json`);
const decisaoDe = (sessao) => { migrarRegistros(); return lerJsonTolerante(caminhoDecisao(sessao)); };

/**
 * **Dois caracteres sao 256 nomes, e 20 janelas ja colidem mais do que nao.**
 *
 * O sufixo vem de um id hexadecimal. Em 25/11/2026 um repositorio tinha 52
 * janelas no historico e 3 prefixos repetidos; noutro, `d54ae5e8` e `d5f97ae5`
 * eram as duas `acme-portal-d5`. Com o nome igual, o `fim` de uma tirava a
 * outra do registro, e as duas dividiam a mesma caixa.
 *
 * A decisao guarda o id inteiro de quem a tomou. Se o nome curto ja pertence a
 * OUTRO id, esta janela usa quatro caracteres. Os nomes que ja existem nao
 * mudam; decisao antiga, sem id, fica com a primeira janela que a usar.
 */
function nomeDaJanela(raizRepo, idSessao) {
  const curto = nomeDeSessao(raizRepo, idSessao);
  if (!curto || !idSessao) return curto;
  const d = decisaoDe(curto);
  if (d?.id && d.id !== idSessao) return nomeDeSessao(raizRepo, idSessao, 4);
  return curto;
}

/** Grava o id na decisao que ainda nao tem: a partir dai o nome curto e' dela. */
function adotarDecisao(sessao, idSessao) {
  try {
    const d = decisaoDe(sessao);
    if (!d || d.id) return;
    gravarJson(caminhoDecisao(sessao), { ...d, id: idSessao });
  } catch { /* sem o id, a colisao so' nao e' detectada: igual a antes */ }
}

/**
 * A decisao fica gravada porque **recusar tambem e' resposta**. Sem registrar o
 * "nao", o lembrete voltaria a cada mensagem para sempre — e lembrete que se
 * aprende a ignorar e' pior que lembrete nenhum.
 */
function gravarDecisao(sessao, estado, extra = {}) {
  migrarRegistros();
  gravarJson(caminhoDecisao(sessao), { estado, em: agora(), ...extra });
}

function criarPapel(papel, raizRepo, descricao) {
  comTrava('topologia', () => {
    const caminho = join(RAIZ, 'topologia.json');
    const t = lerJson(caminho, { papeis: {}, arestas: [] });
    t.papeis[papel] = {
      repositorio: raizRepo,
      descricao: descricao || `Criado por "interfone entrar" em ${agora()}.`,
    };
    gravarJson(caminho, t);
  });
}

function entrar(papelArg, o) {
  const raizRepo = resolve(o.repo || process.cwd());
  const doRepo = papelDoRepo(raizRepo);
  const papel = papelArg || doRepo?.papel || papelPorTopologia(raizRepo)?.papel;
  const sessao = o.sessao || process.env.INTERFONE_SESSAO
    || nomeDaJanela(doRepo?.raizRepo ?? raizRepo, o.id)
    || exigeNomeDeSessao(doRepo?.raizRepo ?? raizRepo, o.id);
  const t = topologia();

  if (!papel) {
    erro(`este repositorio nao declara papel (nao ha ${ARQ_REPO} aqui nem acima, e ele nao esta no topologia.json).\n` +
         `  Papeis que existem: ${Object.keys(t.papeis).join(', ')}\n` +
         `  entrar num deles:   interfone entrar <papel>\n` +
         `  criar um novo:      interfone entrar <papel> --novo`);
  }

  if (!t.papeis[papel]) {
    if (!o.novo) {
      erro(`"${papel}" ainda nao e' papel. Papeis: ${Object.keys(t.papeis).join(', ')}\n` +
           `  Para criar este:  interfone entrar ${papel} --novo`);
    }
    criarPapel(papel, raizRepo, o.descricao);
    console.log(`papel "${papel}" criado, com repositorio ${raizRepo}.`);
    console.log(`ATENCAO: ele ainda nao fala com ninguem. Quem pode falar com quem e' declarado:`);
    console.log(`  interfone ligar ${papel} <outro> --mao-dupla\n`);
  }

  registrar(papel, sessao);

  if (doRepo?.papel !== papel) {
    const alvo = gravarPapelDoRepo(raizRepo, papel);
    console.log(`\ngravado em ${alvo}: este repositorio participa de "${papel}".`);
    console.log(`A proxima janela aberta aqui ja entra sabendo.`);
  }
  gravarDecisao(sessao, 'entrou', { papel, repo: raizRepo, ...(o.id ? { id: o.id } : {}) });

  console.log('');
  caixa(papel, { ...o, sessao });
}

/**
 * A baixa ao fechar a janela. Sem ela, `quem` acumulava sessao morta e o unico
 * sinal era o frescor — que nao distingue "fechou" de "esta pensando ha 40 min".
 *
 * **Trava nao se solta sozinha aqui.** Uma trava pode representar trabalho
 * pela metade, e solta-la em silencio no fim da sessao entrega a branch a quem
 * chegar depois sem ninguem decidir isso. Ela vira ORFA no `travas`, que e'
 * visivel e nao e' automatico.
 */
function sair(o) {
  const sessao = exigeSessao(o.sessao);
  migrarRegistros();
  let de = null;
  const raiz = join(RAIZ, '_sessoes');
  for (const pasta of existsSync(raiz) ? readdirSync(raiz) : []) {
    try { unlinkSync(join(raiz, pasta, `${seguro(sessao)}.json`)); de = doSeguro(pasta); } catch { /* nao estava neste papel */ }
  }
  try { unlinkSync(caminhoLembrado(sessao)); } catch { /* nunca foi lembrada */ }
  console.log(de ? `baixa: ${sessao} saiu de "${de}".` : `"${sessao}" nao estava registrada.`);
  const minhas = lerTravas().filter((t) => t.sessao === sessao);
  if (minhas.length) {
    console.log(`AVISO: ${minhas.length} trava(s) desta sessao ficam ORFAS — ninguem as soltou:`);
    for (const t of minhas) console.log(`  ${t.recurso} — ${t.motivo}`);
  }
}

function recusar(o) {
  const sessao = exigeSessao(o.sessao);
  gravarDecisao(sessao, 'recusou', o.id ? { id: o.id } : {});
  console.log(`ok: nao lembro mais o interfone nesta sessao (${sessao}).`);
  console.log(`Para mudar de ideia a qualquer momento:  interfone entrar`);
}

function ligar(a, b, o) {
  exigePapel(a, 'ligar'); exigePapel(b, 'ligar');
  comTrava('topologia', () => {
    const caminho = join(RAIZ, 'topologia.json');
    const t = lerJson(caminho, { papeis: {}, arestas: [] });
    const por = (x, y) => { if (!t.arestas.some(([p, q]) => p === x && q === y)) t.arestas.push([x, y]); };
    por(a, b);
    if (o.maoDupla) por(b, a);
    gravarJson(caminho, t);
  });
  console.log(`ligado: ${a} -> ${b}${o.maoDupla ? `, e ${b} -> ${a}` : ''}`);
  if (!o.maoDupla) console.log(`(mao unica: ${b} ainda nao pode responder. --mao-dupla declara a volta.)`);
}

// ─── plantao: uma espera por janela, que so' acorda pelo que nao pode esperar ─

/**
 * **A regra da 3.1.0 deixava a janela surda entre dois prompts.** "So' arme o
 * `esperar` com `--responde-a`" acabou com o vigia que acordava para dizer
 * "nada", mas a pergunta de OUTRO papel, que nao responde a nada desta janela,
 * passou a esperar a pessoa voltar a digitar. Em 02/12/2026 uma janela propos o
 * meio-termo, e e' isto: um `esperar --plantao` por janela, em segundo plano,
 * que so' termina pelo que pede acao — pergunta (`requer_resposta`), urgencia,
 * ou a resposta a uma pergunta desta propria janela. O informativo fica para o
 * hook do proximo prompt, como sempre.
 *
 * **Um plantao por sessao**, provado por arquivo em `_esperas/`: na mesma
 * maquina o pid diz se ele vive; de outra maquina, o `visto_em` renovado a cada
 * 5 minutos. Sem isso, uma janela que rearma por engano empilha esperas, e cada
 * uma acorda a janela pela mesma mensagem.
 *
 * **Duas janelas do mesmo papel nao acordam as duas.** A mensagem para o papel
 * (sem `para_sessao`) e' de quem esta de plantao ha mais tempo; o primeiro que a
 * reivindica em `_esperas/_acordou/` leva, e os outros a poem na linha de base.
 */
const pastaEsperas = () => join(RAIZ, '_esperas');
const caminhoPlantao = (sessao) => join(pastaEsperas(), `${seguro(sessao)}.json`);
const caminhoLembrado = (sessao) => join(pastaEsperas(), `${seguro(sessao)}.lembrado`);
const pastaAcordou = () => join(pastaEsperas(), '_acordou');
const SINAL_PLANTAO_MS = 5 * 60_000;

function plantaoVivo(d) {
  if (!d?.pid || !d.visto_em) return false;
  // O sinal e' renovado a cada 5 min ou a cada varredura, o que vier depois.
  const folga = Math.max(10 * 60_000, 3 * (Number(d.intervalo_ms) || 0));
  if (Date.now() - new Date(d.visto_em).getTime() > folga) return false;
  if (d.maquina !== MAQUINA) return true; // pid de outra maquina nao se pergunta daqui
  try { process.kill(d.pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
}

/** O plantao vivo da sessao, ou null. */
const plantaoDe = (sessao) => {
  const d = lerJsonTolerante(caminhoPlantao(sessao));
  return plantaoVivo(d) ? d : null;
};

/** Os plantoes vivos do papel, do mais antigo para o mais novo. */
function plantoesDoPapel(papel) {
  return jsonsDa(pastaEsperas()).map((x) => x.dado).filter((d) => d.papel === papel && plantaoVivo(d))
    .sort((a, b) => String(a.desde).localeCompare(String(b.desde)) || String(a.sessao).localeCompare(String(b.sessao)));
}

const receitaPlantao = (sessao) => `interfone esperar --plantao --sessao ${sessao}`;

/**
 * Toma o posto da sessao. Devolve null se tomou, ou o plantao que ja esta la'.
 * Criacao exclusiva (`wx`): dois plantoes armados no mesmo instante nao entram
 * os dois. Arquivo de plantao morto e' tomado; arquivo ilegivel e recem-criado
 * e' de alguem gravando agora, e conta como vivo.
 */
function tomarPlantao(registro) {
  const c = caminhoPlantao(registro.sessao);
  mkdirSync(dirname(c), { recursive: true });
  for (let tentativa = 0; tentativa < 3; tentativa++) {
    try { writeFileSync(c, `${JSON.stringify(registro, null, 2)}\n`, { flag: 'wx' }); return null; } catch (e) {
      if (e.code !== 'EEXIST') throw e;
      const outro = lerJsonTolerante(c);
      if (plantaoVivo(outro)) return outro;
      if (!outro) {
        try { if (Date.now() - statSync(c).mtimeMs < 10_000) return { pid: '?', maquina: '?', desde: '?' }; } catch { /* sumiu */ }
      }
      try { unlinkSync(c); } catch { /* outro ja' tirou */ }
    }
  }
  return lerJsonTolerante(c) ?? { pid: '?', maquina: '?', desde: '?' };
}

/** Solta o posto — so' se ainda for deste processo. */
function soltarPlantao(sessao) {
  try {
    const d = lerJsonTolerante(caminhoPlantao(sessao));
    if (d && d.pid === process.pid && d.maquina === MAQUINA) unlinkSync(caminhoPlantao(sessao));
  } catch { /* ja' nao existe */ }
}

/** Reivindicacao que vence antes da mensagem: a pasta nao cresce para sempre. */
function podarAcordou() {
  try {
    const limite = Date.now() - VENCE_DIAS * 86_400_000;
    for (const f of readdirSync(pastaAcordou())) {
      try { if (statSync(join(pastaAcordou(), f)).mtimeMs < limite) unlinkSync(join(pastaAcordou(), f)); } catch {}
    }
  } catch { /* pasta ainda nao existe */ }
}

/** O primeiro que cria o arquivo leva a mensagem. */
function reivindicar(id, sessao) {
  try {
    mkdirSync(pastaAcordou(), { recursive: true });
    writeFileSync(join(pastaAcordou(), seguro(id)), `${sessao}\n`, { flag: 'wx' });
    return true;
  } catch { return false; }
}
const reivindicada = (id) => existsSync(join(pastaAcordou(), seguro(id)));

/** A sessao que fez a pergunta que `responde_a` aponta; o id e' `<data>-<papel>-<sessao>`. */
function autorDoId(id) {
  const x = /^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z-(.+)$/.exec(String(id ?? '').trim());
  return x ? x[1] : null;
}

// ─── esperar: o vigia que so' acorda com mensagem ────────────────────────────

/**
 * **Acordar custa um turno, e um turno custa o contexto inteiro da janela.**
 *
 * O harness so' traz o modelo de volta por dois caminhos: um prompt da pessoa,
 * ou o fim de uma tarefa em segundo plano. O vigia antigo era um laco com prazo:
 * vencia, acordava o modelo sem mensagem nenhuma, o modelo escrevia "venceu de
 * novo, caixa sem novidade" e armava outro. Em 26/11/2026 uma janela mostrava
 * a mesma dupla de linhas repetida pela tela inteira — cada uma um turno pago
 * para dizer "nada".
 *
 * `esperar` inverte isso: ele **so' termina quando ha' o que entregar**, e por
 * isso roda como tarefa em segundo plano (que acorda uma vez, ao terminar), e
 * nao como monitor (que acorda a cada prazo vencido e pede para ser rearmado).
 * Sem `--responde-a`, acorda com a primeira mensagem que chegar DEPOIS de ele
 * comecar; o que ja estava pendente e' assunto do hook. Com `--responde-a`,
 * acorda com a resposta — inclusive se ela ja estiver na caixa.
 *
 * Enquanto espera, mantem o sinal de vida (a janela parada esperando resposta
 * esta viva, e nao FRIA). Se a sessao sair do registro — o `SessionEnd` da
 * baixa — ele encerra sem repor ninguem: vigia de janela fechada nao pode
 * manter um fantasma no `quem`.
 *
 * Na maquina, o aviso de mudanca da pasta acorda na hora; a varredura a cada
 * `--intervalo` segundos e' a rede de seguranca, e e' o que funciona numa pasta
 * compartilhada em rede, onde a escrita de outra maquina nao gera aviso.
 */
function esperar(papelArg, o) {
  const sessao = exigeSessao(o.sessao);
  const minha = decisaoDe(sessao);
  const papel = papelArg || minha?.papel;
  if (!papel) erro(`nao sei o papel de "${sessao}". Passe-o: interfone esperar <papel> --sessao ${sessao}`);
  exigePapel(papel, 'esperar');
  if (!sessoesDe(papel).some((s) => s.sessao === sessao)) {
    if (minha?.estado === 'entrou' && minha.papel === papel) reavivar(papel, sessao);
    else erro(`"${sessao}" nao entrou em "${papel}". Entre primeiro: interfone entrar --sessao ${sessao}`);
  }

  const intervaloMs = Math.max(5, Number(o.intervalo) || 30) * 1000;
  const prazoMs = Math.max(1, Number(o.max) || 24 * 60) * 60_000;

  if (o.plantao) {
    if (o.respondeA) erro('--plantao e --responde-a nao se combinam: o plantao ja acorda com a resposta a uma pergunta desta janela.');
    const outro = tomarPlantao({ sessao, papel, pid: process.pid, maquina: MAQUINA, modo: 'plantao',
                                 desde: agora(), visto_em: agora(), intervalo_ms: intervaloMs });
    if (outro) {
      console.log(`[interfone] "${sessao}" ja esta de plantao (pid ${outro.pid} em ${outro.maquina}, desde ${outro.desde}). Nada a armar.`);
      process.exit(0);
    }
    process.on('exit', () => soltarPlantao(sessao));
    podarAcordou();
  }

  const linhaDeBase = new Set(pendentesDe(papel, sessao).map((m) => m.id));
  const eu = `${papel}-${sessao}`;
  const urgente = (m) => cabecalho(m.texto, 'prioridade') === 'urgente';

  /**
   * O que acorda o plantao. Tudo que ele decide que NAO e' dele vai para a linha
   * de base, e nao volta a ser pesado; a excecao e' a mensagem que espera a
   * vez — outro plantao mais antigo ainda nao a reivindicou, e se ele morrer
   * antes, ela passa a ser desta janela.
   */
  const acordaComTudo = plantaoAcordaComTudo();
  const quePlantao = (m) => {
    const fora = () => { linhaDeBase.add(m.id); return false; };
    if (linhaDeBase.has(m.id)) return false;
    if (anunciadasDe(papel, sessao).has(m.id)) return fora(); // a janela ja' a viu num prompt
    const autor = autorDoId(cabecalho(m.texto, 'responde_a'));
    if (autor === eu) return true; // a resposta a uma pergunta desta janela
    if (!pedeResposta(m) && !urgente(m) && !acordaComTudo) return fora(); // informativa: fica para o hook
    if (cabecalho(m.texto, 'para_sessao')) return true; // endereçada a esta janela: so' ela a ve'
    if (autor?.startsWith(`${papel}-`) && plantaoDe(autor.slice(papel.length + 1))) return fora(); // de quem perguntou
    if (reivindicada(m.id)) return fora();
    const deSessao = cabecalho(m.texto, 'de_sessao');
    const primeiro = plantoesDoPapel(papel).find((p) => p.sessao !== deSessao);
    if (primeiro && primeiro.sessao !== sessao) return false; // a vez e' do plantao mais antigo
    return reivindicar(m.id, sessao) || fora();
  };

  const quer = o.respondeA
    ? (m) => cabecalho(m.texto, 'responde_a')?.trim() === o.respondeA
    : o.plantao ? quePlantao : (m) => !linhaDeBase.has(m.id);
  const fim = Date.now() + prazoMs;
  let ultimoSinal = Date.now();

  const encerrar = (linhas) => { for (const l of linhas) console.log(l); process.exit(0); };

  /**
   * **Morrer calado deixa a janela surda sem aviso.** Em 02/12/2026 o `esperar`
   * de uma janela foi morto por fora (um `pkill` largo demais em outra janela) e
   * saiu sem uma linha: a janela so' soube pela falha da tarefa, se reparou, e
   * nada dizia que era para rearmar. Quem mandou a sugestao foi ela. Sinal que
   * da' para tratar sai com o nome do sinal e a receita; `SIGKILL` nao da', e
   * esse caso fica com o posto de pid morto, que o proximo plantao toma.
   */
  const rearme = o.respondeA ? `interfone esperar --sessao ${sessao} --responde-a ${o.respondeA}` : receitaPlantao(sessao);
  for (const sinal of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
    process.on(sinal, () => encerrar([
      `[interfone] esperar encerrado por ${sinal}, sem mensagem: esta janela ficou sem espera.`,
      `Se nao foi voce, rearme EM SEGUNDO PLANO (Bash run_in_background, nunca Monitor):  ${rearme}`,
    ]));
  }

  const sinalDeVida = () => {
    tocarSinalDeVida(papel, sessao);
    if (!o.plantao) return;
    const d = lerJsonTolerante(caminhoPlantao(sessao));
    if (d && (d.pid !== process.pid || d.maquina !== MAQUINA)) {
      encerrar([`[interfone] outro plantao assumiu "${sessao}" (pid ${d.pid} em ${d.maquina}); este encerra sem mensagem.`]);
    }
    try { gravarJson(caminhoPlantao(sessao), { ...(d ?? {}), sessao, papel, pid: process.pid, maquina: MAQUINA,
      modo: 'plantao', desde: d?.desde ?? agora(), visto_em: agora(), intervalo_ms: intervaloMs }); } catch { /* tenta na proxima */ }
  };

  const olhar = () => {
    const chegaram = pendentesDe(papel, sessao).filter(quer);
    if (chegaram.length) {
      // O hook do proximo prompt nao repete o que o esperar ja' entregou.
      try {
        const vistas = anunciadasDe(papel, sessao);
        for (const m of chegaram) vistas.add(m.id);
        const vivas = new Set(pendentesDe(papel, sessao).map((m) => m.id));
        gravarJson(caminhoAnunciadas(papel, sessao), [...vistas].filter((id) => vivas.has(id)).sort());
      } catch { /* repetir uma vez e' melhor que quebrar */ }
      const motivo = o.respondeA ? ` (resposta a ${o.respondeA})` : o.plantao ? ' (plantao)' : '';
      const linhas = [`[interfone] chegou em "${papel}"${motivo}:`];
      for (const m of chegaram) {
        const marcas = [urgente(m) && 'URGENTE', pedeResposta(m) && 'PEDE RESPOSTA',
                        autorDoId(cabecalho(m.texto, 'responde_a')) === eu && 'RESPONDE A VOCE'].filter(Boolean);
        linhas.push(`  ${m.id}${marcas.length ? `  [${marcas.join(', ')}]` : ''}`,
                    `    de: ${cabecalho(m.texto, 'de')} · ${cabecalho(m.texto, 'de_sessao') ?? '?'}`,
                    `    ${cabecalho(m.texto, 'assunto')}`);
      }
      linhas.push(`Leia com:  interfone ler ${papel} <id> --sessao ${sessao}`);
      if (o.plantao) {
        linhas.push(`Depois de tratar, rearme o plantao EM SEGUNDO PLANO (Bash run_in_background, nunca Monitor):`,
                    `  ${receitaPlantao(sessao)}`);
      }
      encerrar(linhas);
    }
    if (!sessoesDe(papel).some((s) => s.sessao === sessao)) {
      encerrar([`[interfone] "${sessao}" saiu do registro de "${papel}"; esperar encerrado sem mensagem.`]);
    }
    if (Date.now() - ultimoSinal > SINAL_PLANTAO_MS) { sinalDeVida(); ultimoSinal = Date.now(); }
    if (Date.now() > fim) {
      encerrar([o.plantao
        ? `[interfone] ${Math.round(prazoMs / 60_000)} min de plantao e nada pediu acao em "${papel}". Rearme UMA vez, em segundo plano:  ${receitaPlantao(sessao)}`
        : `[interfone] esperei ${Math.round(prazoMs / 60_000)} min e nada chegou em "${papel}". Nao rearme por rotina: o hook entrega no proximo prompt.`]);
    }
  };

  olhar();
  let adiado = null;
  try {
    const pasta = join(RAIZ, papel, 'inbox');
    mkdirSync(pasta, { recursive: true });
    // Em pasta de rede o aviso pode nunca chegar, ou chegar como erro depois de
    // armado: o erro e' engolido e a varredura segue valendo.
    watch(pasta, () => { clearTimeout(adiado); adiado = setTimeout(olhar, 300); }).on('error', () => {});
  } catch { /* sem aviso da pasta (rede, por exemplo): a varredura resolve */ }
  setInterval(olhar, intervaloMs);
}

// ─── o hook: o unico jeito de isto acontecer sem alguem lembrar ──────────────

/**
 * **Uma obrigacao escrita em prosa nao acontece.**
 *
 * O interfone existia ha dois dias, num diretorio fora de todo repositorio, e
 * uma sessao inteira do `ai-flow` passou sem saber que ele existia. A causa nao
 * foi ma vontade: nao havia nada, em lugar nenhum, que uma janela nova lesse.
 *
 * **O que o hook consegue e o que nao consegue.** Ele imprime; ele nao abre
 * dialogo. A pergunta "voce quer entrar?" e' feita pelo assistente, a partir do
 * que este texto injeta no contexto — isso e' conselho, e conselho falha. A
 * defesa e' o lembrete VOLTAR a cada mensagem enquanto a decisao nao existir:
 * o esquecimento custa uma mensagem, nao a sessao inteira.
 *
 * A entrega da caixa, essa sim, e' mecanismo: nao depende de ninguem lembrar.
 */
function lerStdinSeguro() {
  try {
    if (process.stdin.isTTY) return '';
    return readFileSync(0, 'utf8');
  } catch { return ''; }
}

/**
 * **A janela sem plantao ouve a receita.** No inicio (abrir, retomar, depois de
 * compactar) toda vez que nao houver plantao vivo; no prompt, uma vez so' por
 * sessao — o lembrete repetido a cada mensagem viraria o ruido que se aprende a
 * ignorar. Quem decide armar e' a janela: o hook so' imprime.
 */
function lembrarPlantao(evento, sessao) {
  try {
    if (evento !== 'inicio' && evento !== 'mensagem') return;
    if (plantaoDe(sessao)) return;
    if (evento === 'mensagem') {
      if (existsSync(caminhoLembrado(sessao))) return;
      mkdirSync(pastaEsperas(), { recursive: true });
      writeFileSync(caminhoLembrado(sessao), `${agora()}\n`);
    }
    console.log(`[interfone] esta janela nao esta de plantao: pergunta de outro papel so' chega no proximo prompt.`);
    console.log(`  Para ser acordado, rode EM SEGUNDO PLANO (Bash run_in_background, nunca Monitor):  ${receitaPlantao(sessao)}`);
  } catch { /* lembrete e' conselho: nunca derruba o hook */ }
}

function hook(evento, o) {
  const bruto = lerStdinSeguro();
  let j = {};
  try { j = bruto ? JSON.parse(bruto) : {}; } catch { j = {}; }

  // **Subagente nao e' a janela.** Ele chega com o MESMO session_id dela, e o
  // harness dispara hook dentro dele (SessionStart:compact quando o contexto do
  // subagente compacta). Sem esta guarda, em 01/12/2026 um subagente do step 8
  // de uma janela recebeu o anuncio de uma mensagem de outro papel e a marcou
  // como anunciada: a janela, no prompt seguinte, so' viu "ja listadas nesta
  // sessao" de algo que nunca viu. O mesmo caminho daria baixa da janela no
  // fim de um subagente. O harness poe `agent_id` na entrada de todo hook que
  // roda num subagente; o transcript em `/subagents/` e' a segunda prova.
  if (j.agent_id || /[\\/]subagents[\\/]/.test(j.transcript_path || '')) return;

  const cwd = resolve(j.cwd || process.env.CLAUDE_PROJECT_DIR || process.cwd());
  const id = j.session_id || process.env.CLAUDE_SESSION_ID || '';
  const doRepo = papelDoRepo(cwd);
  const sessao = o.sessao || nomeDaJanela(doRepo?.raizRepo ?? cwd, id);
  if (!sessao) return; // o harness nao mandou id: calar e' melhor que inventar
  const decisao = decisaoDe(sessao);
  if (decisao && !decisao.id && id && !o.sessao) adotarDecisao(sessao, id);
  const comId = id ? ` --id ${id}` : '';

  if (evento === 'fim') {
    if (decisao?.estado === 'entrou') sair({ sessao });
    return;
  }

  if (decisao?.estado === 'recusou') return; // ele ja respondeu. Silencio e' a resposta.

  if (decisao?.estado === 'entrou') {
    const papel = decisao.papel;
    if (!topologia().papeis[papel]) return;
    reavivar(papel, sessao); // cada prompt e' sinal de vida, e repoe quem foi tirado
    lembrarPlantao(evento, sessao);
    const pendentes = pendentesDe(papel, sessao);
    if (!pendentes.length) return; // silencio e' o comportamento correto quase sempre
    const urgente = (m) => cabecalho(m.texto, 'prioridade') === 'urgente';
    const jaVistas = anunciadasDe(papel, sessao);

    // Grava ANTES de imprimir: se o processo morrer no meio, o pior desfecho e'
    // repetir uma vez, nunca engolir uma mensagem que ninguem viu.
    try { gravarJson(caminhoAnunciadas(papel, sessao), pendentes.map((m) => m.id).sort()); } catch { /* repetir e' melhor que quebrar */ }

    // Vencida e' anunciada UMA vez, como contagem, e depois cala: a lembranca
    // por prompt fica para o que ainda e' recente.
    const novas = pendentes.filter((m) => !vencida(m));
    const vencidasIneditas = pendentes.filter((m) => vencida(m) && !jaVistas.has(m.id));
    const linhaVencidas = () => {
      if (!vencidasIneditas.length) return;
      const u = vencidasIneditas.filter(urgente).length;
      console.log(`  (+${vencidasIneditas.length} vencida(s), sem tratamento ha mais de ${VENCE_DIAS} dias${u ? `, ${u} URGENTE(S)` : ''} — interfone caixa ${papel} --todas --sessao ${sessao})`);
    };
    const urgentes = novas.filter(urgente).length;
    const ineditas = novas.filter((m) => !jaVistas.has(m.id));
    const repetidas = novas.length - ineditas.length;

    if (!ineditas.length && vencidasIneditas.length) {
      console.log(`[interfone] nada recente em "${papel}".`);
      linhaVencidas();
      return;
    }
    if (!novas.length) return; // so' vencidas, ja anunciadas: silencio

    if (!ineditas.length) {
      // Nada novo desde o turno passado. **A linha nao some**: a sessao continua
      // com mensagem nao lida, e esquecer disso e' pior que uma linha por turno.
      console.log(`[interfone] ${novas.length} nao lida(s) em "${papel}"${urgentes ? `, ${urgentes} URGENTE(S)` : ''} — ja listadas nesta sessao. Ver: interfone caixa ${papel} --sessao ${sessao}`);
      return;
    }

    const urgentesIneditas = ineditas.filter(urgente).length;
    console.log(`[interfone] ${ineditas.length} mensagem(ns) nova(s) em "${papel}"${urgentesIneditas ? `, ${urgentesIneditas} URGENTE(S)` : ''}:`);
    for (const m of ineditas) console.log(`  ${m.id}\n    ${cabecalho(m.texto, 'assunto')}`);
    if (repetidas) console.log(`  (+${repetidas} nao lida(s) ja listada(s) antes${urgentes - urgentesIneditas ? `, ${urgentes - urgentesIneditas} URGENTE(S)` : ''} — interfone caixa ${papel} --sessao ${sessao})`);
    linhaVencidas();
    console.log(`Leia com:  interfone ler ${papel} <id> --sessao ${sessao}`);
    return;
  }

  // Sem decisao. A pergunta e' do usuario, e quem pergunta e' o assistente.
  const doMapa = doRepo ? null : papelPorTopologia(cwd);
  if (doRepo || doMapa) {
    const papel = doRepo?.papel ?? doMapa.papel;
    const fonte = doRepo ? doRepo.arquivo : 'declarado no topologia.json';
    console.log(`[interfone] Este repositorio participa do papel "${papel}" (${fonte}), e esta janela nao entrou.`);
    console.log(`PERGUNTE AO USUARIO se ele quer entrar no interfone nesta sessao — ele pediu para ser perguntado, nao para entrar sozinho.`);
    console.log(`  se sim:  interfone entrar --sessao ${sessao}${comId}`);
    console.log(`  se nao:  interfone recusar --sessao ${sessao}${comId}`);
    return;
  }


  // Repositorio que ainda nao declarou papel: a oferta sai UMA vez, no inicio.
  // Repetir a cada mensagem em pasta que nao participa de nada e' ruido.
  if (evento !== 'inicio') return;
  const nomes = Object.keys(topologia().papeis);
  console.log(`[interfone] Este repositorio nao declara papel (nao ha ${ARQ_REPO} aqui nem acima).`);
  console.log(`PERGUNTE AO USUARIO se esta sessao deve entrar no interfone, e com que papel — um dos que existem ou um novo.`);
  console.log(`  papeis de hoje: ${nomes.join(', ') || '(nenhum)'}`);
  console.log(`  entrar num:  interfone entrar <papel> --sessao ${sessao}${comId}`);
  console.log(`  criar novo:  interfone entrar <papel> --novo --sessao ${sessao}${comId}`);
  console.log(`  nao:         interfone recusar --sessao ${sessao}${comId}`);
  console.log(`Entrar grava ${ARQ_REPO} na raiz, e a proxima janela aberta aqui ja sabe o papel.`);
}

// ─── linha de comando ─────────────────────────────────────────────────────────

const [comando, ...resto] = process.argv.slice(2);
const opt = (nome) => (resto.includes(nome) ? resto[resto.indexOf(nome) + 1] : null);
const o = {
  arquivo: opt('--arquivo'), sessao: opt('--sessao'), paraSessao: opt('--para-sessao'), respondeA: opt('--responde-a'),
  repo: opt('--repo'), id: opt('--id'), descricao: opt('--descricao'),
  max: opt('--max'), intervalo: opt('--intervalo'),
  urgente: resto.includes('--urgente'), requerResposta: resto.includes('--requer-resposta'),
  plantao: resto.includes('--plantao'),
  todas: resto.includes('--todas'), forcar: resto.includes('--forcar'),
  novo: resto.includes('--novo'), maoDupla: resto.includes('--mao-dupla'),
};
const comValor = new Set(['--sessao', '--para-sessao', '--responde-a', '--arquivo', '--repo', '--id', '--descricao',
  '--max', '--intervalo']);
const pos = resto.filter((a, i) => !a.startsWith('--') && !comValor.has(resto[i - 1]));

switch (comando) {
  case 'entrar':    entrar(pos[0], o); break;
  case 'sair':      sair(o); break;
  case 'recusar':   recusar(o); break;
  case 'ligar':     ligar(pos[0], pos[1], o); break;
  case 'hook':
    MODO_HOOK = true;
    try { hook(pos[0], o); } catch { /* silencio: ver o comentario em `erro` */ }
    process.exit(0);
  case 'registrar': registrar(pos[0], pos[1]); break;
  case 'quem':      quem(pos[0]); break;
  case 'enviar':    enviar(pos[0], pos[1], pos[2], o); break;
  case 'caixa':     caixa(pos[0], o); break;
  case 'ler':       ler(pos[0], pos[1], o); break;
  case 'feito':     feito(pos[0], pos[1], o); break;
  case 'esperar':   esperar(pos[0], o); break;
  case 'status':    status(pos[0]); break;
  case 'arquivar':  arquivar(pos[0], pos[1], o); break;
  case 'travar':    travar(pos[0], pos[1], pos[2], o); break;
  case 'semear':    semear(pos[0], o); break;
  case 'travas':    travas(); break;
  case 'destravar': destravar(pos[0], o); break;
  default:
    console.log(`interfone — o canal entre sessoes de IA.

  Uma JANELA de chat e' uma sessao. Um REPOSITORIO e' um papel. O papel deste
  repositorio fica em ${ARQ_REPO} na raiz dele; a sessao vem de --sessao ou de
  INTERFONE_SESSAO. Dados em ${RAIZ}

  entrar [<papel>] [--id <id-da-sessao>] [--novo]   entra pelo papel do repositorio, e GRAVA o papel nele
        o --id e' o id DESTA janela (o fim do caminho do seu scratchpad); sem ele a
        ferramenta recusa, porque inventar nome faz duas janelas virarem uma
  sair                                    da baixa ao fechar a janela
  recusar                                 silencia o convite nesta sessao
  ligar <a> <b> [--mao-dupla]             declara quem pode falar com quem
  quem [<papel>]                          quem esta em cada papel, e ha quanto tempo
  registrar <papel> <sessao>              entra sem passar pelo repositorio (o jeito antigo)
  enviar <de> <para> '<assunto>'          corpo pelo stdin
        [--para-sessao <s>] [--urgente] [--requer-resposta] [--responde-a <id>]
  caixa <papel> [--todas]                 o que ESTA sessao ainda tem para tratar
  ler <papel> <id>                        imprime e marca — NAO move. Sem pedido de
        resposta, ler ja' trata a mensagem para todo o papel
  feito <papel> <id>                      da por tratada, para o papel, a que voce tratou por fora
  esperar [<papel>] [--plantao | --responde-a <id>] [--max <min>] [--intervalo <s>]
        bloqueia ate chegar mensagem, e so' entao termina. Rode EM SEGUNDO PLANO
        (Bash run_in_background), nunca como monitor rearmado: cada prazo vencido
        de monitor acorda a janela para dizer "nada". --plantao: um por janela, e
        so' acorda com pergunta, urgencia ou resposta a esta janela; com
        "plantao_acorda": "tudo" no config.json, acorda com toda mensagem nova
  status <id>                             tratada ou nao; quem leu, quem nao leu
  arquivar <papel> <id> [--forcar]        move para _lidos; recusa se nao tratada e alguem nao leu
  semear <papel> [--arquivo <p>] [--forcar]  linha de base do vigia; RECUSA se voce nao leu tudo

  travar <papel> <recurso> '<motivo>'     reivindica branch, worktree ou atividade
  travas                                  quem reivindica o que — CONSULTE ANTES DE AGIR
  destravar <recurso> [--forcar]

  hook <inicio|mensagem|fim>              chamado pelo harness; le o JSON do evento no stdin

  Texto livre entre ASPAS SIMPLES: entre aspas duplas o shell come a crase e o
  argumento chega mutilado, sem erro nenhum.`);
}
