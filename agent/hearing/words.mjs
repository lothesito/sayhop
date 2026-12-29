// The words of one phrase, as the transcription sends them.
import { words } from './ending.mjs';

const same = (a, b) => String(words(a)) === String(words(b));

/** A number dictated with pauses («900… 111 222») arrives in parts: they are one. */
export function joined(parts) {
  return parts.reduce((a, b) => {
    if (/\d[.…,\s]*$/.test(a) && /^\d/.test(b)) return a.replace(/[.…,\s]+$/, '') + b;
    return a ? a + ' ' + b : b;
  }, '');
}

export class Words {
  /** `ending` decides when the phrase is over, and needs to know which words are new. */
  constructor(ending, tell) {
    this.ending = ending;
    this.tell = tell;
    this.start();
  }

  start() {
    this.parts = [];
    this.guessed = ''; // the words after those, that may still change
    this.still = false; // the person takes breath
    this.told = null; // the last text to think about
    this.sure = null; // the text for which it is clear what to do
    this.voiced = false; // there was a voice after the last text
    this.over = false; // the phrase already ended: what still arrives is not part of it
    this.ending.start();
  }

  get text() {
    return joined(this.parts);
  }

  /** The same, with the words that may still change. */
  get soon() {
    return joined(this.guessed ? [...this.parts, this.guessed] : this.parts);
  }

  /** What it understands so far. It is only to be shown: it may change, and with very little sound it guesses («Sí.», «Ah.»). */
  guess(text) {
    if (!this.voiced || this.over) return;
    this.guessed = text.trim();
    const isNew = this.ending.follow(text);
    if (this.ending.hear(text) && isNew && /\p{L}{4}/u.test(text)) this.tell({ e: 'oye', texto: this.soon });
    if (this.still) this.think(this.soon);
  }

  /** The person takes breath, or goes on. The sound is not cut there, only thought about. */
  breathe(still) {
    if (still && !this.still && this.guessed && !this.over) this.think(this.soon);
    this.still = still;
  }

  /** It is clear what to do with this text. A guess may stop in the middle of a word, so it counts when the text is there. `waits`: some sound has no text yet. */
  settle(text, waits = false) {
    this.sure = text;
    if (text && text === this.text && !this.guessed && !waits) this.ending.settle(text);
  }

  /** A text to think about, once. */
  think(text) {
    if (text !== this.told && !this.ending.clear) this.tell({ e: 'texto', texto: (this.told = text) });
  }

  /** The text of what was said until a pause. */
  add(text) {
    this.voiced = false;
    if (text && same(text, this.guessed)) text = this.guessed; // what was thought about it is still good
    this.guessed = '';
    if (this.over) return;
    if (this.ending.news !== null) this.ending.follow(text, true);
    const isNew = Boolean(text) && this.ending.hear(text);
    if (isNew) this.parts.push(text);
    this.think(this.text);
    this.settle(this.sure);
  }
}
