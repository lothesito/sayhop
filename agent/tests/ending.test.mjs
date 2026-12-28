// When an order ends with the microphone open. Usage: node --test tests/ending.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Ending } from '../hearing/ending.mjs';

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
