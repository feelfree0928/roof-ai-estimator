(function () {
  const form = document.getElementById('report-form');
  const status = document.getElementById('status');
  const submitBtn = document.getElementById('submit-btn');
  const pitchInput = document.getElementById('pitch');

  // Pitch options with SVG roof diagrams (side view: rise over 12 run)
  const pitchSlopes = { '3:12': 3, '4:12': 4, '6:12': 6, '8:12': 8 };
  const pitchOptions = [
    { value: '3:12', label: '3:12' },
    { value: '4:12', label: '4:12' },
    { value: '6:12', label: '6:12' },
    { value: '8:12', label: '8:12' },
  ];

  function pitchSvg(rise) {
    var run = 12;
    var w = 40;
    var h = 24;
    var scale = Math.min(w / run, h / rise);
    var rx = scale * run;
    var ry = scale * rise;
    return '<svg class="pitch-svg" viewBox="0 0 40 24" width="40" height="24" aria-hidden="true">' +
      '<line x1="0" y1="24" x2="' + rx + '" y2="' + (24 - ry) + '" stroke="currentColor" stroke-width="2"/>' +
      '<line x1="' + rx + '" y1="' + (24 - ry) + '" x2="40" y2="24" stroke="currentColor" stroke-width="2"/>' +
      '</svg>';
  }

  function renderPitchSelector(container) {
    container.innerHTML = pitchOptions.map(function (opt) {
      const id = 'pitch-' + opt.value.replace(':', '-');
      const isSelected = opt.value === '6:12';
      const rise = pitchSlopes[opt.value] || 6;
      return (
        '<label class="pitch-option' + (isSelected ? ' selected' : '') + '" data-pitch="' + opt.value + '">' +
        '<input type="radio" name="pitch_radio" value="' + opt.value + '" id="' + id + '"' + (isSelected ? ' checked' : '') + ' />' +
        pitchSvg(rise) +
        '<span class="pitch-label">' + opt.label + '</span>' +
        '</label>'
      );
    }).join('');
    container.querySelectorAll('.pitch-option').forEach(function (el) {
      el.addEventListener('click', function () {
        container.querySelectorAll('.pitch-option').forEach(function (o) { o.classList.remove('selected'); });
        el.classList.add('selected');
        pitchInput.value = el.dataset.pitch;
      });
    });
  }

  var pitchContainer = document.getElementById('pitch-selector');
  if (pitchContainer) renderPitchSelector(pitchContainer);

  var statusMessage = status && status.querySelector('.status-message');

  function setStatus(message, type) {
    if (statusMessage) statusMessage.textContent = message;
    status.className = 'status ' + (type || '');
    status.hidden = !message;
  }

  function escapeHtml(s) {
    if (s == null) return '';
    var div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  function fmtNum(val) {
    if (val == null || val === '') return '—';
    var n = parseFloat(val);
    if (isNaN(n)) return String(val);
    return n.toLocaleString(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  }

  function fmtSquares(val) {
    if (val == null || val === '') return '—';
    var n = parseFloat(val);
    if (isNaN(n)) return String(val);
    return n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function renderReport(data) {
    var container = document.getElementById('report-container');
    if (!container) return;
    var ar = data.area_result || {};
    var cr = data.cost_result || {};
    var costRows = cr.cost_rows || [];
    var total = cr.total != null ? '$' + Number(cr.total).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '—';
    var costRowsHtml = costRows.map(function (row) {
      return '<tr><td>' + escapeHtml(row[0]) + '</td><td>' + escapeHtml(row[1]) + '</td></tr>';
    }).join('');
    var html =
      '<div class="report-block">' +
      '<h1>RoofScope AI Analysis Report</h1>' +
      '<p><strong>Address:</strong> ' + escapeHtml(data.address) + '</p>' +
      '<p><strong>Generated:</strong> ' + escapeHtml(data.generated_at) + '</p>' +
      '<p class="report-roof-summary"><strong>Estimated roof area:</strong> ' + fmtNum(ar.actual_sq_ft) + ' sq ft (' + fmtSquares(ar.actual_squares) + ' squares). With 10% waste: ' + fmtNum(ar.waste_adjusted_sq_ft) + ' sq ft.</p>' +
      '<h2>Imagery</h2>' +
      '<div class="report-images">' +
      '<figure><img src="data:image/jpeg;base64,' + (data.original_image_b64 || '') + '" alt="Satellite image" /><figcaption>Satellite image (Mapbox)</figcaption></figure>' +
      '<figure><img src="data:image/png;base64,' + (data.overlay_image_b64 || '') + '" alt="AI building footprint overlay" /><figcaption>AI building-footprint overlay (roof proxy)</figcaption></figure>' +
      '</div>' +
      '<h2>Area calculation</h2>' +
      '<table><tr><th>Metric</th><th>Value</th></tr>' +
      '<tr><td>Ground resolution</td><td>' + escapeHtml(ar.ground_resolution_m) + ' m/px</td></tr>' +
      '<tr><td>Roof (building) pixels</td><td>' + escapeHtml(ar.roof_pixels) + '</td></tr>' +
      '<tr><td>Pitch</td><td>' + escapeHtml(ar.pitch_ratio) + '</td></tr>' +
      '<tr><td>Flat area (sq ft)</td><td>' + fmtNum(ar.flat_sq_ft) + '</td></tr>' +
      '<tr><td>Pitch-adjusted area (sq ft)</td><td>' + fmtNum(ar.actual_sq_ft) + '</td></tr>' +
      '<tr><td>Waste-adjusted area (10%) (sq ft)</td><td>' + fmtNum(ar.waste_adjusted_sq_ft) + '</td></tr>' +
      '<tr><td>Flat area (squares)</td><td>' + fmtSquares(ar.flat_squares) + '</td></tr>' +
      '<tr><td>Pitch-adjusted (squares)</td><td>' + fmtSquares(ar.actual_squares) + '</td></tr>' +
      '<tr><td>Waste-adjusted (squares)</td><td>' + fmtSquares(ar.waste_adjusted_squares) + '</td></tr>' +
      '</table>' +
      '<p><strong>Estimated roof area:</strong> ' + fmtNum(ar.actual_sq_ft) + ' sq ft (' + fmtSquares(ar.actual_squares) + ' squares). With 10% waste: ' + fmtNum(ar.waste_adjusted_sq_ft) + ' sq ft.</p>' +
      '<h2>Cost estimate</h2>' +
      '<p>Sources: RSMeans 2026 data; regional multipliers applied. For planning only.</p>' +
      '<table><tr><th>Item</th><th>Amount</th></tr>' + costRowsHtml +
      '<tr><td><strong>Total estimate</strong></td><td>' + total + '</td></tr></table>' +
      '<div class="report-disclaimer">AI estimate for planning only. On-site inspection required for final quote.</div>' +
      '<div class="report-footer">Imagery © Mapbox. Analysis performed per Mapbox TOS Section 4.2</div>' +
      '</div>';
    container.innerHTML = html;
    container.hidden = false;
    container.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (window.location.protocol === 'file:') {
      setStatus('Open http://localhost:8000 in your browser (with the server running), then try again.', 'error');
      return;
    }
    var address = document.getElementById('address').value.trim();
    var zip_code = document.getElementById('zip_code').value.trim();
    var pitch = pitchInput.value;
    var material_type = document.getElementById('material').value;
    var complexity = document.getElementById('complexity').value || '1.0';

    setStatus('Generating report… This may take 1–2 minutes.', 'loading');
    submitBtn.disabled = true;
    var reportContainer = document.getElementById('report-container');
    if (reportContainer) reportContainer.hidden = true;

    fetch('/generate-report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ address: address, zip_code: zip_code, pitch: pitch, material_type: material_type, complexity: parseFloat(complexity) || 1.0 })
    })
      .then(function (res) {
        if (res.ok) return res.json();
        return res.json().then(function (body) {
          var msg = (body && body.detail) || res.statusText || 'Request failed';
          throw new Error(msg);
        }, function () {
          throw new Error(res.statusText || 'Request failed');
        });
      })
      .then(function (data) {
        setStatus('', '');
        submitBtn.disabled = false;
        renderReport(data);
      })
      .catch(function (err) {
        setStatus(err.message || 'Request failed. Please try again.', 'error');
        submitBtn.disabled = false;
      });
  });
})();
