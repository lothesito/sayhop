// The microphone stays open and each phrase is one order. The voice is told from the noise here: silence never leaves the computer.
import { MS, SILENCE, VOICE, record } from './microphone.mjs';
import { PAUSE } from './ending.mjs';

const BEFORE = 18; // frames kept from before the voice: its first sound is soft
const STARTS = 4; // loud frames, more or less in a row, are a voice
const LONGEST = 20000; // milliseconds of one order
const SHORTEST = 160; // of voice: less than this was a noise

/** The frames that wait for their turn. */
class Queue {
  frames = [];
  over = false;

  push(frame) {
    this.frames.push(frame);
    this.wake?.();
  }

  close() {
    this.over = true;
    this.wake?.();
  }

  /** The next one, or null when there will be no more. */
  async next() {
    while (!this.frames.length) {
      if (this.over) return null;
      await new Promise((done) => (this.wake = done));
      this.wake = null;
    }
    return this.frames.shift();
  }
}

/** Tells how loud the voice is, for the piece on screen. */
class Level {
  constructor(tell) {
    this.tell = tell;
    this.now = this.told = this.frames = 0;
  }

  hear(peak) {
    this.now = Math.max(this.now * 0.8, peak);
    if (++this.frames % 3) return;
    const v = Math.round(Math.min(1, this.now / 9000) * 20) / 20;
    if (v !== this.told) this.tell({ e: 'nivel', v });
    this.told = v;
  }
}

export class Open {
  constructor(ear) {
    this.ear = ear;
    this.queue = new Queue();
    this.noise = 150; // the peak of the room when nobody talks
    this.cut = false;
  }

  close() {
    this.queue.close();
    this.stop?.();
  }

  /** Ends the order now. */
  endNow() {
    this.cut = true;
  }

  async run() {
    const { conf, tell } = this.ear;
    const level = new Level(tell);
    this.stop = record(conf.graba, {
      onFrame: (sound, peak) => {
        level.hear(peak);
        this.queue.push({ sound, peak });
      },
      onEnd: () => this.queue.close(),
      onError: (m) => tell({ e: 'error', m }),
    });
    tell({ e: 'abierto' });
    let first;
    while ((first = await this.voice())) await this.phrase(first);
    this.stop();
    tell({ e: 'cerrado' });
  }

  /** Waits until somebody talks. Returns the frames where the voice starts, or null when the microphone was closed. */
  async voice() {
    const before = [];
    let loud = 0;
    while (loud < STARTS) {
      const frame = await this.queue.next();
      if (!frame) return null;
      before.push(frame);
      if (before.length > BEFORE) before.shift();
      this.noise += (frame.peak - this.noise) * (frame.peak < this.noise ? 0.2 : 0.004);
      loud = frame.peak >= Math.max(VOICE, 3 * this.noise) ? loud + 1 : Math.max(0, loud - 1);
    }
    return before;
  }

  async phrase(first) {
    const { words, transcriber, ending, tell } = this.ear;
    words.start();
    transcriber.start();
    this.cut = false;
    tell({ e: 'empieza', abierto: true });
    await transcriber.connect();
    const { closed, pending, voiced } = await this.listen(first);
    const ended = Date.now() - ending.quiet - this.queue.frames.length * MS;
    const final = (texto) => tell({ e: 'final', texto: voiced >= SHORTEST ? texto : '', fin_voz: ended });
    if (closed) return tell({ e: 'final', texto: '', fin_voz: ended });
    if (pending) transcriber.send(SILENCE, true);
    if (ending.clear) {
      // what to do is already known: it does not wait for the last text
      words.over = true;
      final(ending.said);
      await transcriber.settle();
    } else {
      await transcriber.settle();
      final(words.text);
    }
  }

  /** Sends the sound until the order ends. `pending`: there is sound without a text. */
  async listen(first) {
    const { words, transcriber, ending } = this.ear;
    let voice = false;
    let paused = false;
    let loudest = 0;
    let voiced = 0;
    for (;;) {
      const frame = first.shift() ?? (await this.queue.next());
      if (!frame) return { closed: true };
      loudest = Math.max(loudest, frame.peak);
      const sounds = frame.peak >= Math.max(VOICE, 2.2 * this.noise, 0.12 * loudest);
      const over = ending.sound(MS, sounds);
      if (sounds) {
        voice = words.voiced = true;
        voiced += MS;
      }
      const pause = voice && ending.quiet >= PAUSE;
      if (pause) {
        voice = false;
        paused = true;
      }
      transcriber.send(frame.sound, pause);
      if (over || ending.total >= LONGEST || this.cut) return { pending: voice || !paused, voiced };
    }
  }
}
