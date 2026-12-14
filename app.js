/* ===========================================================
   app.js — form handling, API calls and rendering
   =========================================================== */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const SIGNS = ['Aries','Taurus','Gemini','Cancer','Leo','Virgo','Libra','Scorpio',
                 'Sagittarius','Capricorn','Aquarius','Pisces'];
  const ORDER = ['Sun','Moon','Mars','Mercury','Jupiter','Venus','Saturn','Rahu','Ketu'];

  let STATE = null;          // { chart, report }
  let CURRENT_VARGA = 'D1';

  /* ---------------- tabs ---------------- */
  $$('#tabs .tab').forEach(btn => btn.addEventListener('click', () => {
    $$('#tabs .tab').forEach(b => b.classList.toggle('active', b === btn));
    $$('.tab-pane').forEach(p => p.classList.toggle('active', p.id === 'pane-' + btn.dataset.tab));
  }));

  /* ---------------- place autocomplete ---------------- */
  const placeInput = $('#place-input');
  const suggest = $('#place-suggest');
  let sugTimer = null, sugItems = [], sugIndex = -1, activeReq = 0;

  placeInput.addEventListener('input', () => {
    const q = placeInput.value.trim();
    clearTimeout(sugTimer);
    if (q.length < 2) { hideSuggest(); return; }
    sugTimer = setTimeout(() => fetchPlaces(q), 280);
  });
  placeInput.addEventListener('keydown', e => {
    if (suggest.classList.contains('hidden')) return;
    if (e.key === 'ArrowDown') { sugIndex = Math.min(sugIndex + 1, sugItems.length - 1); paintSuggest(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { sugIndex = Math.max(sugIndex - 1, 0); paintSuggest(); e.preventDefault(); }
    else if (e.key === 'Enter' && sugIndex >= 0) { choosePlace(sugItems[sugIndex]); e.preventDefault(); }
    else if (e.key === 'Escape') hideSuggest();
  });
  document.addEventListener('click', e => { if (!e.target.closest('.place-field')) hideSuggest(); });

  async function fetchPlaces(q) {
    const id = ++activeReq;
    try {
      const r = await fetch('/api/geocode?q=' + encodeURIComponent(q));
      const data = await r.json();
      if (id !== activeReq) return;
      sugItems = data.results || [];
      sugIndex = -1;
      if (!sugItems.length) { hideSuggest(); return; }
      paintSuggest();
      suggest.classList.remove('hidden');
    } catch (_) { hideSuggest(); }
  }
  function paintSuggest() {
    suggest.innerHTML = sugItems.map((c, i) => {
      const sub = [c.admin1, c.country].filter(Boolean).join(', ');
      return `<div class="item ${i === sugIndex ? 'active' : ''}" data-i="${i}">` +
             `${c.name}<small>${sub} · ${c.timezone || ''} · (${(+c.lat).toFixed(2)}, ${(+c.lon).toFixed(2)})</small></div>`;
    }).join('');
    $$('#place-suggest .item').forEach(el =>
      el.addEventListener('click', () => choosePlace(sugItems[+el.dataset.i])));
  }
  function choosePlace(c) {
    placeInput.value = [c.name, c.admin1, c.country].filter(Boolean).join(', ');
    const f = $('#birth-form');
    f.lat.value = c.lat; f.lon.value = c.lon; f.tz.value = c.timezone || 'UTC';
    $('#place-info').textContent =
      `Selected: ${c.name} — lat ${(+c.lat).toFixed(4)}, lon ${(+c.lon).toFixed(4)}, tz ${c.timezone}`;
    hideSuggest();
  }
  function hideSuggest() { suggest.classList.add('hidden'); sugIndex = -1; }

  /* ---------------- form submit ---------------- */
  const form = $('#birth-form');
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const f = e.target;
    const msg = $('#form-msg');
    msg.textContent = '';
    if (!f.lat.value || !f.lon.value) {
      msg.textContent = 'Please pick a birth place from the suggestions list.';
      return;
    }
    const payload = {
      name: f.name.value.trim(),
      gender: f.gender.value,
      date: f.date.value,
      time: f.time.value,
      place: f.place.value,
      lat: parseFloat(f.lat.value),
      lon: parseFloat(f.lon.value),
      tz: f.tz.value || 'UTC',
      ayanamsa: f.ayanamsa.value,
      unknownTime: f.unknownTime.checked
    };
    await castChart(payload);
  });

  $('#demo-btn').addEventListener('click', () => {
    castChart({
      name: 'Demo Native', gender: 'female',
      date: '1990-05-15', time: '12:00:00',
      place: 'New Delhi, Delhi, India',
      lat: 28.6139, lon: 77.2090, tz: 'Asia/Kolkata', ayanamsa: 'lahiri'
    });
  });

  async function castChart(payload) {
    const btn = $('#submit-btn');
    btn.disabled = true; btn.textContent = 'Calculating…';
    $('#form-msg').textContent = '';
    try {
      const r = await fetch('/api/chart', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Request failed');
      STATE = data;
      $('#ayan-tag').textContent = data.chart.meta.ayanamsa;
      renderAll();
      $('#results').classList.remove('hidden');
      $('#results').scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (err) {
      $('#form-msg').textContent = '⚠ ' + err.message;
    } finally {
      btn.disabled = false; btn.textContent = 'Cast my chart';
    }
  }

  /* ---------------- rendering ---------------- */
  function renderAll() {
    renderSummary();
    renderChartTab();
    renderPlanets();
    renderCurrent();
    renderAnalysis();
    renderDashaTree();
    renderPanchanga();
  }

  function renderSummary() {
    const c = STATE.chart, r = STATE.report;
    const m = c.meta;
    $('#sum-name').textContent = m.name ? m.name : 'Birth chart';
    const facts = [
      ['Ascendant', `${c.ascendant.sign_name} ${c.ascendant.deg_dms}`],
      ['Moon sign', `${c.planets.Moon.sign_name} • ${c.planets.Moon.nakshatra}`],
      ['Sun sign', `${c.planets.Sun.sign_name}`],
      ['Born', `${m.local_dt_display}`],
      ['Place', m.place || `${m.lat}, ${m.lon}`],
    ];
    $('#sum-facts').innerHTML = facts.map(([k, v]) =>
      `<div class="fact"><b>${v}</b><small>${k}</small></div>`).join('');

    const chain = c.dasha.current_chain || [];
    const md = chain[0];
    $('#sum-dasha').innerHTML = md ? `
      <div class="dl">Current Mahadasha</div>
      <div class="dv">${md.lord}</div>
      <div class="dl">Until ${md.end.slice(0,10)} • ${Math.round(md.progress*100)}% done</div>` : '';
  }

  /* ---- chart tab ---- */
  $$('#varga-seg .seg-btn').forEach(b => b.addEventListener('click', () => {
    $$('#varga-seg .seg-btn').forEach(x => x.classList.toggle('active', x === b));
    CURRENT_VARGA = b.dataset.varga;
    renderChartTab();
  }));

  function renderChartTab() {
    const c = STATE.chart;
    const varga = c.vargas[CURRENT_VARGA];
    window.renderNorthChart($('#north-chart'), varga, varga.asc_sign, c.planets);
    $('#varga-note').textContent = varga.name + ' — Ascendant in ' + SIGNS[varga.asc_sign];
    renderHouseTable(varga);
  }

  function renderHouseTable(varga) {
    const c = STATE.chart;
    const ascSign = varga.asc_sign;
    let html = '<thead><tr><th>House</th><th>Sign</th><th>Sign lord</th><th>Occupants</th><th>Signifies</th></tr></thead><tbody>';
    const THEMES = ['Self, body, mind','Wealth, family, speech','Siblings, courage','Home, mother, comfort',
      'Children, intellect','Health, service, rivals','Marriage, partners','Longevity, transformation',
      'Fortune, dharma, father','Career, status','Gains, friends','Loss, moksha'];
    for (let h = 1; h <= 12; h++) {
      const sign = (ascSign + (h - 1)) % 12;
      const occ = (varga.houses[sign] || []).sort((a,b)=>ORDER.indexOf(a)-ORDER.indexOf(b));
      const signLord = SIGN_LORD[sign];
      const occTxt = occ.length ? occ.map(p => {
        const pi = c.planets[p]; const R = pi && pi.retrograde ? ' <span class="retro-tag">R</span>' : '';
        return `<b>${p}</b>${R}`;
      }).join(', ') : '<span class="muted">—</span>';
      html += `<tr><td><b>${h}</b></td><td>${SIGNS[sign]} <span class="muted">(${sign+1})</span></td>` +
              `<td>${signLord}</td><td>${occTxt}</td><td class="muted">${THEMES[h-1]}</td></tr>`;
    }
    html += '</tbody>';
    $('#house-table').innerHTML = html;
  }

  const SIGN_LORD = {0:'Mars',1:'Venus',2:'Mercury',3:'Moon',4:'Sun',5:'Mercury',
                     6:'Venus',7:'Mars',8:'Jupiter',9:'Saturn',10:'Saturn',11:'Jupiter'};

  function motionTag(p) {
    const pi = STATE.chart.planets[p];
    if (pi.retrograde) return '<span class="tag bad">Retro</span>';
    return '<span class="tag good">Direct</span>';
  }
  function dignityTag(d) {
    if (['Exalted','Moolatrikona','Own sign'].includes(d)) return `<span class="tag good">${d}</span>`;
    if (d === 'Debilitated') return `<span class="tag bad">${d}</span>`;
    if (d === 'Enemy') return `<span class="tag warn">${d}</span>`;
    return `<span class="tag">${d}</span>`;
  }

  function renderPlanets() {
    const c = STATE.chart;
    let html = '<thead><tr><th>Planet</th><th>Sign</th><th>Position</th><th>House</th>' +
               '<th>Nakshatra (pada)</th><th>Dignity</th><th>Motion</th><th>Navamsa</th></tr></thead><tbody>';
    for (const p of ORDER) {
      const d = c.planets[p];
      html += `<tr>
        <td><b>${p}</b> <span class="muted">${d.sanskrit}</span></td>
        <td>${d.sign_name}</td>
        <td>${d.deg_dms}</td>
        <td>${d.house}</td>
        <td>${d.nakshatra} <span class="muted">(p${d.pada})</span></td>
        <td>${dignityTag(d.dignity)}${d.combust ? ' <span class="tag warn">Combust</span>' : ''}</td>
        <td>${motionTag(p)}</td>
        <td>${d.navamsa_sign_name}</td></tr>`;
    }
    html += '</tbody>';
    $('#planet-table').innerHTML = html;
    $('#planet-legend').innerHTML =
      '<span><span class="tag good">green</span> = strong placement</span>' +
      '<span><span class="tag bad">red</span> = retrograde / debilitated</span>' +
      '<span><span class="tag warn">amber</span> = mixed</span>';
  }

  function renderCurrent() {
    const c = STATE.chart, r = STATE.report;
    // sade sati banner
    $('#sade-banner').innerHTML = c.current.sade_sati
      ? `<div class="banner on"><span class="bi">🪐</span><div><b>Sade Sati is active.</b>
           Saturn is transiting the ${c.current.saturn_from_moon_house}th sign from your natal Moon —
           a maturing phase of pressure and growth. Discipline, service and patience are the allies.</div></div>`
      : `<div class="banner off"><span class="bi">🌤️</span><div><b>Sade Sati is not active.</b>
           Saturn is ${c.current.saturn_from_moon_house}th from your natal Moon, outside the
           12-1-2 pressure zone.</div></div>`;

    // dasha cards
    const chain = c.dasha.current_chain || [];
    $('#cur-dasha').innerHTML = chain.map(d => `
      <div class="dcard">
        <div class="lvl">${d.level}</div>
        <div class="lord">${d.lord}</div>
        <div class="dates">${d.start.slice(0,10)} → ${d.end.slice(0,10)}</div>
        <div class="bar"><i style="width:${Math.round(d.progress*100)}%"></i></div>
        <div class="pct">${Math.round(d.progress*100)}% elapsed</div>
      </div>`).join('');

    // transit table
    let html = '<thead><tr><th>Planet</th><th>Sign now</th><th>Position</th><th>House from Lagna</th>' +
               '<th>From natal Moon</th><th>Nakshatra</th><th>Motion</th></tr></thead><tbody>';
    for (const p of ORDER) {
      const t = c.current.transits[p];
      html += `<tr><td><b>${p}</b></td><td>${t.sign_name}</td><td>${t.deg_dms}</td>
        <td>${t.house_from_lagna}</td><td>${t.house_from_moon}</td><td>${t.nakshatra}</td>
        <td>${t.retrograde ? '<span class="tag bad">Retro</span>' : '<span class="tag good">Direct</span>'}</td></tr>`;
    }
    html += '</tbody>';
    $('#transit-table').innerHTML = html;

    $('#current-narrative').innerHTML =
      (r.current_narrative || []).map(x => `<li>${x}</li>`).join('');
  }

  function renderAnalysis() {
    const r = STATE.report;
    $('#analysis-summary').textContent = r.summary;
    $('#personality').textContent = r.personality;
    $('#strengths').innerHTML = r.strengths.map(s => `<li>${s}</li>`).join('');
    $('#challenges').innerHTML = r.challenges.map(s => `<li>${s}</li>`).join('');

    $('#life-areas').innerHTML = r.life_areas.map(a => {
      const dots = Array.from({length:5}, (_,i) =>
        `<i class="${i < a.rating ? 'on' : ''}"></i>`).join('');
      return `<div class="area">
        <div class="area-head"><h4>${a.name}</h4>
          <span class="rate r${a.rating}">${a.label}</span></div>
        <p>${a.text}</p>
        <div class="dots">${dots}</div>
      </div>`;
    }).join('');

    const yg = STATE.chart.yogas;
    $('#yogas').innerHTML = yg.length ? yg.map(y => `
      <div class="yoga ${y.type}">
        <h5>${y.name}</h5><div class="sa">${y.sanskrit}</div>
        <p>${y.desc}</p></div>`).join('')
      : '<p class="muted">No classical special yogas were detected in this chart.</p>';

    $('#predictions').innerHTML = r.predictions.map(p => `<li>${p}</li>`).join('');
    $('#planet-notes').innerHTML = ORDER.map(p =>
      `<div class="pnote"><b>${p}</b><span>${r.planet_notes[p] || ''}</span></div>`).join('');
    $('#remedies').innerHTML = r.remedies.map(x => `<li>${x}</li>`).join('');
  }

  function renderDashaTree() {
    const c = STATE.chart;
    const asof = c.current.asof;
    const tree = c.dasha.tree;
    const isActive = n => n.start <= asof && asof < n.end;

    function subNodes(list, depth) {
      return list.map(n => {
        const dur = years((new Date(n.end) - new Date(n.start)) / 86400000);
        const opened = n.sub && n.sub.length && depth < 2;
        return `<div class="dnode ${isActive(n) ? 'active' : ''}">
          <div class="dhead toggle">
            <span class="chev">${n.sub && n.sub.length ? '▸' : '·'}</span>
            <span class="dl">${n.lord}</span>
            <span class="dd">${n.start.slice(0,10)} → ${n.end.slice(0,10)}</span>
            <span class="dur">${dur}</span>
          </div>
          ${n.sub && n.sub.length ? `<div class="sub">${subNodes(n.sub, depth + 1)}</div>` : ''}
        </div>`;
      }).join('');
    }
    $('#dasha-tree').innerHTML = tree.map(n => {
      const dur = years((new Date(n.end) - new Date(n.start)) / 86400000);
      return `<div class="dnode ${isActive(n) ? 'active' : ''}">
        <div class="dhead toggle">
          <span class="chev">▸</span>
          <span class="dl">${n.lord}</span>
          <span class="dd">${n.start.slice(0,10)} → ${n.end.slice(0,10)}</span>
          <span class="dur">${dur}</span>
        </div>
        <div class="sub">${subNodes(n.sub || [], 1)}</div>
      </div>`;
    }).join('');

    $$('#dasha-tree .toggle').forEach(h => h.addEventListener('click', e => {
      const node = h.closest('.dnode');
      node.classList.toggle('open');
      e.stopPropagation();
    }));
    // auto-open the active mahadasha
    const active = $('#dasha-tree .dnode.active');
    if (active) active.classList.add('open');
  }

  function years(days) {
    const y = days / 365.2425;
    if (y >= 1) return y.toFixed(1) + ' yr';
    return Math.round(days) + ' d';
  }

  function renderPanchanga() {
    const c = STATE.chart;
    const p = c.panchanga;
    const items = [['Tithi', p.tithi], ['Vara (weekday)', p.vara],
                   ['Nakshatra', p.nakshatra], ['Yoga', p.yoga],
                   ['Karana', p.karana], ['Paksha', p.paksha]];
    $('#panchanga').innerHTML = items.map(([k, v]) =>
      `<div class="pitem"><small>${k}</small><b>${v}</b></div>`).join('');

    const m = c.meta;
    const rows = [
      ['Name', m.name || '—'], ['Gender', m.gender || '—'],
      ['Local birth time', m.local_dt_display], ['UTC', m.utc_dt.replace('T',' ').slice(0,19)],
      ['Julian Day (UT)', m.jd], ['Place', m.place || '—'],
      ['Latitude', m.lat], ['Longitude', m.lon], ['Timezone', m.tz],
      ['Ayanamsa', `${m.ayanamsa} (${m.ayanamsa_value}°)`],
      ['House system', m.house_system + ' (whole-sign rendering)'],
      ['Moon nakshatra at birth', c.dasha.moon_nakshatra.name + ' (lord ' + c.dasha.moon_nakshatra.lord + ')'],
      ['Birth time known', m.unknown_time ? 'Approximate' : 'Yes'],
    ];
    $('#meta-table').innerHTML = '<tbody>' + rows.map(([k, v]) =>
      `<tr><td class="muted">${k}</td><td><b>${v}</b></td></tr>`).join('') + '</tbody>';
  }

  /* ---------------- health ---------------- */
  fetch('/api/health').then(r => r.json()).then(d => {
    $('#health-chip').textContent = 'engine: ' + (d.engine || 'ready');
  }).catch(() => { $('#health-chip').textContent = 'engine: offline'; });

})();
