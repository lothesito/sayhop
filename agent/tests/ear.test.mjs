// The whole ear, with a microphone that plays tones and a transcription that lives here. Usage: node --test tests/ear.test.mjs
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import http from 'node:http';
import readline from 'node:readline';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { Ending } from '../hearing/ending.mjs';
import { transcriber } from '../hearing/transcriber.mjs';
import { Words, joined } from '../hearing/words.mjs';

const EAR = fileURLToPath(new URL('../hearing/ear.mjs', import.meta.url));

/** A command that records `sounds`, [milliseconds, voice?], as slowly as a real microphone, and then silence. */
const microphone = (...sounds) => [
  process.execPath,
  '-e',
  `const sounds = ${JSON.stringify(sounds)}; let i = 0, at = 0;
   const frame = (loud) => { const b = Buffer.alloc(960); for (let j = 0; j < 480; j++) b.writeInt16LE(loud ? Math.round(9000 * Math.sin(j / 5)) : 20, j * 2); return b };
   const began = Date.now();
   setInterval(() => { while (began + at < Date.now()) { let t = 0; const now = sounds.find(([ms]) => (t += ms) > at); process.stdout.write(frame(now?.[1])); at += 20 } }, 10)`,
];

/** Answers the texts one after another. A number is an error with that code. */
const answers = [];
const server = http.createServer(async (request, response) => {
  for await (const _ of request);
  const text = answers.shift() ?? '';
  response.writeHead(typeof text === 'number' ? text : 200).end(JSON.stringify({ text }));
});
before(() => new Promise((done) => server.listen(0, '127.0.0.1', done)));
after(() => server.close());

/** Starts an ear. `until(event)` gives what it told from the last time until that event. */
async function listen(t, mic, ...texts) {
  answers.splice(0, answers.length, ...texts);
  const ear = spawn(process.execPath, [EAR]);
  t.after(() => ear.stdin.end());
  const lines = readline.createInterface({ input: ear.stdout })[Symbol.asyncIterator]();
  const tell = (order) => ear.stdin.write(JSON.stringify(order) + '\n');
  const until = async (event) => {
    const told = [];
    for (;;) {
      const { value, done } = await lines.next();
      assert.ok(!done, `it ended without «${event}»`);
      const m = JSON.parse(value);
      if (m.e !== 'nivel') told.push(m);
      if (m.e === event) return told;
    }
  };
  tell({ conf: { url: `http://127.0.0.1:${server.address().port}`, api: 'transcriptions', modelo: 'x', idioma: 'es', graba: mic } });
  await until('listo');
  return { tell, until };
}
const names = (told) => told.map((m) => m.e);

test('the key: releasing it ends the order', async (t) => {
  const { tell, until } = await listen(t, microphone([600, true], [300, false], [500, true]), 'Abre la', 'caja.');
  tell({ mic: true });
  await until('texto');
  await new Promise((done) => setTimeout(done, 600));
  const released = Date.now();
  tell({ fin: true });
  const final = (await until('final')).at(-1);
  assert.equal(final.texto, 'Abre la caja.');
  assert.ok(Math.abs(final.fin_voz - released) < 100);
});

test('the key: a tap is not an order', async (t) => {
  const { tell, until } = await listen(t, microphone([600, true]), 'Hola');
  tell({ mic: true });
  tell({ cancela: true });
  const final = (await until('final')).at(-1);
  assert.deepEqual([final.texto, final.cancelado, answers.length], ['', true, 1]);
});

test('open: silence ends each order, sooner when it is clear', async (t) => {
  const { tell, until } = await listen(t, microphone([400, false], [600, true], [2600, false], [600, true]), 'Abre Google.', 'Ciérralo.');
  tell({ abierto: true });
  let told = await until('final');
  assert.deepEqual(names(told), ['abierto', 'empieza', 'texto', 'final']);
  const slow = told.at(-1).t - told.at(-1).fin_voz;
  tell({ abierto: true }); // it already is
  told = await until('texto');
  tell({ seguro: 'Ciérralo.' });
  const final = (await until('final')).at(-1);
  assert.equal(final.texto, 'Ciérralo.');
  assert.ok(slow > 1200 && final.t - final.fin_voz < 800, `${slow} and ${final.t - final.fin_voz}`);
  tell({ abierto: false });
  assert.deepEqual(names(await until('cerrado')), ['cerrado']);
});

test('open: a knock is not an order', async (t) => {
  const { tell, until } = await listen(t, microphone([400, false], [100, true]), 'Ah.');
  tell({ abierto: true });
  assert.equal((await until('final')).at(-1).texto, '');
});

