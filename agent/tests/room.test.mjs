// A voice or a noise. Usage: node --test tests/room.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Room } from '../hearing/room.mjs';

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
