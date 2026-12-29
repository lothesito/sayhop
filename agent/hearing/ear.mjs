// The ear of Sayhop, a process of its own. It takes orders and tells what it hears as lines of JSON. The agent is in sayhop/ear.py.
//
//   takes  {conf: {url, api, modelo, idioma, llave, graba}}   who transcribes, and the command that records
//          {graba} {idioma}                                   another microphone, another language
//          {mic: true} {fin: true} {cancela: true}            the talk key goes down, goes up, or it was only a tap
//          {abierto: true|false} {corta: true}                the microphone stays open, or closes; the order ends now
//          {seguro: text}                                     it is clear what to do with these words: a shorter silence ends the order
//   tells  listo, abierto, cerrado, error                     and `nivel`: how loud the voice is
//          red                                                `hay`: whether the transcription can be reached
//          empieza, oye, texto, final                         a voice starts; words that may change; the text until a pause; the whole order
//                                                             (`por`: silencio, ruido or corte ended it; `ruido`: the noise of the room)
import readline from 'node:readline';
import { CLEAR, DOUBT, Ending, NOISE } from './ending.mjs';
import { Hold } from './hold.mjs';
import { Open } from './open.mjs';
import { transcriber } from './transcriber.mjs';
import { Words } from './words.mjs';

const tell = (event) => process.stdout.write(JSON.stringify({ t: Date.now(), ...event }) + '\n');

class Ear {
  constructor() {
    this.tell = tell;
    this.ending = new Ending(CLEAR, DOUBT, NOISE);
    this.words = new Words(this.ending, tell);
    this.turn = Promise.resolve(); // one thing after another: they share the microphone and the words
    this.hold = this.open = null;
  }

  take(order) {
    if (order.conf) this.start(order.conf);
    if (order.graba) this.conf.graba = order.graba;
    if (order.idioma) this.speak(order.idioma);
    if (order.seguro) this.words.settle(order.seguro, this.transcriber.waiting > 0);
    if (order.corta) this.open?.endNow();
    if (order.abierto === false) this.shut();
    if (order.abierto && !this.open) this.stayOpen();
    if (order.mic) this.press();
    if (order.fin) this.hold?.release(false);
    if (order.cancela) this.hold?.release(true);
  }

  start(conf) {
    this.conf = conf;
    this.transcriber = transcriber(conf, this.words, tell);
    this.next(async () => {
      await this.transcriber.connect();
      tell({ e: 'listo' });
    });
  }

  /** The language is part of the connection, so there is a new one. */
  speak(idioma) {
    this.conf.idioma = idioma;
    this.next(() => {
      this.transcriber.lost();
      return this.transcriber.connect();
    });
  }

  next(what) {
    this.turn = this.turn.then(what);
  }

  stayOpen() {
    const open = (this.open = new Open(this));
    this.next(() => (this.open === open ? open.run() : null)); // it may be closed before its turn
  }

  shut() {
    this.open?.close();
    this.open = null;
  }

  press() {
    if (this.hold && !this.hold.released) this.hold.release(false);
    const hold = (this.hold = new Hold(this));
    this.next(() => hold.run());
  }
}

const ear = new Ear();
readline
  .createInterface({ input: process.stdin })
  .on('line', (line) => ear.take(JSON.parse(line)))
  .on('close', () => process.exit(0));
