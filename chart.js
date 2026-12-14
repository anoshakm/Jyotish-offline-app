/* ===========================================================
   chart.js — renders the North-Indian (diamond) style chart.
   Houses are FIXED in the diagram; the SIGNS rotate so that
   the rising sign sits in the 1st (top-centre) house.
   =========================================================== */
(function () {
  const SHORT = { Sun:'Su', Moon:'Mo', Mars:'Ma', Mercury:'Me', Jupiter:'Ju',
                  Venus:'Ve', Saturn:'Sa', Rahu:'Ra', Ketu:'Ke' };
  const ORDER = ['Sun','Moon','Mars','Mercury','Jupiter','Venus','Saturn','Rahu','Ketu'];
  const BENEFIC = ['Jupiter','Venus','Mercury','Moon'];

  // label positions for the 12 fixed houses (viewBox 0 0 400 400)
  const HOUSE_POS = {
    1:[200,102], 2:[99,37],  3:[37,99],  4:[99,200],
    5:[37,301],  6:[99,363], 7:[200,298], 8:[301,363],
    9:[363,301], 10:[301,200], 11:[363,99], 12:[301,37]
  };

  function esc(s){ return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }

  function renderNorthChart(svg, varga, ascSign, planetMeta) {
    const houses = varga.houses;               // { signIndex: [planet...] }
    const parts = [];

    // outer frame
    parts.push('<rect class="frame" x="3" y="3" width="394" height="394" rx="6"/>');
    // diamond
    parts.push('<path class="inner" d="M200 4 L396 200 L200 396 L4 200 Z"/>');
    // diagonals
    parts.push('<line class="inner" x1="4" y1="4" x2="396" y2="396"/>');
    parts.push('<line class="inner" x1="396" y1="4" x2="4" y2="396"/>');

    for (let h = 1; h <= 12; h++) {
      const sign = (ascSign + (h - 1)) % 12;
      const [x, y] = HOUSE_POS[h];
      const planets = (houses[sign] || []).slice()
        .sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));

      const lines = [
        { t: 'H' + h, cls: 'house-num' },
        { t: String(sign + 1), cls: 'sign-num' }
      ];
      for (const p of planets) {
        const meta = (planetMeta && planetMeta[p]) || {};
        let cls = 'planet';
        if (meta.retrograde) cls += ' retro';
        else if (BENEFIC.includes(p)) cls += ' benefic';
        lines.push({ t: SHORT[p] || p, cls });
      }
      const lh = 15;
      const y0 = y - (lines.length - 1) * lh / 2;
      lines.forEach((ln, i) => {
        parts.push(
          `<text class="${ln.cls}" x="${x}" y="${y0 + i * lh}" ` +
          `text-anchor="middle" dominant-baseline="middle">${esc(ln.t)}</text>`);
      });
    }

    // Ascendant marker sits in the 1st (top-diamond) house
    parts.push('<text class="asc-tag" x="200" y="46" text-anchor="middle">As</text>');

    svg.innerHTML = parts.join('');
  }

  window.renderNorthChart = renderNorthChart;
  window.PLANET_SHORT = SHORT;
})();
