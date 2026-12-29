// The whole ear, with a microphone that plays tones and a transcription that lives here. Usage: node --test tests/unit/hearing/ear.test.mjs
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import http from 'node:http';
import readline from 'node:readline';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const EAR = fileURLToPath(new URL('../../../hearing/ear.mjs', import.meta.url));

/** A command that records `sounds`, [milliseconds, voice?], as slowly as a real microphone, and then silence. */
const microphone = (...sounds) => [
  process.execPath,
  '-e',
  `const sounds = ${JSON.stringify(sounds)}; let i = 0, at = 0;
   const frame = (loud) => { const b = Buffer.alloc(960); for (let j = 0; j < 480; j++) b.writeInt16LE(loud ? Math.round(9000 * Math.sin(j / 5)) : 20, j * 2); return b };
   const began = Date.now();
   setInterval(() => { while (began + at < Date.now()) { let t = 0; const now = sounds.find(([ms]) => (t += ms) > at); process.stdout.write(frame(now?.[1])); at += 20 } }, 10)`,
];

/** Answers the texts one after another. A number is an error with that code. `asked` gets the language of each question. */
async function transcription(t, answers, asked) {
  const server = http.createServer(async (request, response) => {
    const body = Buffer.concat(await Array.fromAsync(request)).toString('latin1');
    asked.push(body.match(/name="language"\s+(\w+)/)?.[1]);
    const text = answers.shift() ?? '';
    response.writeHead(typeof text === 'number' ? text : 200).end(JSON.stringify({ text }));
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  t.after(() => server.close());
  return `http://127.0.0.1:${server.address().port}`;
}

/** Starts an ear. `until(event)` gives what it told from the last time until that event. */
async function listen(t, mic, ...answers) {
  const asked = [];
  const url = await transcription(t, answers, asked);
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
  tell({ conf: { url, api: 'transcriptions', modelo: 'x', idioma: 'es', graba: mic } });
  await until('listo');
  return { tell, until, answers, asked };
}
const names = (told) => told.map((m) => m.e);

describe('an ear', { concurrency: true }, () => {
  test('the key: releasing it ends the order', async (t) => {
    const { tell, until } = await listen(t, microphone([600, true], [700, false], [500, true]), 'Abre la', 'caja.');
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
    const { tell, until, answers } = await listen(t, microphone([600, true]), 'Hola');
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

  test('open: a breath does not cut the phrase in two', async (t) => {
    const { tell, until } = await listen(
      t,
      microphone([400, false], [600, true], [300, false], [600, true]),
      'Cierra Discord y abre GIMP.',
      'cut',
    );
    tell({ abierto: true });
    assert.equal((await until('final')).at(-1).texto, 'Cierra Discord y abre GIMP.');
  });

  test('open: typing does not hold the order', async (t) => {
    const keys = Array(40)
      .fill([
        [40, true],
        [160, false],
      ])
      .flat();
    const { tell, until } = await listen(t, microphone([400, false], [600, true], ...keys), 'Abre Google.', 'Abre.', 'Abre.', 'Abre.');
    tell({ abierto: true });
    const final = (await until('final')).at(-1);
    assert.deepEqual([final.texto, final.por, final.ruido < 500], ['Abre Google.', 'silencio', true]);
    assert.ok(final.t - final.fin_voz < 1700, final.t - final.fin_voz);
  });

  test('open: a knock is not an order', async (t) => {
    const { tell, until } = await listen(t, microphone([400, false], [100, true]), 'Ah.');
    tell({ abierto: true });
    assert.equal((await until('final')).at(-1).texto, '');
  });

  test('another language: from the next order, also with the microphone open', async (t) => {
    const { tell, until, asked } = await listen(
      t,
      microphone([400, false], [600, true], [2600, false], [600, true]),
      'Abre Google.',
      'Close it.',
    );
    tell({ abierto: true });
    await until('final');
    tell({ idioma: 'en' });
    assert.equal((await until('final')).at(-1).texto, 'Close it.');
    assert.deepEqual([asked[0], asked.at(-1)], ['es', 'en']);
  });

  test('it says when nobody transcribes', async (t) => {
    const { tell, until } = await listen(t, microphone([600, true]), 500);
    tell({ mic: true });
    assert.equal((await until('error')).at(-1).m, 'HTTP 500');
  });

  test('it says when there is no microphone', async (t) => {
    const { tell, until } = await listen(t, ['/no/such/program']);
    tell({ abierto: true });
    assert.equal((await until('error')).at(-1).m, 'the microphone could not be opened');
  });
});
