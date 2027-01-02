/* Shared manual comparison. Only two measurement endpoints, never a rig/AI call. */
(() => {
  'use strict';
  const tr = (key, vars) => window.TCLanguage?.t(key, vars) || key;
  const LIMIT = 12 * 1024 * 1024;
  function mount(root) {
    if (root.dataset.measureReady) return;
    root.dataset.measureReady = '1';
    root.classList.add('measure-compare');
    const drawer = root.closest('.recording-compare'), popup = root.closest('.comparepop');
    function place() {
      if (!popup || !drawer?.open) return;
      popup.style.left = '0px';
      const box = popup.getBoundingClientRect();
      const shift = box.right > innerWidth - 16 ? innerWidth - 16 - box.right : box.left < 16 ? 16 - box.left : 0;
      popup.style.left = `${shift}px`;
    }
    drawer?.addEventListener('toggle', place);
    window.addEventListener('resize', place);
    const add = (tag, text, parent = root, attrs = {}) => {
      const el = document.createElement(tag);
      if (text !== null) el.textContent = text;
      for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
      parent.append(el); return el;
    };
    add('p', tr("Compare supplied recordings, not presets. No recording, playback, AI call or hardware change."));
    add('p', tr("16-bit PCM WAV, mono/stereo, 44.1/48/88.2/96 kHz. Up to 30 seconds and 12 MiB per file. LUFS requires 48 kHz."));
    const controls = add('div', null, root, {class: 'mc-files'});
    const names = [tr("Reference recording"), tr("Your recorded output")];
    const files = names.map((name, i) => {
      const label = add('label', name, controls);
      return add('input', null, label, {type: 'file', accept: '.wav,audio/wav', class: `mc-file-${i}`});
    });
    const baselineLabel = add('label', tr("Compare against"));
    const baseline = add('select', null, baselineLabel, {class: 'mc-baseline'});
    names.forEach((name, i) => add('option', name, baseline, {value: String(i)}));
    const consentLabel = add('label', null, root, {class: 'mc-consent'});
    const consent = add('input', null, consentLabel, {type: 'checkbox', class: 'mc-authorized'});
    add('span', tr("I have permission to use both recordings."), consentLabel);
    const buttons = add('div', null, root, {class: 'mc-buttons'});
    const compare = add('button', tr("COMPARE RECORDINGS"), buttons, {type: 'button', class: 'mc-go'});
    const cancel = add('button', tr("CANCEL"), buttons, {type: 'button', class: 'mc-cancel'});
    const clear = add('button', tr("CLEAR RESULTS"), buttons, {type: 'button', class: 'mc-clear'});
    const status = add('p', tr("Choose two recordings and a named baseline. A connected device is not required."), root,
      {role: 'status', class: 'mc-status', 'aria-live': 'polite'});
    const output = add('div', null, root, {class: 'mc-results'});
    add('p', tr("Files are measured locally by this TC server and are not saved. Only measurements are cached in memory; they expire for reuse after 15 minutes. Restarting TC clears the cache."));
    add('p', tr("Different notes, picking, instruments and recording chains can explain differences. Uploads do not prove an isolated guitar, a Fractal recording, matched performances or physical loudness. No automatic tone score."));
    let epoch = 0, controller = null, cache = [null, null], busy = false;
    const active = on => { busy = on; compare.disabled = on; cancel.disabled = !on; root.setAttribute('aria-busy', String(on)); };
    active(false);
    function invalidate(message, reset = true) {
      epoch++; controller?.abort(); controller = null;
      if (reset) cache = [null, null];
      active(false); output.replaceChildren(); status.textContent = message;
    }
    files.forEach(file => file.addEventListener('change', () => invalidate(tr("Recording changed. Compare again; previous results are no longer current."))));
    baseline.addEventListener('change', () => invalidate(tr("Baseline changed. Compare again; the difference direction changes."), false));
    consent.addEventListener('change', () => invalidate(tr("Confirm permission before comparing."), false));
    cancel.onclick = () => invalidate(tr("Comparison cancelled. An accepted analysis may finish; no audio is saved and nothing reaches the rig."));
    clear.onclick = () => invalidate(tr("Results cleared here. Cached measurements expire for reuse after 15 minutes; no audio was saved."));
    function read(file, signal) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) { reject(new DOMException('Cancelled', 'AbortError')); return; }
        const reader = new FileReader();
        const abort = () => { reader.abort(); reject(new DOMException('Cancelled', 'AbortError')); };
        signal.addEventListener('abort', abort, {once: true});
        reader.onload = () => { signal.removeEventListener('abort', abort); resolve(String(reader.result).split(',')[1]); };
        reader.onerror = () => { signal.removeEventListener('abort', abort); reject(new Error(tr("The selected file could not be read."))); };
        reader.readAsDataURL(file);
      });
    }
    async function post(url, body, signal) {
      const response = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body), signal});
      const data = await response.json();
      if (!response.ok) {
        if (response.status === 404) cache = [null, null];
        throw new Error(data.error || tr("The measurement request was refused."));
      }
      return data;
    }
    const value = (x, unit = '') => typeof x === 'number' && Number.isFinite(x) ? `${x.toFixed(2)}${unit}` : tr("Not measured");
    function render(result, baselineIndex) {
      output.replaceChildren();
      const other = 1 - baselineIndex;
      add('p', `${names[other]} - ${names[baselineIndex]}`, output, {class: 'mc-direction'});
      if (result.same_content) add('p', tr("Both files contain identical data. This is not an independent recording check."), output);
      const metrics = add('div', null, output, {class: 'mc-metrics'});
      [result.baseline_upload, result.upload].forEach((record, i) => {
        const card = add('section', null, metrics), m = record.measurement;
        add('h4', i ? names[other] : names[baselineIndex], card);
        add('p', m.valid ? tr("Acquisition valid; this does not approve the tone.") : `${tr("Invalid acquisition")}: ${m.invalid_reason}`, card);
        add('p', `${tr("Sample rate")}: ${m.rate} Hz | ${tr("Channels")}: ${m.channels}`, card);
        add('p', `${tr("Integrated loudness")}: ${value(m.loudness?.integrated_lufs, ' LUFS')}`, card);
        add('p', `${tr("Spectral centroid")}: ${value(m.centroid_hz, ' Hz')}`, card);
        add('p', `${tr("Stereo correlation")}: ${value(m.stereo?.correlation)}`, card);
        add('p', `${tr("Crest factor")}: ${value(m.dynamics?.crest_db, ' dB')}`, card);
        for (const fact of m.missing_facts || []) {
          if (!fact.startsWith('a reference to compare bands against')) add('p', fact, card);
        }
        add('p', `SHA256 ${record.sha256.slice(0, 12)}`, card);
      });
      if (result.compare.error) { add('p', result.compare.error, output); return; }
      const wrap = add('div', null, output, {class: 'mc-table'}), table = add('table', null, wrap);
      const head = add('tr', null, add('thead', null, table));
      [tr("Region"), tr("Range"), tr("Difference (dB)")].forEach(text => add('th', text, head));
      const body = add('tbody', null, table);
      for (const [name, delta] of Object.entries(result.compare.band_deltas_db)) {
        const row = add('tr', null, body), band = result.upload.method.bands[name];
        add('td', name.replaceAll('_', ' '), row);
        add('td', `${band[0]}-${band[1]} Hz`, row);
        add('td', `${delta > 0 ? '+' : ''}${value(delta)}`, row);
      }
      add('p', tr("Band differences are relative to each file's whole-spectrum energy, not absolute output level."), output);
      add('p', `${tr("Loudness difference")}: ${value(result.compare.loudness_delta_lu, ' LU')}`, output);
      add('p', `${tr("Correlation difference")}: ${value(result.compare.correlation_delta)}`, output);
      add('p', tr("Shared fm9.measure analysis: active-window mono spectrum, 8192-point FFT and 1/6-octave smoothing. Stereo and loudness use their existing channel rules."), output);
    }
    compare.onclick = async () => {
      if (busy) return;
      const chosen = files.map(input => input.files[0]);
      if (!consent.checked || chosen.some(file => !file)) { status.textContent = tr("Choose both WAV files and confirm permission."); return; }
      if (chosen.some(file => file.size > LIMIT)) { status.textContent = tr("Choose files of at most 12 MiB each."); return; }
      const current = ++epoch, baselineIndex = Number(baseline.value);
      controller = new AbortController(); const {signal} = controller;
      active(true); output.replaceChildren();
      try {
        for (let i = 0; i < 2; i++) {
          if (!cache[i] || cache[i].file !== chosen[i]) {
            status.textContent = `${tr("Measuring")}: ${names[i]}`;
            const data = await read(chosen[i], signal);
            const record = await post('/api/measure/upload', {data, authorized: true}, signal);
            if (current !== epoch) return;
            cache[i] = {file: chosen[i], id: record.id};
          }
        }
        const result = await post('/api/measure', {upload: cache[1-baselineIndex].id,
          baseline_upload: cache[baselineIndex].id, baseline_label: names[baselineIndex]}, signal);
        if (current !== epoch) return;
        render(result, baselineIndex);
        status.textContent = result.compare.error ? tr("Comparison unavailable. Check each recording's acquisition result.") : tr("Comparison complete. Differences are evidence, not a tone approval. Nothing sent to the rig.");
      } catch (error) {
        if (current === epoch) status.textContent = error.name === 'AbortError' ? tr("Comparison cancelled.") : error.message;
      } finally { if (current === epoch) { active(false); controller = null; } }
    };
  }
  window.TCMeasureCompare = Object.freeze({mount});
  const start = () => document.querySelectorAll('[data-measure-compare]').forEach(mount);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {once: true}); else start();
})();
