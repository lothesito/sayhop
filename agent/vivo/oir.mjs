// Oído en vivo: manda cada frase a velocidad real y mide desde el final de la voz hasta el texto final. stdin: {llave, casos:[{pcm,frase,nombres}], quien, salida}
import fs from 'fs'; const E = JSON.parse(fs.readFileSync(0, 'utf8')), dormir = ms => new Promise(f => setTimeout(f, ms)), R = [];
const Q = {voxtral: 'mistralai/voxtral-mini-transcribe-realtime-3-1', voxtral_pantalla: 'mistralai/voxtral-mini-transcribe-realtime-3-1', inworld: 'inworld/inworld-stt-1.5-realtime', scribe: 'elevenlabs/scribe-v3-live&audio_format=pcm_24000&language_code=es&commit_strategy=manual'}[E.quien];
async function caso(c) {
  const r = {frase: c.frase, texto: '', parcial: '', eventos: {}}, ws = new WebSocket('wss://openrouter.ai/api/alpha/realtime?model=' + Q, {headers: {Authorization: 'Bearer ' + E.llave}}); let fin = 0, listo = false, cierra; const ya = new Promise(f => cierra = f);
  const acaba = t => { if (!fin || r.ms) return; r.texto = t || r.parcial; r.ms = Math.round(performance.now() - fin); cierra() };
  ws.onmessage = async e => { let d = e.data; if (d instanceof Blob) d = await d.text(); const m = JSON.parse(d), k = m.type || m.message_type || Object.keys(m.result || m)[0]; r.eventos[k] = (r.eventos[k] || 0) + 1; if (/error/i.test(k)) r.error = JSON.stringify(m).slice(0, 200);
    if (/session\.(updated|created)|session_started/.test(k)) listo = true;
    if (k == 'transcription.text.delta') { r.parcial += m.text ?? m.delta ?? ''; r.ult = performance.now() } if (k == 'transcription.done') acaba(m.text);
    if (k == 'partial_transcript') r.parcial = m.text; if (/^committed_transcript/.test(k)) acaba(m.text);
    const t = m.result?.transcription; if (t) { const x = t.transcript ?? t.text ?? ''; if (t.isFinal) { r.hecho = ((r.hecho || '') + ' ' + x).trim(); if (fin) acaba(r.hecho) } else r.parcial = x } };
  ws.onerror = e => { r.error ||= 'conexión ' + (e.message || '') }; ws.onclose = e => { r.error ||= r.ms ? undefined : `cierre ${e.code} ${e.reason}`; cierra() };
  for (let i = 0; i < 80 && ws.readyState == 0; i++) await dormir(50); if (ws.readyState != 1) { R.push(r); return }
  if (E.quien.startsWith('voxtral')) ws.send(JSON.stringify({type: 'session.update', session: {audio_format: {encoding: 'pcm_s16le', sample_rate: 24000}, language: 'es', target_streaming_delay_ms: 240, ...(E.quien == 'voxtral_pantalla' ? {context_bias: c.nombres} : {})}}));
  if (E.quien == 'inworld') { ws.send(JSON.stringify({audioProtocol: 'JSON', transcribeConfig: {audioEncoding: 'LINEAR16', sampleRateHertz: 24000, numberOfChannels: 1, language: 'es'}})); listo = true }
  for (let i = 0; i < 60 && !listo; i++) await dormir(50);
  const b = fs.readFileSync(c.pcm), t0 = performance.now(); for (let i = 0, k = 1; i < b.length; i += 4800, k++) { const a = b.subarray(i, i + 4800).toString('base64'); ws.send(JSON.stringify(E.quien == 'inworld' ? {audioChunk: {content: a}} : E.quien == 'scribe' ? {message_type: 'input_audio_chunk', audio_base_64: a, commit: i + 4800 >= b.length, sample_rate: 24000} : {type: 'input_audio.append', audio: a})); await dormir(Math.max(0, t0 + Math.min(k * 100, b.length / 48) - performance.now())) }
  fin = performance.now(); if (E.quien.startsWith('voxtral')) ws.send(JSON.stringify({type: 'input_audio.end'})); if (E.quien == 'inworld') ws.send(JSON.stringify({endTurn: {}}));
  await Promise.race([ya, dormir(6000)]); if (!r.ms) { r.texto = r.hecho || r.parcial; r.error ||= 'sin final' } R.push(r); try { ws.close() } catch {}
}
let i = 0; const T = []; for (const c of E.casos) { T.push(caso(c)); await dormir(E.cada || 3200) } await Promise.all(T); fs.writeFileSync(E.salida, JSON.stringify(R)); process.exit(0)
