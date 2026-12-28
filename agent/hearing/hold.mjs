// One order while the talk key is down: releasing it ends the order, so there is no silence to wait for.
import { MS, SILENCE, VOICE, record } from './microphone.mjs';
import { BREATH, PAUSE } from './ending.mjs';

const TAP = 300; // milliseconds: a shorter press is a tap, and its sound never leaves the computer
const TAIL = 120; // the last syllable is still on its way when the key goes up
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

export class Hold {
  constructor(ear) {
    this.ear = ear;
    this.up = new Promise((done) => (this.goesUp = done));
    this.released = this.cancelled = false;
  }

  release(cancelled) {
    this.released = true;
    this.cancelled = cancelled;
    this.at = Date.now();
    this.goesUp();
  }

  async run() {
    const { words, transcriber, tell, conf } = this.ear;
    const pressed = Date.now();
    words.start();
    transcriber.start();
    this.voice = this.paused = false;
    this.quiet = this.total = 0;
    let early = []; // until it is known that it is not a tap
    const stop = record(conf.graba, {
      onFrame: (...frame) => (early ? early.push(frame) : this.hear(...frame)),
      onError: (m) => tell({ e: 'error', m }),
    });
    tell({ e: 'empieza' });
    await transcriber.connect();
    await Promise.race([this.up, sleep(TAP - (Date.now() - pressed))]);
    if (this.cancelled) {
      stop();
      return tell({ e: 'final', texto: '', cancelado: true });
    }
    for (const frame of early) this.hear(...frame);
    early = null;
    await this.up;
    await sleep(TAIL);
    stop();
    if (this.total > 200) {
      if (this.voice || !this.paused) transcriber.send(SILENCE, true);
      await transcriber.settle();
    }
    tell({ e: 'final', texto: words.text, fin_voz: this.at });
  }

  hear(frame, peak) {
    const { words, transcriber, ending } = this.ear;
    this.total += MS;
    if (peak >= VOICE) {
      if (!this.voice) ending.doubt();
      this.quiet = 0;
      this.voice = words.voiced = true;
    } else this.quiet += MS;
    words.breathe(this.voice && this.quiet >= BREATH);
    const pause = this.voice && this.quiet >= PAUSE && !this.released;
    if (pause) {
      this.voice = false;
      this.paused = true;
    }
    transcriber.send(frame, pause);
  }
}
