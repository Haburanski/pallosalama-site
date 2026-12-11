// Edit layer for the "Pressisivu – tekstit" artifact (added by tools/build_press.py --edit).
// Every [data-k] text becomes editable; all texts are saved to the artifact db doc press/tekstit as {texts:{key:value}}.
// Rich keys (RICH) keep simple HTML (bold, italic, paragraphs, line breaks); the others are plain text.
(function () {
  var css = document.createElement('style');
  css.textContent =
    '.edbar{position:fixed;top:max(10px,env(safe-area-inset-top));left:50%;transform:translateX(-50%);z-index:60;display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:center;' +
    'background:rgba(20,19,17,.92);border:1px solid rgba(255,247,231,.2);border-radius:12px;padding:8px 12px;font:14px Akt,system-ui,sans-serif;color:#fff7e7;max-width:calc(100vw - 24px);box-sizing:border-box}' +
    '.edbar button{font:inherit;background:none;color:#fff7e7;border:1px solid rgba(255,247,231,.25);border-radius:8px;min-width:36px;height:34px;cursor:pointer}' +
    '.edbar button:hover{border-color:#fff7e7}.edbar .st{color:#a59f92;min-width:9em}.edbar .hint{color:#a59f92;font-size:13px}' +
    'body.editing .wrap{padding-top:72px}' +
    'body.editing [data-k]{outline:1px dashed transparent;outline-offset:3px;border-radius:2px;cursor:text}' +
    'body.editing [data-k]:hover{outline-color:rgba(255,224,158,.45)}' +
    'body.editing [data-k]:focus{outline:1px solid #ffe09e;background:rgba(255,224,158,.06)}' +
    'body.editing [data-k]:empty::before{content:"(tyhjä – kirjoita tähän)";color:rgba(255,247,231,.35)}' +
    'body.editing a{cursor:text}';
  document.head.appendChild(css);
  var bar = document.createElement('div');
  bar.className = 'edbar';
  bar.innerHTML = '<span class="st" id="edst">Ladataan…</span>' +
    '<button type="button" id="edb" title="Lihavointi (tiedote, yhteystiedot, johdanto)"><b>B</b></button>' +
    '<button type="button" id="edi" title="Kursiivi"><i>I</i></button>' +
    '<span class="hint">Klikkaa mitä tahansa tekstiä ja kirjoita. Kun valmis, kirjoita Claudelle "julkaise pressisivu".</span>';
  document.body.appendChild(bar);
  var st = document.getElementById('edst');
  function status(t) { st.textContent = t; }

  var mp = document.getElementById('mainPlay');
  if (mp) mp.disabled = true;
  // links do not navigate while editing (thumbnails still open the preview)
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a');
    if (a && !a.closest('.lb')) e.preventDefault();
  }, true);

  function els() { return [].slice.call(document.querySelectorAll('[data-k]')); }
  function rich(k) { return RICH.indexOf(k) >= 0; }
  function collect() {
    var out = {};
    els().forEach(function (el) {
      var k = el.getAttribute('data-k');
      if (k in out) return;
      out[k] = rich(k) ? el.innerHTML : el.textContent.replace(/\s+/g, ' ').trim();
    });
    return out;
  }
  var ref = null, timer = null, busy = false, again = false, ready = false;
  function save() {
    if (!ref || !ready) return;
    if (busy) { again = true; return; }
    busy = true; status('Tallennetaan…');
    ref.set({ texts: collect(), muokattu: new Date().toISOString() }).then(function () {
      busy = false; status('Tallennettu');
      if (again) { again = false; save(); }
    }, function (err) {
      busy = false; status('Tallennus epäonnistui: ' + ((err && err.message) || ''));
    });
  }
  function changed(el) {
    var k = el.getAttribute('data-k');
    // keep twins in step (an image name shows in the gallery and in the list)
    els().forEach(function (o) { if (o !== el && o.getAttribute('data-k') === k) o.textContent = el.textContent; });
    status(ref ? 'Muokattu…' : 'Ei tallennusta tässä näkymässä');
    clearTimeout(timer); timer = setTimeout(save, 800);
  }
  function enable() {
    document.body.classList.add('editing');
    els().forEach(function (el) {
      var k = el.getAttribute('data-k');
      if (rich(k)) el.contentEditable = 'true';
      else { try { el.contentEditable = 'plaintext-only'; } catch (x) {} if (el.contentEditable !== 'plaintext-only') el.contentEditable = 'true'; }
      el.spellcheck = true;
      el.addEventListener('input', function () { changed(el); });
      el.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !rich(k)) e.preventDefault(); });
      el.addEventListener('paste', function (e) {
        e.preventDefault();
        var t = (e.clipboardData || window.clipboardData).getData('text/plain');
        if (!rich(k)) t = t.replace(/\s*\n\s*/g, ' ');
        document.execCommand('insertText', false, t);
      });
    });
  }
  function cmd(c) { return function (e) { e.preventDefault(); document.execCommand(c, false, null); }; }
  document.getElementById('edb').addEventListener('mousedown', cmd('bold'));
  document.getElementById('edi').addEventListener('mousedown', cmd('italic'));

  var to = setTimeout(function () { if (!ready) { ready = true; enable(); status('Tallennus ei ole käytettävissä – muutokset eivät säily'); } }, 10000);
  var CL = window.claude && window.claude.use ? window.claude : { use: function () { return Promise.resolve(null); } };
  CL.use('db').then(function (db) {
    if (!db) { clearTimeout(to); if (!ready) { ready = true; enable(); } status('Tallennus ei ole käytettävissä – muutokset eivät säily'); return; }
    ref = db.doc('press/tekstit');
    ref.get().then(function (snap) {
      clearTimeout(to);
      if (snap.exists) {
        var d = snap.data() || {};
        if (d.texts) applyTexts(d.texts);
      }
      if (!ready) { ready = true; enable(); }
      status(snap.exists ? 'Tallennettu' : 'Ei muutoksia vielä');
    }, function (err) {
      clearTimeout(to); if (!ready) { ready = true; enable(); }
      status('Lataus epäonnistui: ' + ((err && err.message) || ''));
    });
  });
})();
