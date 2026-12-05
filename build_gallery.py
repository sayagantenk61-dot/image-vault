#!/usr/bin/env python3
"""Scan img/ -> thumbs -> index.html (single file, no deps at runtime).

Tambah gambar: taruh file di img/, jalankan `python3 build_gallery.py`.
"""
import html, json, os, re, sys
try:
    from PIL import Image
except ImportError:
    sys.exit('butuh Pillow: jalankan dengan interpreter yang punya PIL\n'
             '  contoh: /home/container/jb/venv/bin/python build_gallery.py\n'
             '  atau  : pip install Pillow')

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG  = os.path.join(ROOT, 'img')
THUMB= os.path.join(ROOT, 'thumb')
OUT  = os.path.join(ROOT, 'index.html')
EXT  = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif', '.bmp'}
THUMB_W = 720
NAME  = 'HAI YANG SHI YOU 902'
DATE  = '5 Desember 2026'

def esc(s): return html.escape(str(s), quote=True)

def slug(s):
    s = os.path.splitext(s)[0].lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'img'

def human(n):
    return f'{n/1024:.0f} KB' if n < 1024*1024 else f'{n/1048576:.1f} MB'

def main():
    os.makedirs(THUMB, exist_ok=True)
    items = []
    for fn in sorted(os.listdir(IMG)):
        if os.path.splitext(fn)[1].lower() not in EXT:
            continue
        src = os.path.join(IMG, fn)
        try:
            im = Image.open(src)
            im.load()
        except Exception as e:
            print(f'  skip {fn}: {e}', file=sys.stderr)
            continue
        w, h = im.size
        name = slug(fn)
        tpath = os.path.join(THUMB, name + '.jpg')
        # thumbnail: max THUMB_W lebar, JPEG q82, alpha diratakan ke kertas
        t = im.convert('RGBA') if im.mode in ('RGBA', 'LA', 'P') else im.convert('RGB')
        if t.width > THUMB_W:
            t = t.resize((THUMB_W, round(t.height * THUMB_W / t.width)), Image.LANCZOS)
        if t.mode == 'RGBA':
            bg = Image.new('RGB', t.size, (255, 248, 231))
            bg.paste(t, mask=t.split()[-1])
            t = bg
        else:
            t = t.convert('RGB')
        t.save(tpath, 'JPEG', quality=82, optimize=True, progressive=True)
        items.append({
            'name': fn, 'src': f'img/{fn}', 'thumb': f'thumb/{name}.jpg',
            'w': w, 'h': h, 'size': os.path.getsize(src),
            'tsize': os.path.getsize(tpath),
        })
        print(f'  {fn:28s} {w}x{h} {human(os.path.getsize(src)):>8s} -> thumb {human(os.path.getsize(tpath))}')

    if not items:
        sys.exit(f'tidak ada gambar di {IMG}')

    total = sum(i['size'] for i in items)
    data = json.dumps(items, ensure_ascii=False, separators=(',', ':'))
    html = TEMPLATE.replace('__DATA__', data) \
                   .replace('__NAME__', esc(NAME)) \
                   .replace('__DATE__', esc(DATE)) \
                   .replace('__COUNT__', str(len(items))) \
                   .replace('__TOTAL__', human(total))
    open(OUT, 'w', encoding='utf-8').write(html)
    print(f'\nOK {len(items)} gambar -> {OUT} ({os.path.getsize(OUT):,} byte)')


