# Builds press/index.html from press/content.json (the content saved in Harri's "Pressisivun editori" artifact).
# Keeps the page's password lock script and the self-hosted Akt @font-face block from the current press/index.html.
# Usage: python3 tools/build_press.py            -> press/index.html (live page)
#        python3 tools/build_press.py --edit DIR -> DIR/index.html + assets: the same page with every text editable,
#                                                  for the "Pressisivu – tekstit" artifact (texts saved in its db doc press/tekstit)
# press/texts.json (from that artifact) overrides any text on the page by key (data-k); rich keys keep simple HTML.
# media[].file / kappaleet[].file / kappaleet[].mp3 are paths under /press/ filled in by Claude when files are added.
import json, re, html, os, sys, shutil
from html.parser import HTMLParser
EDIT = '--edit' in sys.argv
OUT = sys.argv[sys.argv.index('--edit') + 1] if EDIT else None
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
P = os.path.join(root, 'press', 'index.html')
old = open(P, encoding='utf-8').read()
lock = re.search(r'<script>/\* (?:press\.pallosalama\.fi|pallosalama\.fi/press) asks.*?</script>', old, re.S).group(0)
fonts = ''.join(re.findall(r"@font-face\{font-family:'Akt'[^}]*\}\n", old))
assert lock and fonts.count('@font-face') >= 3
C = json.load(open(os.path.join(root, 'press', 'content.json'), encoding='utf-8'))
T = C['tyyli']
TXJ = os.path.join(root, 'press', 'texts.json')
TX = json.load(open(TXJ, encoding='utf-8')) if os.path.exists(TXJ) else {}
RICH = ['tiedote', 'contact', 'intro']
class _San(HTMLParser):
    OK = {'p', 'br', 'b', 'strong', 'i', 'em', 'a'}
    def __init__(s):
        super().__init__(convert_charrefs=True); s.o = []
    def handle_starttag(s, t, a):
        if t == 'div': t = 'p'
        if t not in s.OK: return
        if t == 'a':
            h = dict(a).get('href') or ''
            if not re.match(r'^(https://|mailto:|tel:)', h): return
            ext = ' target="_blank" rel="noopener"' if h.startswith('https://') else ''
            s.o.append('<a href="%s"%s>' % (html.escape(h, quote=True), ext)); return
        s.o.append('<%s>' % t)
    def handle_endtag(s, t):
        if t == 'div': t = 'p'
        if t in s.OK and t != 'br': s.o.append('</%s>' % t)
    def handle_data(s, d): s.o.append(html.escape(d, quote=False))
def sanitize(h):
    x = _San(); x.feed(str(h or '')); x.close(); return ''.join(x.o)
