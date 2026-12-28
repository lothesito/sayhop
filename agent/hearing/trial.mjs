// Tries the transcription of a provider with a voice from a file, never the microphone. Settings and file come as JSON on the input.
import { readFileSync } from 'node:fs';
import { BYTES, MS } from './microphone.mjs';
import { transcriber } from './transcriber.mjs';

const { conf, sound } = JSON.parse(readFileSync(0, 'utf8'));
const voice = readFileSync(sound);
const said = [];
let live = false;
let error = '';
const words = { voiced: true, add: (text) => text && said.push(text), guess: () => (live = true) };
const service = transcriber(conf, words, (m) => (error = m.e === 'error' ? m.m : m.e === 'red' && !m.hay ? 'no answer' : error));
await service.connect();
service.start();

const frames = Math.floor(voice.length / BYTES);
for (let i = 0, began = Date.now(); i < frames; i++) {
  await new Promise((done) => setTimeout(done, began + i * MS - Date.now()));
  service.send(voice.subarray(i * BYTES, (i + 1) * BYTES), i === frames - 1);
}
const ended = Date.now();
await service.settle(10000);
console.log(JSON.stringify({ text: said.join(' '), seconds: (Date.now() - ended) / 1000, live, error }));
process.exit(0);
