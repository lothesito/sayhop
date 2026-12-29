// The microphone, in frames of 20 ms: mono, 24 kHz, 16 bits.
import { spawn } from 'node:child_process';

export const MS = 20;
export const BYTES = 960;
export const SILENCE = Buffer.alloc(BYTES);
/** A peak under this is never a voice. */
export const VOICE = 500;

/** The loudest sample of a frame. */
export function peakOf(frame) {
  let peak = 0;
  for (let i = 0; i + 1 < frame.length; i += 2) peak = Math.max(peak, Math.abs(frame.readInt16LE(i)));
  return peak;
}

/**
 * Starts to record. `command` writes the sound to its output: each system has its own.
 * Returns the function that stops it.
 */
export function record(command, { onFrame, onEnd = () => {}, onError }) {
  const recorder = spawn(command[0], command.slice(1), { stdio: ['ignore', 'pipe', 'ignore'] });
  let rest = Buffer.alloc(0);
  recorder.on('error', () => onError('the microphone could not be opened'));
  recorder.on('close', onEnd);
  recorder.stdout.on('data', (data) => {
    rest = Buffer.concat([rest, data]);
    while (rest.length >= BYTES) {
      const frame = Buffer.from(rest.subarray(0, BYTES));
      rest = rest.subarray(BYTES);
      onFrame(frame, peakOf(frame));
    }
  });
  return () => recorder.kill();
}
