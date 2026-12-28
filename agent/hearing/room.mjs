// Tells a voice from the noise of the room, by how loud each frame is and for how long.
import { VOICE } from './microphone.mjs';

const LASTS = 4; // loud frames, more or less in a row, are a voice: a key of the keyboard is one or two
const SECOND = 50; // frames
const OVER = { starts: 3, goesOn: 2.2, loudest: 0.12 }; // times the noise, and part of the loudest sound of the phrase

export class Room {
  noise = 150; // the peak when nobody talks

  constructor() {
    this.begin();
  }

  /** A phrase begins, or the wait for one. */
  begin() {
    this.loud = this.loudest = 0;
    this.last = []; // peaks of the last second
  }

  /** While nobody talks. Answers whether a voice starts here. */
  starts(peak) {
    this.noise += (peak - this.noise) * (peak < this.noise ? 0.2 : 0.004);
    return this.lasts(peak >= Math.max(VOICE, OVER.starts * this.noise));
  }

  /** While somebody talks. Answers whether the voice is still there. */
  goesOn(peak) {
    this.last.push(peak);
    if (this.last.length > SECOND) {
      this.last.shift();
      this.noise = Math.max(this.noise, Math.min(...this.last)); // nobody talks for a second without a gap: that is a fan
    }
    this.loudest = Math.max(this.loudest, peak);
    return this.lasts(peak >= Math.max(VOICE, OVER.goesOn * this.noise, OVER.loudest * this.loudest));
  }

  lasts(loud) {
    this.loud = loud ? Math.min(LASTS + 2, this.loud + 1) : Math.max(0, this.loud - 1);
    return this.loud >= LASTS;
  }
}