TXS = {k: (sanitize(v) if k in RICH else str(v)) for k, v in TX.items() if isinstance(v, str)}
e = lambda s: html.escape(str(s or ''), quote=True)
def inline(s):
    s = e(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    return re.sub(r'\*(.+?)\*', r'<i>\1</i>', s)
def contact(s):
    out = []
    for line in str(s or '').split('\n'):
        x = e(line)
        x = re.sub(r'([\w.+-]+@[\w-]+\.[\w.]+)', r'<a href="mailto:\1">\1</a>', x)
        x = re.sub(r'(^|\s)@([A-Za-z0-9_.]+)', r'\1<a href="https://www.instagram.com/\2/" target="_blank" rel="noopener">@\2</a>', x)
        x = re.sub(r'^(\+?[\d ]{7,})$', lambda m: '<a href="tel:%s">%s</a>' % (re.sub(r'\s', '', m.group(1)), m.group(1)), x)
        out.append(x)
    return '<br>'.join(out)
paras = ''.join('<p>%s</p>' % inline(p.strip()).replace('\n', '<br>') for p in re.split(r'\n\s*\n', C.get('tiedote') or '') if p.strip()) \
    or '<div class="todo">[Tiedotteen teksti tulee tähän]</div>'
link = C.get('teosLinkki') or 'https://pallosalama.fi'
if not link.startswith('https://'): link = 'https://pallosalama.fi'
cardbg = 'rgba(14,13,12,%.2f)' % (T['laatikko'] / 100)
hero = ''
if T.get('heroNakyy'):
    hf = C.get('hero', {}).get('file')
    hero = ('  <img class="hero" src="%s" alt="">\n' % e(hf)) if hf else '  <div class="hero" aria-hidden="true"></div>\n'
video = ('<div class="bgw" aria-hidden="true"><video class="bgv" src="/media/background.mp4" poster="/media/background_poster.jpg" autoplay loop muted playsinline></video></div>\n'
         if T.get('video') else '')
media = [{'name': m.get('nimi', ''), 'type': m.get('tyyppi', ''), 'file': m.get('file', ''), 'thumb': m.get('thumb', ''), 'preview': m.get('preview', '')} for m in C.get('media', [])]
def fileinfo(path, fallback):
    # "JPG · 130 kt" / "PDF · 2,8 Mt" from the file in the repo; the editor's type word if the file is not there yet
    if not path: return fallback
    fp = os.path.join(root, path.lstrip('/'))
    if not os.path.exists(fp): return fallback
    ext = os.path.splitext(fp)[1].lstrip('.').upper().replace('JPEG', 'JPG')
    n = os.path.getsize(fp)
    size = ('%d kt' % max(1, round(n / 1000))) if n < 1000000 else ('%.1f Mt' % (n / 1000000)).replace('.', ',')
    return '%s · %s' % (ext, size)
for m in media: m['type'] = fileinfo(m['file'], m['type'])
TJ = os.path.join(root, 'press', 'tracks.json')
TA = json.load(open(TJ, encoding='utf-8')) if os.path.exists(TJ) else {}
TK = TA.get('kappaleet', [])
tracks = [{'n': i + 1, 'name': k.get('nimi', ''), 'file': k.get('file') or (TK[i].get('file', '') if i < len(TK) else ''),
           'mp3': k.get('mp3') or (TK[i].get('mp3', '') if i < len(TK) else ''),
           'dur': k.get('kesto') or (TK[i].get('kesto', '') if i < len(TK) else '')} for i, k in enumerate(C.get('kappaleet', []))]
intro = ''.join('<p>%s</p>' % inline(x.strip()).replace('\n', '<br>') for x in re.split(r'\n\s*\n', TA.get('johdanto') or '') if x.strip())
ALB = TA.get('albumi', {})
album_html = ('<a class="btn" href="%s" download>%s</a>' % (e(ALB['file']), e(ALB.get('label') or 'Lataa koko albumi (MP3)'))) if ALB.get('file') else ''
j = lambda o: json.dumps(o, ensure_ascii=False).replace('<', '\\u003c')
if EDIT:
    for t in tracks: t['mp3'] = ''
main = tracks[(C.get('paa') or 1) - 1] if tracks else {'name': '', 'n': 1}
page = '''<!doctype html>
<html lang="fi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<title>Pallosalama – press</title>
<link rel="icon" href="/favicon.ico"><link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<style>
/* GENERATED by tools/build_press.py from press/content.json — edit the content in the editor, not here. */
/* Akt self-hosted (same files Google Fonts serves) */
''' + fonts + ''':root{--fg:#fff7e7;--mute:#a59f92;--line:rgba(255,247,231,.14);--card:%(cardbg)s;--blur:%(blur)spx;--r:%(r)spx;--gap:%(gap)spx}
html,body{margin:0;background:#000;color:var(--fg)}
body{font-family:'Akt',system-ui,sans-serif;font-size:%(teksti)spx;line-height:1.6;padding:0 max(16px,env(safe-area-inset-right)) 0 max(16px,env(safe-area-inset-left))}
.bgw{position:fixed;top:0;left:0;right:0;height:100vh;height:100dvh;display:flex;justify-content:center;z-index:0;pointer-events:none;opacity:%(vkirk).2f}
/* same size as on pallosalama.fi: desktop = full height, 44vw wide, soft side edges; phone (<=760px) = full width, 700px tall from -50px, soft bottom */
.bgv{height:100%%;width:44vw;object-fit:cover;object-position:50%% 30%%;display:block;-webkit-mask-image:linear-gradient(to right,transparent,#000 18%%,#000 82%%,transparent);mask-image:linear-gradient(to right,transparent,#000 18%%,#000 82%%,transparent)}
@media (max-width:760px){.bgw{top:-50px;height:700px}.bgv{width:100%%;object-position:50%% 0;-webkit-mask-image:linear-gradient(to bottom,#000 78%%,transparent);mask-image:linear-gradient(to bottom,#000 78%%,transparent)}}
.wrap{position:relative;z-index:1;max-width:%(leveys)spx;margin:0 auto;padding:28px 0 64px}
.pagelabel{margin:0 0 18px;font-weight:500;font-size:15px;letter-spacing:.22em;text-align:left;color:var(--fg)}
.hero{display:block;width:100%%;aspect-ratio:100/%(hero)s;object-fit:cover;border-radius:var(--r);background:var(--card);-webkit-backdrop-filter:blur(var(--blur));backdrop-filter:blur(var(--blur));margin-bottom:var(--gap)}
.card{background:var(--card);-webkit-backdrop-filter:blur(var(--blur));backdrop-filter:blur(var(--blur));border-radius:var(--r);margin-bottom:var(--gap);padding:clamp(24px,5vw,56px)}
h1{font-weight:500;font-size:%(otsikko)spx;line-height:1.1;margin:0 0 6px}
.meta{color:var(--mute);margin:0 0 28px;font-size:%(meta)spx}
.actions{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin:0 0 36px}
.play{width:%(play)spx;height:%(play)spx;border-radius:50%%;border:0;background:var(--fg);color:#000;cursor:pointer;display:flex;align-items:center;justify-content:center;flex:none;padding:0}
.play svg{width:36%%;height:36%%}
.play:disabled{opacity:.35;cursor:default}
.btn{display:inline-flex;align-items:center;color:var(--fg);text-decoration:none;border:1px solid var(--line);border-radius:10px;padding:11px 16px;font-size:15px;margin-left:auto}
.btn:hover{border-color:var(--mute)}
.now{display:flex;flex-direction:column;min-width:0;font-size:%(soitin)spx}
.now b{font-weight:500}
.now span{color:var(--mute);font-size:.85em}
.prog{height:3px;background:var(--line);margin-top:8px;width:min(320px,60vw);border-radius:2px;overflow:hidden}
.prog i{display:block;height:100%%;width:0;background:var(--fg)}
.text{max-width:760px}
.gal{display:flex;flex-wrap:wrap;gap:14px;margin:0 0 36px}
.gal:empty{display:none}
.gal figure{margin:0;cursor:zoom-in}
.gal img{display:block;height:140px;width:auto;max-width:100%%;object-fit:contain;border-radius:calc(var(--r)*.4);background:#1a1917}
.gal figcaption{color:var(--mute);font-size:13px;margin-top:6px}
@media (max-width:760px){.gal{display:none}}
.text p{margin:0 0 1em}
.todo{border:1px dashed var(--line);border-radius:12px;color:var(--mute);padding:18px;font-size:15px}
.work{display:block;margin:36px 0 0;padding:24px 28px;border:1px solid var(--line);border-radius:calc(var(--r)*.65);color:var(--fg);text-decoration:none}
.work small{display:block;color:var(--mute);font-size:14px;text-transform:uppercase;letter-spacing:.12em;margin-bottom:4px}
.work b{font-weight:500;font-size:%(teos)spx}
.work:hover{border-color:var(--mute)}
h2{font-weight:500;font-size:%(h3)spx;margin:0 0 14px}
.contact p{margin:0;font-size:%(yhteys)spx}
.contact a{color:var(--fg)}
.list{list-style:none;margin:0;padding:0;font-size:%(lista)spx}
.list li{display:grid;grid-template-columns:36px 64px minmax(0,1fr) auto;gap:16px;align-items:center;padding:12px 0;border-top:1px solid var(--line)}
.list li:last-child{border-bottom:1px solid var(--line)}
.list .n{color:var(--mute);font-variant-numeric:tabular-nums}
.list .th{width:64px;height:48px;border-radius:6px;object-fit:cover;background:#1a1917;display:block}
.list .nm{min-width:0;overflow-wrap:anywhere}
.list .nm span:not(.nmt){display:block;color:var(--mute);font-size:.85em}
.list .dl{color:var(--fg);font-size:.92em;text-decoration:none;border:1px solid var(--line);border-radius:8px;padding:7px 12px;white-space:nowrap}
.list .dl:hover{border-color:var(--mute)}
.list .soon{color:var(--mute);font-size:.85em;white-space:nowrap}
.tracks li{grid-template-columns:36px minmax(0,1fr) auto auto auto}
.tracks li.album .nm{font-weight:500}
.tracks li.album>span:nth-child(4){width:36px}
.tracks .dur{color:var(--mute);font-variant-numeric:tabular-nums;font-size:.92em}
.intro{color:var(--mute);margin:0 0 18px;font-size:%(lista)spx}
.intro p{margin:0 0 .5em}
.tracks .tp{background:none;border:1px solid var(--line);color:var(--fg);border-radius:50%%;width:36px;height:36px;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}
.tracks .tp svg{width:12px;height:12px}
@media (max-width:560px){.list li{grid-template-columns:28px 52px minmax(0,1fr);}.list .dl,.list .soon{grid-column:3}.list .th{width:52px;height:40px}.tracks li{grid-template-columns:28px minmax(0,1fr) auto auto}.tracks .dl,.tracks .soon{grid-column:2/5;justify-self:start}}
footer{color:var(--mute);font-size:%(ala)spx;text-align:center;margin-top:36px}
.list .th.zoom{cursor:zoom-in}
.lb{position:fixed;top:0;left:0;right:0;bottom:0;z-index:50;background:rgba(0,0,0,.86);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:56px 16px 24px;box-sizing:border-box}
.lb[hidden]{display:none}
.lb img{max-width:100%%;max-height:calc(100vh - 140px);object-fit:contain;border-radius:8px;display:block}
.lb iframe{width:min(900px,100%%);height:calc(100vh - 140px);border:0;border-radius:8px;background:#000}
.lb .lbdoc{width:min(820px,100%%);max-height:calc(100vh - 140px);overflow-y:auto;-webkit-overflow-scrolling:touch;border-radius:8px;background:#fff}
.lb .lbdoc img{width:100%%;max-height:none;border-radius:0}
.lb .lbbar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;justify-content:center}
.lb .lbname{color:var(--fg);font-size:15px}
.lb a,.lb button{color:var(--fg);background:none;border:1px solid var(--line);border-radius:8px;padding:7px 14px;font:inherit;font-size:14px;text-decoration:none;cursor:pointer}
.lb .lbx{position:absolute;top:14px;right:16px;font-size:20px;line-height:1;padding:6px 12px}
</style>
''' % dict(cardbg=cardbg, blur=T['sumennus'], r=T['pyor'], gap=T['vali'], teksti=T['teksti'], sov='contain' if T.get('sov') == 'contain' else 'cover',
           vkirk=T['vkirk'] / 100, leveys=T['leveys'], hero=T['hero'], otsikko=T['otsikko'], meta=T['meta'], play=T['play'], soitin=T['soitin'],
           teos=T['teos'], h3=T['h3'], yhteys=T['yhteys'], lista=T['lista'], ala=T['ala']) + lock + '''
</head>
<body>
''' + video + '''<div class="wrap">
''' + hero + '''  <div class="card">
    <p class="pagelabel" data-k="label">PRESSISIVU</p>
    <h1 data-k="title">''' + e(C.get('otsikko')) + '''</h1>
    <p class="meta" data-k="meta">''' + e(C.get('meta')) + '''</p>
    <div class="actions">
      <button class="play" id="mainPlay" type="button" aria-label="Soita ''' + e(main['name']) + '''"><svg viewBox="0 0 24 24" aria-hidden="true"><path id="mainIcon" d="M7 4.5v15l13-7.5z" fill="currentColor"/></svg></button>
      <div class="now"><b data-k="now_name">''' + e(main['name']) + '''</b><span id="mainState" data-k="now_sub">Pallosalama · kappale ''' + str(main['n']) + '''</span><div class="prog"><i id="mainProg"></i></div></div>
    </div>
    <div class="gal" id="gal"></div>
    <div class="text" data-k="tiedote">''' + paras + '''</div>
    <a class="work" href="''' + e(link) + '''" target="_blank" rel="noopener">''' + (('<small data-k="work_small">%s</small>' % e(C['teosOts'])) if (C.get('teosOts') or TXS.get('work_small')) else '') + '<b data-k="work_text">' + e(C.get('teosTeksti')) + '''</b></a>
  </div>
  <div class="card contact">
    <h2 data-k="h_contact">Yhteystiedot</h2>
    <p data-k="contact">''' + contact(C.get('yhteys')) + '''</p>
  </div>
  <div class="card">
    <h2 data-k="h_media">Kuvat ja dokumentit</h2>
    <ul class="list" id="media"></ul>
  </div>
  <div class="card">
    <h2 data-k="h_audio">Ladattavat äänitiedostot</h2>
    ''' + (('<div class="intro" data-k="intro">%s</div>' % intro) if (intro or TXS.get('intro') or EDIT) else '') + '''
    <ul class="list tracks" id="tracks"></ul>
  </div>
  <footer data-k="footer">© Harri Kalevi Sippola 2026</footer>
</div>
<div class="lb" id="lb" hidden role="dialog" aria-modal="true" aria-label="Esikatselu"><button class="lbx" id="lbx" type="button" aria-label="Sulje">×</button><div id="lbbody"></div><div class="lbbar"><span class="lbname" id="lbname"></span><a id="lbdl" href="#" download>Lataa</a></div></div>
<audio id="player" preload="none"></audio>
<script>
var MEDIA=''' + j(media) + ''';
var TRACKS=''' + j(tracks) + ''';
var MAIN=''' + str(main['n']) + ''';
var ALBUM=''' + j({'file': ALB.get('file', ''), 'name': ALB.get('nimi') or 'Pallosalama – koko levy', 'dur': ALB.get('kesto') or '33:29', 'label': ALB.get('napin_teksti') or 'Lataa MP3'}) + ''';
var PLAY='M7 4.5v15l13-7.5z',PAUSE='M6 4.5h4.5v15H6zM13.5 4.5H18v15h-4.5z';
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
var ml=document.getElementById('media');
MEDIA.forEach(function(m,i){var li=document.createElement('li');
 li.innerHTML='<span class="n">'+(i+1)+'</span>'+(m.thumb||(m.file&&/[.](jpe?g|png|webp|gif)$/i.test(m.file))?'<img class="th'+(m.file?' zoom':'')+'" data-i="'+i+'" src="'+esc(m.thumb||m.file)+'" alt="Avaa '+esc(m.name)+'" tabindex="'+(m.file?0:-1)+'">':'<span class="th"></span>')+'<span class="nm"><span class="nmt" data-k="media_'+i+'">'+esc(m.name)+'</span><span>'+esc(m.type)+'</span></span>'+(m.file?'<a class="dl" href="'+esc(m.file)+'" download data-k="dl_label">Lataa</a>':'<span class="soon">Tulossa</span>');
 ml.appendChild(li);});
var gal=document.getElementById('gal');
MEDIA.forEach(function(m,i){if(!m.file||!/[.](jpe?g|png|webp|gif)$/i.test(m.file))return;var f=document.createElement('figure');f.setAttribute('data-i',i);f.tabIndex=0;
 f.innerHTML='<img src="'+esc(m.file)+'" alt="'+esc(m.name)+'"><figcaption data-k="media_'+i+'">'+esc(m.name)+'</figcaption>';gal.appendChild(f);});
var lb=document.getElementById('lb'),lbbody=document.getElementById('lbbody');
function openLb(i){var m=MEDIA[i];if(!m||!m.file)return;lbbody.textContent='';
 if(/[.]pdf$/i.test(m.file)&&m.preview){var sc=document.createElement('div');sc.className='lbdoc';var pim=document.createElement('img');pim.src=m.preview;pim.alt=m.name;sc.appendChild(pim);lbbody.appendChild(sc);}\n else if(/[.]pdf$/i.test(m.file)){var f=document.createElement('iframe');f.src=m.file;f.title=m.name;lbbody.appendChild(f);}
 else{var im=document.createElement('img');im.src=m.file;im.alt=m.name;lbbody.appendChild(im);}
 document.getElementById('lbname').textContent=m.name;document.getElementById('lbdl').href=m.file;lb.hidden=false;document.body.style.overflow='hidden';document.getElementById('lbx').focus();}
function closeLb(){lb.hidden=true;lbbody.textContent='';document.body.style.overflow='';}
ml.addEventListener('click',function(e){var t=e.target.closest('.th.zoom');if(t)openLb(+t.getAttribute('data-i'));});
ml.addEventListener('keydown',function(e){var t=e.target.closest('.th.zoom');if(t&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openLb(+t.getAttribute('data-i'));}});
gal.addEventListener('click',function(e){var f=e.target.closest('figure');if(f)openLb(+f.getAttribute('data-i'));});
gal.addEventListener('keydown',function(e){var f=e.target.closest('figure');if(f&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openLb(+f.getAttribute('data-i'));}});
document.getElementById('lbx').addEventListener('click',closeLb);
lb.addEventListener('click',function(e){if(e.target===lb||e.target===lbbody)closeLb();});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!lb.hidden)closeLb();});
var tl=document.getElementById('tracks'),player=document.getElementById('player'),cur=null;
TRACKS.forEach(function(t){var li=document.createElement('li');var src=t.mp3||t.file;
 li.innerHTML='<span class="n">'+t.n+'</span><span class="nm" data-k="track_'+t.n+'">'+esc(t.name)+'</span><span class="dur">'+esc(t.dur||'')+'</span>'+(src?'<button class="tp" type="button" aria-label="Soita '+esc(t.name)+'" data-n="'+t.n+'"><svg viewBox="0 0 24 24"><path d="'+PLAY+'" fill="currentColor"/></svg></button>':'<span></span>')+(t.file?'<a class="dl" href="'+esc(t.file)+'" download data-k="wav_label">Lataa WAV</a>':'<span class="soon">Tulossa</span>');
 tl.appendChild(li);});
if(ALBUM.file){var al=document.createElement('li');al.className='album';
 al.innerHTML='<span class="n"></span><span class="nm" data-k="album_name">'+esc(ALBUM.name)+'</span><span class="dur">'+esc(ALBUM.dur)+'</span><span></span><a class="dl" href="'+esc(ALBUM.file)+'" download data-k="album_label">'+esc(ALBUM.label)+'</a>';tl.insertBefore(al,tl.firstChild);}
function track(n){for(var i=0;i<TRACKS.length;i++)if(TRACKS[i].n===n)return TRACKS[i];}
function src(t){return t&&(t.mp3||t.file)}
function icons(){document.getElementById('mainIcon').setAttribute('d',(cur===MAIN&&!player.paused)?PAUSE:PLAY);
 [].slice.call(document.querySelectorAll('.tp')).forEach(function(b){b.querySelector('path').setAttribute('d',(cur===+b.getAttribute('data-n')&&!player.paused)?PAUSE:PLAY);});}
function toggle(n){var t=track(n);if(!src(t))return;
 if(cur===n){if(player.paused)player.play();else player.pause();}else{cur=n;player.src=src(t);player.play();}}
var mainBtn=document.getElementById('mainPlay');
if(!src(track(MAIN))){mainBtn.disabled=true;document.getElementById('mainState').textContent='Kappale tulossa';}
mainBtn.addEventListener('click',function(){toggle(MAIN);});
tl.addEventListener('click',function(e){var b=e.target.closest('.tp');if(b)toggle(+b.getAttribute('data-n'));});
player.addEventListener('play',icons);player.addEventListener('pause',icons);player.addEventListener('ended',icons);
player.addEventListener('timeupdate',function(){if(cur===MAIN&&player.duration)document.getElementById('mainProg').style.width=(100*player.currentTime/player.duration)+'%';});
var TXT=''' + j(TXS) + ''',RICH=''' + j(RICH) + ''';
function applyTexts(T){[].slice.call(document.querySelectorAll('[data-k]')).forEach(function(el){var k=el.getAttribute('data-k');if(!(k in T))return;
 if(RICH.indexOf(k)>=0)el.innerHTML=T[k];else el.textContent=T[k];});
 MEDIA.forEach(function(m,i){if(('media_'+i) in T)m.name=T['media_'+i];});}
applyTexts(TXT);
</script>
</body>
</html>
'''
if not EDIT:
    open(P, 'w', encoding='utf-8').write(page)
    print('press/index.html written', len(page))
else:
    # Editor copy: no lock, own copies of fonts/images/video, every [data-k] editable, texts saved to the artifact db (press/tekstit).
    pg = page.replace(lock, '')
    pg = re.sub(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>', '', pg)
    pg = pg.replace('url(/press/fonts/', 'url(fonts/').replace('"/press/media/', '"media/').replace('"/media/', '"media/')
    pg = pg.replace('<meta name="robots" content="noindex,nofollow">', '')
    pg = pg.replace('<title>Pallosalama – press</title>', '<title>Pressisivu – tekstit</title>\n<meta name="claude:search" content="Muokattava versio Pallosalaman pressisivusta. Kaikkia sivun tekstejä voi muokata suoraan klikkaamalla; muutokset tallentuvat ja Claude julkaisee ne pallosalama.fi/press-sivulle. Musta sivu, taustalla orb-video, läpikuultavat laatikot.">')
    ed = open(os.path.join(root, 'tools', 'press_edit.js'), encoding='utf-8').read()
    pg = pg.replace('</body>', '<script>\n' + ed + '\n</script>\n</body>')
    os.makedirs(os.path.join(OUT, 'fonts'), exist_ok=True); os.makedirs(os.path.join(OUT, 'media'), exist_ok=True)
    for f in os.listdir(os.path.join(root, 'press', 'fonts')):
        shutil.copy(os.path.join(root, 'press', 'fonts', f), os.path.join(OUT, 'fonts', f))
    for f in ['background.mp4', 'background_poster.jpg']:
        shutil.copy(os.path.join(root, 'media', f), os.path.join(OUT, 'media', f))
    for f in os.listdir(os.path.join(root, 'press', 'media')):
        if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            shutil.copy(os.path.join(root, 'press', 'media', f), os.path.join(OUT, 'media', f))
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(pg)
    print('editor written to', OUT, len(pg))
