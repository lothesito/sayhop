// The words of a phrase that arrives in parts. Usage: node --test tests/unit/hearing/words.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { joined } from '../../../hearing/words.mjs';

test('a number dictated in parts is one', () => {
  assert.equal(joined(['Llama al 900…', '111 222', 'ya']), 'Llama al 900111 222 ya');
});
