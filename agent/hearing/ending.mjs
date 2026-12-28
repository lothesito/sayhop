// When an order ends, with the microphone open. Silence ends it: a short one if what to do is already clear, a long one if half a phrase may be missing.
// Once it is clear, a sound without new words does not hold it for long: a noise, or the person saying the same again because nothing happened yet.
// Milliseconds of silence that end an order when it is clear, and when it is not; and how long a sound without new words may hold it.
export const CLEAR = 600,
  DOUBT = 1300,
  NOISE = 900;
/** A shorter silence than those: the person takes breath, and the text until here is wanted. */
export const PAUSE = 180;
const FILLER = /^(eh|ah|oh|em|mm+|hm+|este|aja|si|ya)$/,
  NUMBER = /^(\d.*|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)$/;
const words = (text) =>
  (text || '')
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .match(/[\p{L}\d]+/gu) || [];

export class Ending {
  /** Milliseconds: silence when it is clear, silence in doubt, and how long a sound may go on without new words. */
  constructor(clear, doubt, noise) {
    this.limits = { clear, doubt, noise };
    this.start();
  }
  start() {
    this.quiet = this.total = 0;
    this.doubt();
  }
  doubt() {
    this.said = this.since = null;
  }
  /** It is known what to do with this text. */
  settle(text) {
    this.said = text;
    this.since = null;
  }
  get clear() {
    return this.said !== null;
  }

  /** Words that came after the clear ones. Answers whether they say something new; then it is no longer clear. */
  hear(text) {
    if (!this.clear) return true;
    const known = new Set(words(this.said));
    if (!words(text).some((w) => NUMBER.test(w) || (!known.has(w) && !FILLER.test(w)))) return false;
    this.doubt();
    return true;
  }

  /** One more piece of sound, with voice in it or not. Answers whether the order is over. */
  sound(ms, voice) {
    this.total += ms;
    this.quiet = voice ? 0 : this.quiet + ms;
    if (voice && this.clear) this.since ??= this.total;
    return (
      this.quiet >= (this.clear ? this.limits.clear : this.limits.doubt) ||
      (this.since !== null && this.total - this.since >= this.limits.noise)
    );
  }
}