test('it says when nobody transcribes', async (t) => {
  const { tell, until } = await listen(t, microphone([600, true]), 500);
  tell({ mic: true });
  assert.equal((await until('error')).at(-1).m, 'HTTP 500');
});

test('it says when there is no microphone', async (t) => {
  const { tell, until } = await listen(t, ['/no/such/program']);
  tell({ abierto: true });
  assert.equal((await until('error')).at(-1).m, 'no pude abrir el micrófono');
});

test('a number dictated in parts is one', () => {
  assert.equal(joined(['Llama al 900…', '111 222', 'ya']), 'Llama al 900111 222 ya');
});

/** The live provider, with a connection that we write. */
function live(t) {
  const real = globalThis.WebSocket;
  t.after(() => (globalThis.WebSocket = real));
  const sockets = [];
  globalThis.WebSocket = class {
    static OPEN = 1;
    readyState = 1;
    sent = [];
    constructor(url) {
      this.url = url;
      sockets.push(this);
      setImmediate(() => (sockets.offline ? this.close() : this.says({ message_type: 'session_started' })));
    }
    close() {
      this.readyState = 3;
      this.onclose();
    }
    says(message) {
      return this.onmessage({ data: JSON.stringify(message) });
    }
    send(data) {
      this.sent.push(JSON.parse(data));
    }
  };
  const told = [];
  const words = new Words(new Ending(600, 1300, 900), (m) => told.push(m.e + ': ' + (m.texto ?? m.m)));
  const conf = { api: 'scribe', url: 'https://x.test/api/v1', modelo: 'm', idioma: 'es', llave: 'k' };
  return { it: transcriber(conf, words, (m) => told.push(m.e + ': ' + m.m)), words, told, sockets };
}

test('live: words that may change, then the text', async (t) => {
  const { it, words, told, sockets } = live(t);
  await it.connect();
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Gracias' }); // nobody talked
  words.voiced = true;
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Ah' });
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Abre' });
  it.send(Buffer.alloc(960), true);
  await sockets[0].says({ message_type: 'committed_transcript', text: ' Abre Google. ' });
  await sockets[0].says({ message_type: 'committed_transcript', text: 'nobody asked' });
  assert.deepEqual([told, it.waiting, sockets[0].sent[0].commit], [['oye: Abre', 'texto: Abre Google.'], 0, true]);
});

test('live: a late goodbye of the old connection does not close the new one', async (t) => {
  const { it, sockets } = live(t);
  await it.connect();
  sockets[0].readyState = 3;
  await it.connect();
  sockets[0].onclose();
  it.send(Buffer.alloc(960), false);
  assert.equal(sockets[1].sent.length, 1);
});

test('live: between phrases, a moment of made-up silence keeps the connection', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const { it, sockets } = live(t);
  await it.connect();
  const sent = [];
  for (let second = 0; second < 25; second++) {
    t.mock.timers.tick(1000);
    it.rest();
    sent.push(sockets[0].sent.length);
  }
  assert.deepEqual([sent[8], sent[9], sent[18], sent[19], sockets.length], [0, 1, 1, 2, 1]);
  const [first] = sockets[0].sent;
  assert.ok(!first.commit && Buffer.from(first.audio_base_64, 'base64').every((byte) => byte === 0));
});

test('live: a lost connection is made again before anybody talks', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const { it, sockets } = live(t);
  await it.connect();
  sockets[0].close();
  t.mock.timers.tick(1000);
  await Promise.all([it.rest(), it.connect()]); // and somebody may talk meanwhile
  it.send(Buffer.alloc(960), false);
  assert.deepEqual([sockets.length, sockets[1].sent.length], [2, 1]);
});

test('live: after the computer slept, the old connection is not trusted', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const { it, sockets } = live(t);
  await it.connect();
  t.mock.timers.tick(3600e3);
  await it.connect();
  it.send(Buffer.alloc(960), false);
  assert.deepEqual([sockets.length, sockets[0].readyState, sockets[1].sent.length], [2, 3, 1]);
});

test('live: without a network it tries less and less often, and at once when somebody talks', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const { it, sockets } = live(t);
  sockets.offline = true;
  for (let second = 0; second < 300; second++) {
    t.mock.timers.tick(1000);
    await it.rest();
  }
  assert.ok(sockets.length > 5 && sockets.length < 15, sockets.length);
  sockets.offline = false;
  const tries = sockets.length;
  await it.connect();
  assert.deepEqual([sockets.length, it.open], [tries + 1, true]);
});
