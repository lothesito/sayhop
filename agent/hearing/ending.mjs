// When an order ends, with the microphone open. Silence ends it: a short one if what to do is already clear, a long one if half a phrase may be missing.
// Once it is clear, a sound without new words does not hold it for long: a noise, or the person saying the same again because nothing happened yet.
// When it is not clear either, but only if the words arrive while they are said: without them, a long sound is a long phrase.
// Milliseconds of silence that end an order when it is clear, and when it is not; and how long a sound without new words may hold it.
export const CLEAR = 600,
  DOUBT = 1300,
  NOISE = 900;
/** The same in doubt, from the last new word: when the transcription already heard more and found nothing new, and while it says nothing. */
const STALE = 1500,
  MUTE = 3000;
/** Shorter silences than those. BREATH: the words so far are worth thinking about. PAUSE: the sound until here is a whole part, to be written once and for all.
 * With 180 for both, half of the wrong words came from the cut: «y abre GIMP» was sent as «y-» and «Abreguín». From 400 to 900 it hears the same. */
export const BREATH = 180,
  PAUSE = 400;
/** In every language of Sayhop at the same time (../language). What only fills a silence, and the numbers: «seven» and then «seven» are two. */
const FILLER = /^(eh|ah|oh|em|mm+|hm+|este|aja|si|ya|uh+|um+|er|yes|yeah|ok|okay|so|well)$/,
  NUMBER = /^(\d.*|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|one|two|three|four|five|six|seven|eight|nine|ten)$/;
export const words = (text) =>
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
    this.heard = new Set(); // every word of the phrase, also those that changed later
    this.shown = null; // the last text that arrived while it was said
    this.news = null; // when a new word came, if they arrive while they are said
    this.repeats = false; // something arrived after it, with nothing new
    this.doubt();
  }
  doubt() {
    this.said = this.again = null; // `again`: when there was a sound after it was clear
  }
  /** It is known what to do with this text. */
  settle(text) {
    this.said = text;
    this.again = null;
  }
  get clear() {
    return this.said !== null;
  }

  /** The text so far, sent while the person talks. `whole`: it will not change, and what comes is another part. Answers whether it has a new word. */
  follow(text, whole = false) {
    const all = words(text);
    const isNew = text !== this.shown && all.some((w) => NUMBER.test(w) || !this.heard.has(w));
    this.shown = whole ? null : text; // «siete» and then «siete» are two numbers
    all.forEach((w) => this.heard.add(w));
    if (isNew && [...this.heard].some((w) => !FILLER.test(w))) this.news = this.total; // a knock may sound like «sí»
    this.repeats = !isNew;
    return isNew;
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
    if (voice && this.clear) this.again ??= this.total;
    return Boolean(this.why);
  }

  /** Why the order is over, or nothing. */
  get why() {
    if (this.quiet >= (this.clear ? this.limits.clear : this.limits.doubt)) return 'silencio';
    if (this.again !== null && this.total - this.again >= this.limits.noise) return 'ruido';
    return this.news !== null && this.total - this.news >= (this.repeats ? STALE : MUTE) ? 'ruido' : '';
  }

  /** Milliseconds since the person said something, as far as it is known. */
  get since() {
    return this.why === 'ruido' ? this.total - (this.news ?? this.again) : this.quiet;
  }
}
