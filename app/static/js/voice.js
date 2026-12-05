/* Nirbhor voice client.
   Browser mic -> MediaRecorder -> Python backend (/api/voice/transcribe) -> structured result -> field/action.
   Manual typing always stays available. Nothing sensitive runs without an explicit confirmation. */
(function () {
  const N = window.NIRBHOR || {};
  const I = N.i18n || {};
  const bn = N.lang === 'bn';
  const statusBox = document.getElementById('voice-status'), statusText = document.getElementById('voice-status-text'), statusIcon = document.getElementById('voice-status-icon');
  const ICONS = { ready: 'mic', listening: 'graphic_eq', processing: 'hourglass_top', recognized: 'check_circle', confirm: 'help', error: 'error' };
  let hideTimer, active = null, pinWarned = false;

  function setStatus(state, text, sticky) {
    clearTimeout(hideTimer);
    statusIcon.textContent = ICONS[state] || 'mic';
    statusText.textContent = text || I[state] || '';
    statusBox.classList.remove('hidden');
    if (!sticky) hideTimer = setTimeout(() => statusBox.classList.add('hidden'), 4500);
  }

  /* ---------- text to speech: on-device browser voice first, Python (espeak-ng) as fallback ---------- */
  function haveBrowserVoice() {
    if (!('speechSynthesis' in window)) return false;
    const want = bn ? 'bn' : 'en';
    return speechSynthesis.getVoices().some((v) => v.lang.toLowerCase().startsWith(want));
  }
  async function speak(text) {
    if (!text) return;
    try {
      if (haveBrowserVoice()) {
        await new Promise((res) => { const u = new SpeechSynthesisUtterance(text); u.lang = bn ? 'bn-BD' : 'en-US'; u.onend = u.onerror = res; speechSynthesis.cancel(); speechSynthesis.speak(u); });
        return;
      }
      if (bn) {
        const r = await NirbhorFetch('/api/voice/tts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
        if (r.ok) { const a = new Audio(URL.createObjectURL(await r.blob())); await new Promise((res) => { a.onended = a.onerror = res; a.play().catch(res); }); }
      }
    } catch (e) { /* text prompt is still shown on screen */ }
  }

  function confirmDialog(text) {
    return new Promise((resolve) => {
      const d = document.getElementById('voice-confirm');
      document.getElementById('voice-confirm-text').textContent = text;
      const yes = document.getElementById('voice-confirm-yes'), no = document.getElementById('voice-confirm-no');
      const done = (v) => { yes.onclick = no.onclick = null; d.close(); resolve(v); };
      yes.onclick = () => done(true); no.onclick = () => done(false); d.oncancel = () => done(false);
      d.showModal(); setStatus('confirm', null, true);
    });
  }

  /* ---------- recording (stops on silence or after 8 s, or when the mic is tapped again) ---------- */
  async function record(btn) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream), chunks = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    const ctx = new (window.AudioContext || window.webkitAudioContext)(), an = ctx.createAnalyser();
    ctx.createMediaStreamSource(stream).connect(an);
    const buf = new Uint8Array(an.fftSize);
    let heard = false, quiet = 0;
    const timer = setInterval(() => {
      an.getByteTimeDomainData(buf);
      let s = 0; for (const v of buf) s += Math.abs(v - 128);
      const loud = s / buf.length > 3;
      if (loud) { heard = true; quiet = 0; } else if (heard && ++quiet > 14) stop();   // ~1.4 s of silence
    }, 100);
    const maxT = setTimeout(stop, 8000);
    active = { stop };
    function stop() { clearInterval(timer); clearTimeout(maxT); if (rec.state !== 'inactive') rec.stop(); }
    return new Promise((resolve) => {
      rec.onstop = () => { stream.getTracks().forEach((t) => t.stop()); ctx.close(); active = null; resolve(new Blob(chunks, { type: rec.mimeType || 'audio/webm' })); };
      rec.start();
    });
  }

  function applyValue(el, kind, value) {
    if (!el) return;
    if (el.tagName === 'TEXTAREA' && el.value && kind === 'address') el.value = el.value + ' ' + value; else el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }

  async function handle(btn) {
    if (active) { active.stop(); return; }                       // second tap = stop recording
    const kind = btn.dataset.voice, target = btn.dataset.target ? document.querySelector(btn.dataset.target) : null;
    if (kind === 'pin' && !pinWarned) {
      const ok = await confirmDialog(bn ? 'সতর্কতা: পিন মুখে বললে আশেপাশের মানুষ শুনতে পারে। নিরাপদ থাকতে নিচের নম্বর প্যাড বা কিবোর্ড ব্যবহার করুন। তবুও ভয়েসে বলতে চান?' : 'Warning: people nearby can hear a spoken PIN. The keypad or keyboard is safer. Speak it anyway?');
      if (!ok) { target && target.focus(); return; }
      pinWarned = true;
    }
    if (!(navigator.mediaDevices && window.MediaRecorder)) { setStatus('error', I.unavailable); target && target.focus(); return; }
    btn.classList.add('listening');
    try {
      setStatus('ready', btn.dataset.prompt, true);
      await speak(btn.dataset.prompt);
      setStatus('listening', null, true);
      const blob = await record(btn);
      btn.classList.remove('listening');
      setStatus('processing', null, true);
      const fd = new FormData(); fd.append('audio', blob, 'speech.webm'); fd.append('kind', kind);
      const r = await NirbhorFetch('/api/voice/transcribe', { method: 'POST', body: fd });
      const res = await r.json().catch(() => ({}));
      if (r.status === 501) { setStatus('error', I.unavailable); target && target.focus(); return; }
      if (!r.ok || res.status !== 'recognized') { setStatus('error', bn ? 'ঠিক শুনতে পারিনি। আবার চেষ্টা করুন বা লিখুন।' : 'Could not hear that. Try again or type.'); return; }
      await onResult(btn, kind, target, res);
    } catch (e) {
      setStatus('error', e && e.name === 'NotAllowedError' ? (bn ? 'মাইক্রোফোনের অনুমতি দিন বা লিখে দিন।' : 'Allow the microphone or type instead.') : I.error);
    } finally { btn.classList.remove('listening'); }
  }

  async function onResult(btn, kind, target, res) {
    if (kind === 'command') return runCommand(btn, res);
    if (kind === 'location') {
      const c = res.candidates && res.candidates[0];
      if (!c) { setStatus('error', bn ? 'জায়গাটি চিনতে পারিনি।' : 'Place not recognised.'); return; }
      if (!await confirmDialog((bn ? 'আপনি বললেন: ' : 'You said: ') + (bn ? c.name_bn : c.name_en) + (bn ? '। ঠিক আছে?' : '. Correct?'))) return;
      const g = btn.closest('[data-loc-group]'); g && g.NirbhorSet && await g.NirbhorSet(c);
      setStatus('recognized'); return;
    }
    const shown = kind === 'pin' ? '••••' : res.value;
    if (kind === 'phone' || kind === 'name' || res.uncertain || !res.valid) {
      // phone numbers and names are always read back; uncertain / invalid results too
      const ok = await confirmDialog((bn ? 'আপনি বললেন: ' : 'You said: ') + shown + (bn ? '। ঠিক আছে?' : '. Is that right?'));
      if (!ok) { target && target.focus(); return; }
    }
    if (kind === 'pin' && !res.valid) { setStatus('error', bn ? 'ঠিক ৪টি সংখ্যা দরকার।' : 'Exactly 4 digits needed.'); return; }
    applyValue(target, kind, res.value);
    setStatus('recognized', bn ? 'লেখা হয়েছে' : 'Filled in');
  }

  const LABEL = { accept: bn ? 'কাজটি গ্রহণ করা' : 'accept this job', reject: bn ? 'কাজটি প্রত্যাখ্যান করা' : 'reject this job', sos: bn ? 'জরুরি সাহায্য পাতা খোলা' : 'open Emergency SOS',
    show_jobs: bn ? 'কাজ খুঁজুন' : 'Find Work', show_my_work: bn ? 'আমার কাজ' : 'My Work', show_bookings: bn ? 'আমার বুকিং' : 'My Bookings', show_money: bn ? 'আমার টাকা' : 'My Money' };

  async function runCommand(btn, res) {
    if (!res.intent) { setStatus('error', bn ? 'ঠিক বুঝিনি। বোতাম চাপুন বা আবার বলুন।' : 'Not understood. Tap a button or try again.'); return; }
    const bid = btn.dataset.bookingId;
    if ((res.intent === 'accept' || res.intent === 'reject') && !bid) { setStatus('error', bn ? 'কোন কাজ? কাজের কার্ডের মাইক ব্যবহার করুন।' : 'Which job? Use the mic on a job card.'); return; }
    if (res.requires_confirmation) {
      const q = (bn ? 'আপনি বললেন: “' : 'You said: "') + (res.spoken || '') + (bn ? '”। আপনি কি ' + LABEL[res.intent] + ' চান?' : '". Do you want to ' + LABEL[res.intent] + '?');
      speak(q);
      if (!await confirmDialog(q)) { setStatus('ready', bn ? 'বাতিল করা হয়েছে' : 'Cancelled'); return; }
    }
    const go = { show_jobs: N.routes.jobs, show_my_work: N.routes.my_work, show_bookings: N.routes.bookings, show_money: N.routes.money, sos: N.routes.sos }[res.intent];
    if (go) { location.href = go; return; }         // SOS only OPENS the confirmation page; it never sends by voice
    const r = await NirbhorFetch('/worker/booking/' + bid + '/' + res.intent, { method: 'POST', headers: { Accept: 'application/json' } });
    const j = await r.json().catch(() => ({}));
    if (r.ok) { setStatus('recognized', bn ? 'হয়েছে' : 'Done'); setTimeout(() => location.reload(), 600); } else setStatus('error', j.message || I.error);
  }

  document.addEventListener('click', (e) => { const b = e.target.closest('[data-voice]'); if (b) { e.preventDefault(); handle(b); } });
  if ('speechSynthesis' in window) speechSynthesis.getVoices();  // warm up the voice list
  window.NirbhorVoice = { speak, setStatus };
})();
