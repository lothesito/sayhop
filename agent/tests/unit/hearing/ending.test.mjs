// When an order ends with the microphone open. Usage: node --test tests/unit/hearing/ending.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Ending } from '../../../hearing/ending.mjs';

/** Plays sounds as [milliseconds, voice?] and answers when the order ended, or null. */
function play(ending, ...sounds) {
  let at = 0;
  for (const [ms, voice] of sounds)
    for (let i = 0; i < ms; i += 20) {
      at += 20;
      if (ending.sound(20, voice)) return at;
    }
  return null;
}
const fresh = () => new Ending(600, 1300, 900);
const clear = (text) => {
  const e = fresh();
  play(e, [800, true], [200, false]);
  e.settle(text);
  return e;
};

test('silence ends it: sooner when it is clear', () => {
  assert.equal(play(fresh(), [800, true], [2000, false]), 800 + 1300);
  assert.equal(play(clear('Abre Google.'), [2000, false]), 400);
});
test('saying the same again does not hold it', () => {
  const e = clear('Abre Google.');
  assert.equal(play(e, [100, false], [400, true]), null);
  assert.equal(e.hear('Abre.'), false);
  assert.ok(e.clear);
  assert.equal(play(e, [100, false], [5000, true]), 520, '0.9 s after the second voice began, and 0.4 of them have passed');
});
test('a noise without words does not hold it', () => assert.equal(play(clear('Abre Google.'), [100, false], [5000, true]), 100 + 20 + 900));
test('new words are part of the order', () => {
  const e = clear('Abre Google.');
  play(e, [100, false], [400, true]);
  assert.equal(e.hear('y busca vuelos'), true);
  assert.ok(!e.clear);
  assert.equal(play(e, [3000, true]), null);
  assert.equal(play(e, [2000, false]), 1300);
});
test('a correction and a repeated number are news; a hesitation is not', () => {
  assert.equal(clear('Abre Google.').hear('no, YouTube'), true);
  assert.equal(clear('Siete más ocho.').hear('más ocho'), true);
  assert.equal(clear('Abre Google.').hear('eh, este…'), false);
  assert.equal(clear('Ábrelo.').hear('ABRELO'), false);
});
test('the next order starts from nothing', () => {
  const e = clear('Abre Google.');
  play(e, [600, true]);
  e.start();
  assert.ok(!e.clear);
  assert.equal(play(e, [800, true], [2000, false]), 2100);
});

const said = (text) => {
  const e = fresh();
  play(e, [800, true]);
  e.follow(text);
  return e;
};
test('a sound that goes on without new words does not hold it, clear or not', () => {
  const e = said('Abre Google.');
  play(e, [200, true]);
  assert.equal(e.follow('Abre Google. Abre.'), false);
  assert.equal(play(e, [5000, true]), 1300, '1.5 s after the last new word');
  assert.equal(play(said('Abre Google.'), [5000, true]), 3000, 'longer while the transcription says nothing: it may be late');
});
test('words that keep coming hold it, however long', () => {
  const e = said('Dile');
  for (const word of ['que', 'mañana', 'llego', 'tarde', 'siete', 'siete']) {
    assert.equal(play(e, [1000, true]), null);
    assert.equal(e.follow(word), true);
    assert.equal(e.follow(word), false, 'the same again, as the service does');
    e.follow(word, true);
  }
});
test('a noise that sounds like «sí» does not start the count', () => {
  const e = fresh();
  e.follow('Sí.', true);
  assert.equal(play(e, [4000, true]), null);
  e.follow('Busca en');
  e.follow('', true); // it heard more, and nobody talked
  assert.equal(play(e, [4000, true]), 1500);
});
test('without the words as they are said, a long sound is a long phrase', () => assert.equal(play(fresh(), [15000, true]), null));
test('it knows why it ended, and since when nobody talks', () => {
  const quiet = said('Abre Google.');
  play(quiet, [2000, false]);
  assert.deepEqual([quiet.why, quiet.since], ['silencio', 1300]);
  const noisy = said('Abre Google.');
  play(noisy, [5000, true]);
  assert.deepEqual([noisy.why, noisy.since], ['ruido', 3000]);
});