TEMPLATE = r'''<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__NAME__ — __DATE__</title>
<style>
:root{--ink:#0a0a0a;--paper:#FFF8E7;--yellow:#FFD500;--orange:#FF4B00;
      --pink:#FF7EB6;--blue:#0057FF;--lime:#B4FF39}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{background:var(--paper);color:var(--ink);
  font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  padding:24px 18px 70px;line-height:1.5}
h1,h2,.btn,.tag{font-family:"Archivo Black","Arial Black",system-ui,sans-serif}
.wrap{max-width:1240px;margin:0 auto}

/* name plate */
.plate{background:var(--yellow);border:4px solid var(--ink);box-shadow:8px 8px 0 var(--ink);
  padding:13px 18px;margin-bottom:20px;transform:rotate(.6deg);
  display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;justify-content:space-between}
.plate .nm{font-size:clamp(19px,3.8vw,32px);letter-spacing:-.8px;
  text-transform:uppercase;line-height:1.05}
.plate .dt{background:var(--ink);color:var(--lime);font-size:10.5px;font-weight:800;
  letter-spacing:2px;text-transform:uppercase;padding:6px 11px;
  border:3px solid var(--ink);white-space:nowrap}

/* masthead */
.mast{background:var(--ink);color:var(--paper);border:4px solid var(--ink);
  box-shadow:10px 10px 0 var(--orange);padding:18px 22px;transform:rotate(-.7deg);
  display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end;justify-content:space-between}
.mast h1{font-size:clamp(26px,5.2vw,46px);letter-spacing:-1.5px;text-transform:uppercase;line-height:.95}
.mast h1 em{font-style:normal;color:var(--yellow)}
.mast .sub{font-size:11px;letter-spacing:2.2px;text-transform:uppercase;
  color:var(--lime);font-weight:800;margin-top:6px}
.stat{background:var(--yellow);color:var(--ink);border:3px solid var(--paper);
  padding:6px 12px;font-size:11px;font-weight:800;letter-spacing:1.2px;white-space:nowrap}

/* toolbar */
.bar{margin:26px 0 22px;display:flex;flex-wrap:wrap;gap:12px;align-items:center}
.search{flex:1 1 260px;position:relative}
.search input{width:100%;background:#fff;border:4px solid var(--ink);padding:11px 14px 11px 38px;
  font:inherit;font-size:13px;font-weight:700;box-shadow:5px 5px 0 var(--ink);outline:none}
.search input:focus{box-shadow:5px 5px 0 var(--blue);border-color:var(--blue)}
.search::before{content:"⌕";position:absolute;left:12px;top:50%;transform:translateY(-52%);
  font-size:20px;font-weight:900;pointer-events:none}
.btn{background:var(--lime);border:4px solid var(--ink);box-shadow:5px 5px 0 var(--ink);
  padding:10px 16px;font-size:11px;font-weight:900;letter-spacing:1.4px;
  text-transform:uppercase;cursor:pointer;transition:.12s}
.btn:hover{transform:translate(2px,2px);box-shadow:2px 2px 0 var(--ink);background:var(--yellow)}
.btn.on{background:var(--ink);color:var(--lime)}

/* grid */
.grid{display:grid;gap:20px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}
.grid.cols1{grid-template-columns:1fr;max-width:900px;margin:0 auto}
.card{background:#fff;border:4px solid var(--ink);box-shadow:8px 8px 0 var(--ink);
  cursor:pointer;overflow:hidden;transition:transform .14s,box-shadow .14s;
  display:flex;flex-direction:column}
.card:hover{transform:translate(-3px,-3px);box-shadow:11px 11px 0 var(--orange)}
.card:focus-visible{outline:4px solid var(--blue);outline-offset:3px}
.card.feat{grid-column:span 2}
@media(max-width:680px){.card.feat{grid-column:span 1}}
.ph{position:relative;background:var(--ink);aspect-ratio:16/10;overflow:hidden}
.card.feat .ph{aspect-ratio:16/9}
.ph img{width:100%;height:100%;object-fit:cover;display:block;
  transition:transform .35s ease,filter .2s}
.card:hover .ph img{transform:scale(1.045)}
.ph .n{position:absolute;top:8px;left:8px;background:var(--ink);color:var(--lime);
  font-size:10px;font-weight:800;letter-spacing:1.4px;padding:3px 7px;border:2px solid var(--lime)}
figcaption{display:flex;flex-direction:column;gap:3px;padding:9px 12px 11px;
  border-top:4px solid var(--ink);background:var(--paper)}
figcaption b{font-size:11.5px;letter-spacing:.4px;word-break:break-all;line-height:1.35}
figcaption span{font-size:10px;letter-spacing:1.1px;color:#5a5a5a;font-weight:700;text-transform:uppercase}
.empty{padding:50px 20px;text-align:center;border:4px dashed var(--ink);
  background:var(--pink);font-weight:800;font-size:13px;letter-spacing:1px;display:none}

/* lightbox — panel turun dari atas */
.lb{position:fixed;inset:0;z-index:60;display:none}
.lb.open{display:block}
.lb-veil{position:absolute;inset:0;background:rgba(10,10,10,.82);backdrop-filter:blur(3px)}
.lb-panel{position:absolute;left:0;right:0;top:0;margin:0 auto;max-width:1080px;
  background:var(--paper);border:4px solid var(--ink);border-top:none;
  box-shadow:0 14px 0 rgba(0,0,0,.45);
  transform:translateY(-103%);transition:transform .42s cubic-bezier(.16,1,.3,1);
  display:flex;flex-direction:column;max-height:94vh}
.lb.open .lb-panel{transform:translateY(0)}
.lb-head{display:flex;align-items:center;gap:10px;background:var(--ink);color:var(--paper);
  padding:9px 12px;flex-wrap:wrap}
.lb-head b{font-size:12px;letter-spacing:.6px;word-break:break-all;flex:1 1 160px;color:var(--lime)}
.lb-head .meta{font-size:10px;letter-spacing:1.2px;color:#bdbdbd;text-transform:uppercase}
.x{background:var(--orange);color:var(--ink);border:3px solid var(--paper);width:30px;height:30px;
  font-size:15px;font-weight:900;cursor:pointer;line-height:1;flex:none}
.x:hover{background:var(--yellow)}
.lb-body{flex:1;min-height:0;background:var(--ink);display:grid;place-items:center;padding:10px}
.lb-body img{max-width:100%;max-height:calc(94vh - 130px);object-fit:contain;display:block;
  border:3px solid var(--ink);background:#111}
.lb-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;
  padding:9px 12px;border-top:4px solid var(--ink);background:var(--yellow)}
.lb-foot .idx{font-size:12px;font-weight:900;letter-spacing:2px}
.lb-foot .btn{padding:7px 13px;font-size:10px}
.lb-foot a.btn{text-decoration:none;color:var(--ink);display:inline-block}
.foot{margin-top:52px;background:var(--ink);color:var(--paper);border:4px solid var(--ink);
  box-shadow:8px 8px 0 var(--pink);padding:13px 16px;font-size:10.5px;
  letter-spacing:1.1px;line-height:2}
.foot code{background:var(--yellow);color:var(--ink);padding:1px 5px}
</style>
</head>
<body>
<div class="wrap">
<div class="plate">
  <span class="nm">__NAME__</span>
  <span class="dt">__DATE__</span>
</div>
<header class="mast">
  <div>
    <h1>GALLERY <em>VAULT</em></h1>
    <div class="sub">// kumpulan gambar · klik kartu untuk lihat · ← → navigasi · esc tutup</div>
  </div>
  <div class="stat" id="stat">__COUNT__ GAMBAR · __TOTAL__</div>
</header>

<div class="bar">
  <div class="search"><input id="q" type="search" placeholder="cari nama gambar…" autocomplete="off"></div>
  <button class="btn on" id="vGrid">▦ GRID</button>
  <button class="btn" id="vCol">▤ 1 KOLOM</button>
  <button class="btn" id="vShuf">⤨ ACAK</button>
</div>

<main class="grid" id="grid"></main>
<div class="empty" id="empty">tidak ada gambar yang cocok</div>

<footer class="foot">
  generator: <code>build_gallery.py</code> — taruh gambar di <code>img/</code>, jalankan ulang, halaman ke-rebuild.<br>
  thumb dibuat otomatis (lebar max 720px, jpeg q82) · lightbox pakai file asli · tanpa dependensi eksternal.
</footer>
</div>

<div class="lb" id="lb" role="dialog" aria-modal="true" aria-hidden="true">
  <div class="lb-veil" data-close></div>
  <div class="lb-panel">
    <div class="lb-head">
      <b id="lbName"></b>
      <span class="meta" id="lbMeta"></span>
      <button class="x" id="lbX" aria-label="tutup">✕</button>
    </div>
    <div class="lb-body"><img id="lbImg" alt=""></div>
    <div class="lb-foot">
      <button class="btn" id="lbPrev">← PREV</button>
      <span class="idx" id="lbIdx"></span>
      <a class="btn" id="lbDl" download>↓ ASLI</a>
      <button class="btn" id="lbNext">NEXT →</button>
    </div>
  </div>
</div>

<script id="data" type="application/json">__DATA__</script>
<script>
(() => {
  const ALL = JSON.parse(document.getElementById('data').textContent);
  const $ = s => document.querySelector(s);
  const grid = $('#grid'), empty = $('#empty'), stat = $('#stat'), q = $('#q');
  let view = ALL.slice(), cur = -1;

  const kb = n => n < 1048576 ? Math.round(n/1024) + ' KB' : (n/1048576).toFixed(1) + ' MB';
  const pad = n => String(n).padStart(2, '0');

  function render() {
    grid.innerHTML = '';
    view.forEach((it, i) => {
      const f = document.createElement('figure');
      f.className = 'card' + (i === 0 && view.length > 2 ? ' feat' : '');
      f.tabIndex = 0;
      f.dataset.i = i;
      const ph = document.createElement('div');
      ph.className = 'ph';
      const num = document.createElement('span');
      num.className = 'n'; num.textContent = pad(i + 1);
      const img = document.createElement('img');
      img.src = it.thumb; img.alt = it.name;
      img.loading = 'lazy'; img.decoding = 'async';
      ph.append(num, img);
      const cap = document.createElement('figcaption');
      const nm = document.createElement('b'); nm.textContent = it.name;
      const meta = document.createElement('span');
      meta.textContent = it.w + '×' + it.h + ' · ' + kb(it.size);
      cap.append(nm, meta);
      f.append(ph, cap);
      f.addEventListener('click', () => open(i));
      f.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(i); } });
      grid.appendChild(f);
    });
    empty.style.display = view.length ? 'none' : 'block';
    const tot = view.reduce((a, b) => a + b.size, 0);
    stat.textContent = pad(view.length) + ' GAMBAR · ' + kb(tot);
  }

  /* ---------- lightbox ---------- */
  const lb = $('#lb'), lbImg = $('#lbImg'), lbName = $('#lbName'),
        lbMeta = $('#lbMeta'), lbIdx = $('#lbIdx'), lbDl = $('#lbDl');

  function open(i) {
    if (i < 0 || i >= view.length) return;
    cur = i;
    const it = view[i];
    lbImg.src = it.src;
    lbImg.alt = it.name;
    lbName.textContent = it.name;
    lbMeta.textContent = it.w + '×' + it.h + ' · ' + kb(it.size);
    lbIdx.textContent = pad(i + 1) + ' / ' + pad(view.length);
    lbDl.href = it.src; lbDl.download = it.name;
    lb.classList.add('open');
    lb.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    // preload tetangga
    [view[i + 1], view[i - 1]].forEach(n => { if (n) new Image().src = n.src; });
  }
  function close() {
    lb.classList.remove('open');
    lb.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
    cur = -1;
  }
  const step = d => { if (cur >= 0) open((cur + d + view.length) % view.length); };

  $('#lbX').onclick = close;
  document.querySelector('[data-close]').onclick = close;
  $('#lbPrev').onclick = () => step(-1);
  $('#lbNext').onclick = () => step(1);
  lbImg.onclick = () => step(1);

  addEventListener('keydown', e => {
    if (!lb.classList.contains('open')) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowRight') step(1);
    else if (e.key === 'ArrowLeft') step(-1);
  });

  /* ---------- filter / view ---------- */
  q.addEventListener('input', () => {
    const t = q.value.trim().toLowerCase();
    view = !t ? ALL.slice() : ALL.filter(x => x.name.toLowerCase().includes(t));
    render();
  });

  const setView = (on) => {
    grid.classList.toggle('cols1', on);
    $('#vGrid').classList.toggle('on', !on);
    $('#vCol').classList.toggle('on', on);
  };
  $('#vGrid').onclick = () => setView(false);
  $('#vCol').onclick = () => setView(true);
  $('#vShuf').onclick = () => {
    view = view.slice().sort(() => Math.random() - .5);
    render();
  };

  render();
})();
</script>
</body>
</html>'''

if __name__ == '__main__':
    main()
