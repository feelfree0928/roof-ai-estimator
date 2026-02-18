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

  function setStatus(message, type) {
    status.textContent = message;
    status.className = 'status ' + (type || '');
    status.hidden = !message;
  }

  function showDownloadLink(url) {
    var wrap = document.getElementById('download-link-wrap');
    var link = document.getElementById('download-link');
    if (wrap && link) {
      link.href = url;
      wrap.hidden = false;
    }
  }

  function hideDownloadLink() {
    var wrap = document.getElementById('download-link-wrap');
    if (wrap) wrap.hidden = true;
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (window.location.protocol === 'file:') {
      setStatus('Open http://localhost:8000 in your browser (with the server running), then try again.', 'error');
      return;
    }
    hideDownloadLink();
    var address = document.getElementById('address').value.trim();
    var zip_code = document.getElementById('zip_code').value.trim();
    var pitch = pitchInput.value;
    var material_type = document.getElementById('material').value;
    var complexity = document.getElementById('complexity').value || '1.0';

    setStatus('Generating report — the PDF will download automatically when ready (may take 1–2 min).', 'loading');
    submitBtn.disabled = true;

    var f = document.createElement('form');
    f.method = 'POST';
    f.action = '/generate-report';
    f.target = 'report-download-frame';
    f.enctype = 'application/x-www-form-urlencoded';
    f.style.display = 'none';
    function add(name, value) {
      var input = document.createElement('input');
      input.type = 'hidden';
      input.name = name;
      input.value = value;
      f.appendChild(input);
    }
    add('address', address);
    add('zip_code', zip_code);
    add('pitch', pitch);
    add('material_type', material_type);
    add('complexity', complexity);
    document.body.appendChild(f);
    f.submit();
    document.body.removeChild(f);

    setTimeout(function () {
      submitBtn.disabled = false;
      setStatus('If the download did not start, check your browser’s download bar or allow pop-ups for this site.', 'success');
    }, 2000);
  });
})();
