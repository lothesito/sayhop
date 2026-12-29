// A voice or a noise. Usage: node --test tests/unit/hearing/room.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { peakOf } from '../../../hearing/microphone.mjs';
import { Room } from '../../../hearing/room.mjs';

/** Frames of 20 ms, as [how many, peak]. */
const peaks = (...parts) => parts.flatMap(([n, peak]) => Array(n).fill(peak));
const talk = (room, ...parts) => peaks(...parts).map((peak) => room.goesOn(peak));

/** A room where somebody just talked. */
function talking(noise = 20) {
  const room = new Room();
  peaks([50, noise]).forEach((peak) => room.starts(peak));
  room.begin();
  talk(room, [30, 9000]);
  return room;
}

test('a voice starts with sound that lasts, not with a knock', () => {
  const room = new Room();
  const starts = (...parts) =>
    peaks(...parts)
      .map((peak) => room.starts(peak))
      .includes(true);
  assert.equal(starts([50, 20], [2, 9000], [20, 20], [2, 9000], [20, 20]), false);
  assert.equal(starts([5, 9000]), true);
});
test('the voice goes on, and ends at once', () => {
  const room = talking();
  assert.deepEqual(talk(room, [3, 9000]), [true, true, true]);
  assert.deepEqual(talk(room, [6, 20]).slice(3), [false, false, false]);
});
test('typing is not a voice', () => {
  const room = talking();
  talk(room, [10, 20]);
  const keys = Array(20)
    .fill([
      [2, 8000],
      [6, 20],
    ])
    .flat();
  assert.ok(!talk(room, ...keys).includes(true));
});
test('a fan that turns on while somebody talks is not a voice', () => {
  const room = talking();
  const heard = talk(room, [150, 2500]);
  assert.ok(heard[0] && !heard.slice(60).includes(true));
  assert.ok(talk(room, [10, 9000]).includes(true), 'and a voice over it still is');
});
test('a long voice is not taken for the noise of the room', () => {
  const room = talking();
  const word = [
    [12, 9000],
    [2, 300],
    [10, 6000],
    [3, 100],
  ];
  assert.ok(talk(room, ...Array(20).fill(word).flat()).filter(Boolean).length > 400);
});

/** The longest silence that the room hears inside a voice, in frames. */
function gap(file) {
  const sound = readFileSync(new URL(`../../sounds/${file}.pcm`, import.meta.url));
  const heard = [];
  const room = new Room();
  peaks([50, 20]).forEach((peak) => room.starts(peak));
  room.begin();
  for (let i = 0; i + 960 <= sound.length; i += 960) heard.push(room.goesOn(peakOf(sound.subarray(i, i + 960))));
  const inside = heard.slice(heard.indexOf(true), heard.lastIndexOf(true)).map((voice) => (voice ? ' ' : '-'));
  return Math.max(
    ...inside
      .join('')
      .split(' ')
      .map((silence) => silence.length),
  );
}
test('a vowel that lasts a second is not a fan: what comes after it is still heard', () => {
  assert.ok(gap('edc49be92e49937b810ff9807160680e') < 20);
});
test('after a second of loud voice, a softer word is still a voice', () => {
  const room = talking();
  talk(
    room,
    ...Array(12)
      .fill([
        [3, 24000],
        [2, 9500],
      ])
      .flat(),
    [8, 40],
  );
  assert.ok(talk(room, [15, 6000]).includes(true));
});
test('a fan that is not quite steady is known in a second', () => {
  const room = talking();
  const heard = talk(
    room,
    ...Array(30)
      .fill([
        [3, 4300],
        [2, 2500],
      ])
      .flat(),
  );
  assert.ok(!heard.slice(60).includes(true));
});
test('a fan that blows in gusts is not a voice either', () => {
  const room = talking();
  const heard = talk(
    room,
    ...Array(40)
      .fill([
        [4, 3500],
        [2, 1700],
      ])
      .flat(),
  );
  assert.ok(!heard.slice(110).includes(true));
});
