// The live transcription: its connection, and what arrives by it. Usage: node --test --test-force-exit tests/unit/hearing/transcriber.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Ending } from '../../../hearing/ending.mjs';
import { transcriber } from '../../../hearing/transcriber.mjs';
import { Words } from '../../../hearing/words.mjs';

/** The live provider, with a connection that we write. */
function live(t) {
  const real = globalThis.WebSocket;
  t.after(() => (globalThis.WebSocket = real));
  const sockets = [];
  globalThis.WebSocket = class {
    static OPEN = 1;
    readyState = sockets.slow ? 0 : 1;
    sent = [];
    constructor(url) {
      this.url = url;
      sockets.push(this);
      if (!sockets.slow) setImmediate(() => (sockets.offline ? this.close() : this.says({ message_type: 'session_started' })));
    }
    close() {
      this.readyState = 3;
      this.onclose();
    }
    says(message) {
      return this.onmessage({ data: JSON.stringify(message) });
    }
    send(data) {
      if (!this.readyState) throw new Error('Sent before connected.');
      this.sent.push(JSON.parse(data));
    }
  };
  const told = [];
  const tell = (m) => told.push(m.e + ': ' + (m.texto ?? m.hay ?? m.m));
  const words = new Words(new Ending(600, 1300, 900), tell);
  const conf = { api: 'scribe', url: 'https://x.test/api/v1', modelo: 'm', idioma: 'es', llave: 'k' };
  return { it: transcriber(conf, words, tell), words, told, sockets };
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

test('live: another language is another connection', async (t) => {
  const { it, sockets } = live(t);
  await it.connect();
  it.conf.idioma = 'en';
  it.lost();
  await it.connect();
  assert.deepEqual(
    sockets.map((s) => [new URL(s.url).searchParams.get('language_code'), s.readyState]),
    [
      ['es', 3],
      ['en', 1],
    ],
  );
});

test('live: when the person takes breath, the words so far are worth thinking about, and the sound is not cut', async (t) => {
  const { it, words, told, sockets } = live(t);
  await it.connect();
  words.voiced = true;
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Cierra' });
  words.breathe(true);
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Cierra Discord' }); // it arrives a little later than the voice
  words.breathe(true);
  words.breathe(false);
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Cierra Discord y abre' });
  assert.deepEqual(told, ['oye: Cierra', 'texto: Cierra', 'oye: Cierra Discord', 'texto: Cierra Discord', 'oye: Cierra Discord y abre']);
  assert.deepEqual([it.waiting, words.soon, words.text], [0, 'Cierra Discord y abre', '']);
});

test('live: the same words with another dot are not thought again; other words are', async (t) => {
  const { it, words, told, sockets } = live(t);
  await it.connect();
  for (const [guess, text] of [
    ['Abre Google', 'Abre Google.'],
    ['y busca bueno', 'y busca vuelos.'],
  ]) {
    words.voiced = true;
    await sockets[0].says({ message_type: 'partial_transcript', text: guess });
    words.breathe(true);
    it.send(Buffer.alloc(960), true);
    await sockets[0].says({ message_type: 'committed_transcript', text });
    words.breathe(false);
  }
  assert.deepEqual(
    told.filter((line) => line.startsWith('texto')),
    ['texto: Abre Google', 'texto: Abre Google y busca bueno', 'texto: Abre Google y busca vuelos.'],
  );
});

test('live: a guess may stop in the middle of a word, so nothing is clear until its text arrives', async (t) => {
  const { it, words, sockets } = live(t);
  await it.connect();
  const say = async (guess, text) => {
    words.voiced = true;
    await sockets[0].says({ message_type: 'partial_transcript', text: guess });
    words.breathe(true);
    words.settle(words.soon, true);
    const early = words.ending.clear;
    it.send(Buffer.alloc(960), true);
    await sockets[0].says({ message_type: 'committed_transcript', text });
    words.breathe(false);
    return [early, words.ending.clear, words.text];
  };
  assert.deepEqual(await say('Abre G', 'Abre GIMP.'), [false, false, 'Abre GIMP.']);
  words.start();
  assert.deepEqual(await say('Abre Google', 'Abre Google.'), [false, true, 'Abre Google']); // what was thought is still good
  assert.deepEqual(await say('y busca', 'y busca vuelos.'), [false, false, 'Abre Google y busca vuelos.']); // and the person may go on
});

test('live: the same words again are not shown again', async (t) => {
  const { it, words, told, sockets } = live(t);
  await it.connect();
  words.voiced = true;
  for (const text of ['Busca en', 'Busca en Google', 'Busca en Google', 'Busca en Google. Google.', 'Busca en Google recetas'])
    await sockets[0].says({ message_type: 'partial_transcript', text });
  assert.deepEqual(told, ['oye: Busca en', 'oye: Busca en Google', 'oye: Busca en Google recetas']);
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
  assert.ok(sockets.length > 25 && sockets.length < 40, sockets.length); // the first seconds, and then each 10
  sockets.offline = false;
  const tries = sockets.length;
  await it.connect();
  assert.deepEqual([sockets.length, it.open], [tries + 1, true]);
});

test('live: what is said while it still connects does not break the ear', (t) => {
  const { it, sockets } = live(t);
  sockets.slow = true;
  it.connect();
  it.send(Buffer.alloc(960), true);
  assert.deepEqual([sockets.length, sockets[0].sent], [1, []]);
});

test('live: it says once that there is no network, and once that it is back', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const { it, sockets, told } = live(t);
  await it.connect();
  assert.deepEqual(told, []);
  sockets.offline = true;
  sockets[0].close();
  await it.connect();
  await it.connect();
  sockets.offline = false;
  await it.connect();
  assert.deepEqual(told, ['red: false', 'red: true']);
});

test('live: a network that dies while somebody talks is noticed', async (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: 1e6 });
  const real = globalThis.fetch;
  t.after(() => (globalThis.fetch = real));
  let asked = 0;
  let there = true;
  globalThis.fetch = async () => (asked++, there ? {} : Promise.reject(new Error('no network')));
  const { it, words, sockets, told } = live(t);
  const talk = async (seconds) => {
    for (let n = 0; n < seconds * 50; n++) {
      t.mock.timers.tick(20);
      it.send(Buffer.alloc(960), false);
    }
    await new Promise(setImmediate);
  };
  await it.connect();
  await talk(5);
  assert.equal(asked, 0); // nobody talked
  words.voiced = true;
  await talk(2);
  await sockets[0].says({ message_type: 'partial_transcript', text: 'Abre' });
  await talk(2);
  assert.equal(asked, 0); // the words arrive
  await talk(2);
  assert.deepEqual([asked, told, it.open], [1, ['oye: Abre'], true]); // a noise without words
  there = false;
  await talk(4);
  assert.deepEqual([told.at(-1), it.open], ['red: false', false]);
});

test('live: a pause that nobody answers means a dead connection', async (t) => {
  const { it, sockets, told } = live(t);
  await it.connect();
  it.send(Buffer.alloc(960), true);
  await it.settle(40);
  assert.deepEqual([told, it.open], [['error: the transcription did not answer'], false]);
  await it.connect();
  assert.equal(sockets.length, 2);
});
