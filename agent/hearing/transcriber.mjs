// Who turns the sound into text. Each kind of provider is a class with the same calls, and the rest of the ear does not know which one it is.
import { MS, SILENCE } from './microphone.mjs';

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const CONNECT = 5000; // milliseconds: more than this is not worth waiting
const IDLE = 15000; // without sound for this long the service hangs up, and a new connection takes 2 to 3 seconds
const REST = 10000; // so a moment of silence goes out before that. It is made here: nothing of the microphone
const RARELY = 10000; // between tries, while there is no network
const MUTE = 3000; // of voice without a word back: a noise, or a network that died

class Transcriber {
  constructor(conf, words, tell) {
    Object.assign(this, { conf, words, tell });
    this.waiting = 0; // pauses that still have no text
  }

  /** Forgets the phrase before. */
  start() {
    this.waiting = 0;
  }

  /** One more frame. `pause`: the person stopped here, so its text is wanted now. */
  send(frame, pause) {
    if (pause) this.waiting++;
    this.pass(frame, pause);
  }

  /** Until every pause has its text, or it takes too long. */
  async settle(most = 2000) {
    for (let waited = 0; this.waiting > 0 && waited < most; waited += MS) await sleep(MS);
    if (this.waiting > 0) {
      this.fail('the transcription did not answer');
      this.lost();
    }
  }

  /** It does not answer. */
  lost() {}

  answered(text) {
    this.waiting--;
    this.words.add(text?.trim());
  }

  fail(message) {
    this.tell({ e: 'error', m: String(message).slice(0, 200) });
  }
}

/** An open connection that writes while the person talks: Scribe. */
class Live extends Transcriber {
  last = 0; // when something was sent
  tried = 0;
  failed = 0; // tries in a row
  there = true; // the network, as far as it was told
  heard = 0; // when the last answer came, or the voice started

  constructor(...all) {
    super(...all);
    setInterval(() => this.rest(), 1000).unref();
  }

  get open() {
    return this.socket?.readyState === WebSocket.OPEN && Date.now() - this.last < IDLE; // the computer may have slept
  }

  /** Between phrases: keeps the connection, or makes it again before anybody talks. */
  rest() {
    const now = Date.now();
    if (this.open) return now - this.last >= REST ? this.pass(SILENCE, false) : null;
    return now - this.tried >= Math.min(RARELY, 1000 * 2 ** this.failed) ? this.connect() : null;
  }

  async connect() {
    if (this.open) return;
    this.joining ??= this.join().finally(() => (this.joining = null));
    await this.joining;
    this.failed = this.open ? 0 : this.failed + 1;
    this.network(this.open);
  }

  /** Tells only what changes. */
  network(there) {
    if (there !== this.there) this.tell({ e: 'red', hay: there });
    this.there = there;
  }

  /** The next try makes a new connection. */
  lost() {
    this.socket?.close();
    this.socket = null;
  }

  send(frame, pause) {
    super.send(frame, pause);
    if (!this.words.voiced) this.heard = Date.now();
    else if (Date.now() - this.heard > MUTE) this.check();
  }

  /** A connection may look open long after the network died. */
  async check() {
    this.heard = Date.now();
    const answers = fetch(new URL(this.conf.url).origin, { method: 'HEAD', signal: AbortSignal.timeout(MUTE) });
    if (
      await answers.then(
        () => true,
        () => false,
      )
    )
      return;
    this.lost();
    this.network(false);
  }

  async join() {
    this.tried = Date.now();
    this.socket?.close();
    const { url, modelo, idioma, llave } = this.conf;
    const query = `model=${modelo}&audio_format=pcm_24000&language_code=${idioma}&commit_strategy=manual`;
    const socket = new WebSocket(`wss://${new URL(url).host}/api/alpha/realtime?${query}`, {
      headers: { Authorization: 'Bearer ' + llave },
    });
    this.socket = socket;
    const started = new Promise((done) => {
      socket.onmessage = async ({ data }) => this.read(JSON.parse(data instanceof Blob ? await data.text() : data), done);
      socket.onclose = () => {
        if (this.socket === socket) this.socket = null;
        done();
      };
    });
    await Promise.race([started, sleep(CONNECT)]);
  }

  read(message, started) {
    const kind = message.message_type || message.type;
    this.heard = Date.now();
    if (kind === 'session_started') {
      this.last = Date.now();
      started();
    } else if (/error/i.test(kind)) {
      this.fail(JSON.stringify(message));
      if (this.waiting) this.waiting--;
    } else if (/^partial_transcript/.test(kind)) this.words.guess(message.text);
    else if (/^committed_transcript/.test(kind) && this.waiting) this.answered(message.text);
  }

  pass(frame, pause) {
    if (this.socket?.readyState !== WebSocket.OPEN) return; // it may still be connecting
    this.last = Date.now();
    this.socket.send(
      JSON.stringify({ message_type: 'input_audio_chunk', audio_base_64: frame.toString('base64'), commit: pause, sample_rate: 24000 }),
    );
  }
}

/** One request for each pause, to POST {url}/audio/transcriptions: what most providers, and a Whisper of your own, understand. */
class PerPause extends Transcriber {
  sound = [];
  turn = Promise.resolve(); // the texts arrive in the order in which they were said

  async connect() {}

  start() {
    super.start();
    this.sound = [];
  }

  pass(frame, pause) {
    this.sound.push(frame);
    if (!pause) return;
    const sound = Buffer.concat(this.sound);
    this.sound = [];
    this.turn = this.turn.then(() => this.ask(sound));
  }

  async ask(sound) {
    const { url, modelo, idioma, llave } = this.conf;
    const form = new FormData();
    form.append('file', new Blob([wav(sound)], { type: 'audio/wav' }), 'voice.wav');
    form.append('model', modelo);
    form.append('language', idioma);
    form.append('response_format', 'json');
    try {
      const answer = await fetch(url + '/audio/transcriptions', {
        method: 'POST',
        body: form,
        headers: llave ? { Authorization: 'Bearer ' + llave } : {},
      });
      if (!answer.ok) throw new Error('HTTP ' + answer.status);
      this.answered((await answer.json()).text);
    } catch (error) {
      this.waiting--;
      this.fail(error.message);
    }
  }
}

function wav(sound) {
  const head = Buffer.alloc(44);
  head.write('RIFF');
  head.writeUInt32LE(36 + sound.length, 4);
  head.write('WAVEfmt ', 8);
  head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20); // PCM
  head.writeUInt16LE(1, 22); // mono
  head.writeUInt32LE(24000, 24);
  head.writeUInt32LE(48000, 28);
  head.writeUInt16LE(2, 32);
  head.writeUInt16LE(16, 34);
  head.write('data', 36);
  head.writeUInt32LE(sound.length, 40);
  return Buffer.concat([head, sound]);
}

export function transcriber(conf, words, tell) {
  return new (conf.api === 'transcriptions' ? PerPause : Live)(conf, words, tell);
}
