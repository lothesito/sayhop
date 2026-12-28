// The words of one phrase, as the transcription sends them.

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
    this.voiced = false; // there was a voice after the last text
    this.over = false; // the phrase already ended: what still arrives is not part of it
    this.ending.start();
  }

  get text() {
    return joined(this.parts);
  }

  /** What it understands so far. It is only to be shown: it may change, and with very little sound it guesses («Sí.», «Ah.»). */
  guess(text) {
    if (!this.voiced || this.over) return;
    const isNew = this.ending.follow(text);
    if (this.ending.hear(text) && isNew && /\p{L}{4}/u.test(text)) this.tell({ e: 'oye', texto: joined([...this.parts, text.trim()]) });
  }

  /** The text of what was said until a pause. */
  add(text) {
    this.voiced = false;
    if (this.over) return;
    if (this.ending.news !== null) this.ending.follow(text, true);
    const isNew = Boolean(text) && this.ending.hear(text);
    if (isNew) this.parts.push(text);
    if (isNew || !this.ending.clear) this.tell({ e: 'texto', texto: this.text });
  }
}
