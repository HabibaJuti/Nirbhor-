/* Nirbhor shared front-end helpers: CSRF fetch, dependent location dropdowns, GPS, price preview, PWA. */
(function () {
  const csrf = () => document.querySelector('meta[name="csrf-token"]').content;
  window.NirbhorFetch = (url, opts = {}) => {
    opts.headers = Object.assign({ 'X-CSRFToken': csrf() }, opts.headers || {});
    opts.credentials = 'same-origin';
    return fetch(url, opts);
  };
  const L = window.NIRBHOR || { lang: 'bn' };
  const nameOf = (o) => (L.lang === 'bn' ? o.name_bn : o.name_en);
  const toBn = (s) => (L.lang === 'bn' ? String(s).replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[d]) : String(s));

  /* ---------- Division > District > Upazila ---------- */
  async function fill(sel, url, selected) {
    sel.disabled = true;
    const keep = sel.options[0];
    sel.innerHTML = '';
    sel.appendChild(keep);
    if (!url) { sel.disabled = false; return; }
    try {
      const rows = await (await fetch(url)).json();
      rows.forEach((r) => {
        const o = document.createElement('option');
        o.value = r.id; o.textContent = nameOf(r);
        if (String(r.id) === String(selected)) o.selected = true;
        sel.appendChild(o);
      });
    } catch (e) { /* offline: leave empty, user sees the placeholder */ }
    sel.disabled = false;
  }
  async function initGroup(g) {
    const div = g.querySelector('[data-loc=division]'), dis = g.querySelector('[data-loc=district]'), upa = g.querySelector('[data-loc=upazila]');
    const sd = g.dataset.selDivision, sdi = g.dataset.selDistrict, su = g.dataset.selUpazila;
    await fill(div, '/api/locations/divisions', sd);
    await fill(dis, sd ? '/api/locations/districts?division_id=' + sd : null, sdi);
    await fill(upa, sdi ? '/api/locations/upazilas?district_id=' + sdi : null, su);
    div.addEventListener('change', async () => { await fill(dis, div.value ? '/api/locations/districts?division_id=' + div.value : null); await fill(upa, null); });
    dis.addEventListener('change', () => fill(upa, dis.value ? '/api/locations/upazilas?district_id=' + dis.value : null));
    g.NirbhorSet = async (c) => {  // used by voice: {division_id, district_id, upazila_id}
      if (c.division_id) { div.value = c.division_id; await fill(dis, '/api/locations/districts?division_id=' + c.division_id, c.district_id); }
      if (c.district_id) { await fill(upa, '/api/locations/upazilas?district_id=' + c.district_id, c.upazila_id); }
    };
  }
  document.querySelectorAll('[data-loc-group]').forEach(initGroup);

  /* ---------- optional GPS (explicit button, never automatic) ---------- */
  const gpsBtn = document.getElementById('gps-btn');
  if (gpsBtn) gpsBtn.addEventListener('click', () => {
    const msg = document.getElementById('gps-msg');
    if (!navigator.geolocation) { msg.textContent = L.lang === 'bn' ? 'এই ব্রাউজারে GPS নেই।' : 'GPS is not available in this browser.'; return; }
    navigator.geolocation.getCurrentPosition((p) => {
      document.getElementById('gps_lat').value = p.coords.latitude.toFixed(6);
      document.getElementById('gps_lng').value = p.coords.longitude.toFixed(6);
      msg.textContent = L.lang === 'bn' ? 'লোকেশন যোগ হয়েছে।' : 'Location added.';
    }, () => { msg.textContent = L.lang === 'bn' ? 'অনুমতি দেওয়া হয়নি। এটি ঐচ্ছিক।' : 'Permission not given. This is optional.'; }, { enableHighAccuracy: true, timeout: 10000 });
  });

  /* ---------- booking price preview ---------- */
  const bf = document.getElementById('booking-form');
  if (bf) {
    const rates = JSON.parse(bf.dataset.rates), cat = bf.querySelector('[name=category_id]'), dur = bf.querySelector('[name=duration_id]'),
      qty = bf.querySelector('[name=quantity]'), out = document.getElementById('price-preview'), unit = document.getElementById('qty-unit');
    const units = JSON.parse(bf.dataset.units);
    const maxes = { hourly: 24, daily: 31, monthly: 12 };
    function refreshDur() {
      const allowed = rates.filter((r) => String(r.cat) === cat.value).map((r) => String(r.dur));
      [...dur.options].forEach((o) => { if (o.value) o.hidden = o.disabled = !allowed.includes(o.value); });
      if (!allowed.includes(dur.value)) dur.value = '';
      calc();
    }
    function calc() {
      const r = rates.find((x) => String(x.cat) === cat.value && String(x.dur) === dur.value);
      if (!r) { out.textContent = '—'; unit.textContent = ''; return; }
      qty.max = maxes[r.code]; unit.textContent = units[dur.value];
      const q = Math.max(1, parseInt(qty.value || '1', 10));
      out.textContent = '৳ ' + toBn((r.rate * q).toLocaleString('en-US')) + '  (' + toBn(r.rate) + ' × ' + toBn(q) + ')';
    }
    cat.addEventListener('change', refreshDur); dur.addEventListener('change', calc); qty.addEventListener('input', calc); refreshDur();
  }

  /* ---------- SOS: ask for GPS only after the worker confirms ---------- */
  const sosForm = document.getElementById('sos-form');
  if (sosForm) sosForm.addEventListener('submit', (e) => {
    if (sosForm.dataset.gpsDone || !navigator.geolocation) return;
    e.preventDefault();
    const go = () => { sosForm.dataset.gpsDone = '1'; sosForm.submit(); };
    navigator.geolocation.getCurrentPosition((p) => { sosForm.lat.value = p.coords.latitude; sosForm.lng.value = p.coords.longitude; go(); }, go, { timeout: 6000, enableHighAccuracy: true });
  });

  /* ---------- PWA (optional: the site works fine without installing) ---------- */
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
})();
