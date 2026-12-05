#!/usr/bin/env python3
"""Verifikasi build_gallery.py.

    python3 verify.py        -> build di temp dir, halaman repo TIDAK disentuh

Butuh Pillow (interpreter yang sama dengan saat build). Exit 0 = semua lulus.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(HERE, 'build_gallery.py')
FAILS = []

def ck(cond, label, extra=''):
    print(('  PASS  ' if cond else '  FAIL  ') + label + (f'  [{extra}]' if extra else ''))
    if not cond: FAILS.append(label)

def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

def mkroot(patch=None):
    """Sandbox: salin builder + gambar contoh ke temp dir."""
    r = tempfile.mkdtemp(prefix='gv-')
    shutil.copy(BUILDER, os.path.join(r, 'build_gallery.py'))
    os.makedirs(os.path.join(r, 'img'))
    Image.new('RGB', (1600, 900), (200, 40, 20)).save(os.path.join(r, 'img', 'besar.jpg'))
    Image.new('RGB', (300, 700), (20, 40, 200)).save(os.path.join(r, 'img', 'kecil.png'))
    if patch:
        p = os.path.join(r, 'build_gallery.py')
        s = open(p, encoding='utf-8').read()
        for a, b in patch.items(): s = s.replace(a, b)
        open(p, 'w', encoding='utf-8').write(s)
    return r

def build(r, py=sys.executable):
    return subprocess.run([py, os.path.join(r, 'build_gallery.py')], capture_output=True, text=True)

def read(r): return open(os.path.join(r, 'index.html'), encoding='utf-8').read()

def grab(h, pat):
    m = re.search(pat, h, re.S); return m.group(1) if m else None

def manifest(r):
    h = read(r)
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', h, re.S)
    return json.loads(m.group(1)), h

def section(t): print(f'\n{"="*66}\n{t}\n{"="*66}')

# ---------------------------------------------------------------- 1. output
section('1. OUTPUT — nama, tanggal, manifest')
r = mkroot()
b = build(r)
ck(b.returncode == 0, 'build exit 0', b.stderr.strip()[:60])
h = read(r)
ck(grab(h, r'<title>(.*?)</title>') == 'HAI YANG SHI YOU 902 — 5 Desember 2026', '<title> benar')
ck(grab(h, r'<span class="nm">(.*?)</span>') == 'HAI YANG SHI YOU 902', 'plat .nm benar')
ck(grab(h, r'<span class="dt">(.*?)</span>') == '5 Desember 2026', 'plat .dt benar')
ck(h.index('class="plate"') < h.index('class="mast"'), 'plat di atas masthead')
ck(not re.findall(r'__[A-Z]+__', h), 'tidak ada placeholder sisa')
items, _ = manifest(r)
ck(len(items) == 2, 'manifest 2 item', str(len(items)))
ck(all({'name','src','thumb','w','h','size','tsize'} <= set(i) for i in items), 'field manifest lengkap')
ck(all(os.path.exists(os.path.join(r, i['thumb'])) for i in items), 'semua thumb ada')
shutil.rmtree(r, ignore_errors=True)

# ---------------------------------------------------------------- 2. escape
section('2. ESCAPE — NAME/DATE dan nama file aman dari injeksi HTML')
src = open(BUILDER, encoding='utf-8').read()
ck('html.escape(str(s), quote=True)' in src, 'esc() pakai html.escape quote=True')
ck(".replace('__NAME__', esc(NAME))" in src, 'NAME ter-escape')
ck(".replace('__DATE__', esc(DATE))" in src, 'DATE ter-escape')
ck('nm.textContent = it.name' in src, 'nama file via textContent')
ck('f.innerHTML' not in src, 'tidak ada innerHTML di builder')
r = mkroot({'NAME  = \'HAI YANG SHI YOU 902\'': "NAME  = 'A & B <script>x</script>'",
            'DATE  = \'5 Desember 2026\'':   'DATE  = \'" onload="alert(1)" \''})
build(r); h = read(r)
ck(h.count('<script') == 2, 'script count tetap 2', str(h.count('<script')))
ck('&lt;script&gt;' in h, '<script> di nama ter-escape')
ck('onload="alert' not in h, 'tidak ada atribut event nyasar')
ck('&quot;' in grab(h, r'<span class="dt">(.*?)</span>'), 'quote di DATE ter-escape')
shutil.rmtree(r, ignore_errors=True)

# ---------------------------------------------------------------- 3. substitusi
section('3. SUBSTITUSI — ganti NAME/DATE, output ikut berubah')
r = mkroot({'NAME  = \'HAI YANG SHI YOU 902\'': 'NAME  = \'UJI 002\'',
            'DATE  = \'5 Desember 2026\'': 'DATE  = \'1 Januari 2030\''})
build(r); h = read(r)
ck(grab(h, r'<title>(.*?)</title>') == 'UJI 002 — 1 Januari 2030', '<title> ikut berubah')
ck('HAI YANG SHI YOU 902' not in h, 'nama lama tidak nyangkut')
shutil.rmtree(r, ignore_errors=True)

# ---------------------------------------------------------------- 4. struktur
section('4. STRUKTUR — halaman repo hasil build')
h = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
js = re.search(r'<script>(.*?)</script>', h, re.S).group(1)
tmp = tempfile.mkdtemp(prefix='gv-js-')
open(os.path.join(tmp, 'a.js'), 'w').write(js)
node = next((p for p in ('/home/container/nodejs/bin/node', 'node') if
             os.path.exists(p) or __import__('shutil').which(p)), None)
if node:
    c = subprocess.run([node, '--check', os.path.join(tmp, 'a.js')], capture_output=True, text=True)
    ck(c.returncode == 0, 'node --check exit 0', c.stderr.strip()[:80])
else:
    ck(True, 'node tidak ada — cek JS dilewati')
shutil.rmtree(tmp, ignore_errors=True)
css = re.search(r'<style>(.*?)</style>', h, re.S).group(1)
ck(css.count('{') == css.count('}'), 'CSS braces seimbang', f"{css.count('{')}/{css.count('}')}")
for t in ('div', 'span', 'script', 'header', 'main'):
    o = len(re.findall(rf'<{t}[\s>]', h)); cl = len(re.findall(rf'</{t}>', h))
    ck(o == cl, f'tag <{t}> seimbang', f'{o}/{cl}')

# ---------------------------------------------------------------- 5. regresi
section('5. REGRESI — perilaku lain tidak ikut rusak')
r = mkroot()
b1 = build(r); s1 = sha(os.path.join(r, 'index.html')); build(r)
ck(b1.returncode == 0, 'build 2x exit 0')
ck(s1 == sha(os.path.join(r, 'index.html')), 'idempoten: hash identik', s1[:16])
items, _ = manifest(r)
big = [i for i in items if i['name'] == 'besar.jpg'][0]
t = Image.open(os.path.join(r, big['thumb'])); t.load()
ck(t.width == 720 and t.format == 'JPEG', 'thumb 720px JPEG', f'{t.width}px {t.format}')
ck((big['w'], big['h']) == (1600, 900), 'dimensi asli tercatat')
nogil = next((p for p in ('/usr/local/bin/python3', '/usr/bin/python3')
               if os.path.exists(p) and 'PIL' in subprocess.run(
                   [p, '-c', 'import PIL'], capture_output=True, text=True).stderr), None)
if nogil:
    g = build(r, nogil)
    ck(g.returncode != 0 and 'butuh Pillow' in g.stderr, 'guard Pillow hilang jalan')
else:
    ck(True, 'tidak ada interpreter tanpa Pillow — cek guard dilewati')
r = mkroot()
for n in ('Foto Pantai 01.png', 'ÄÖÜ Ünïcode.jpg', 'a  b   c.png', '!!!.jpg'):
    Image.new('RGB', (50, 50), (1, 2, 3)).save(os.path.join(r, 'img', n))
build(r); items, _ = manifest(r)
slugs = [os.path.basename(i['thumb']) for i in items]
ck(len(items) == 6 and len(slugs) == len(set(slugs)), 'scan + slug unik', str(len(items)))
ck(all(re.fullmatch(r'[a-z0-9\-]+\.jpg', s) for s in slugs), 'slug aman a-z0-9-')
r = mkroot()
Image.new('RGBA', (400, 400), (0, 0, 0, 0)).save(os.path.join(r, 'img', 't.png'))
build(r); items, _ = manifest(r)
t = Image.open(os.path.join(r, [i for i in items if i['name'] == 't.png'][0]['thumb'])).convert('RGB')
px = t.getpixel((t.width // 2, t.height // 2))
ck(all(abs(a - b) <= 3 for a, b in zip(px, (255, 248, 231))), 'alpha -> kertas #FFF8E7', str(px))
r = mkroot()
open(os.path.join(r, 'img', 'rusak.jpg'), 'wb').write(b'\xff\xd8\xff\xe0 bukan jpeg')
open(os.path.join(r, 'img', 'c.txt'), 'w').write('x')
b = build(r); items, _ = manifest(r)
ck(b.returncode == 0 and 'rusak.jpg' in b.stderr and len(items) == 2, 'file rusak di-skip + dilaporkan')
r = tempfile.mkdtemp(prefix='gv-')
shutil.copy(BUILDER, os.path.join(r, 'build_gallery.py')); os.makedirs(os.path.join(r, 'img'))
b = build(r)
ck(b.returncode != 0 and 'tidak ada gambar' in b.stderr, 'img kosong -> exit != 0 + pesan')
ck(not os.path.exists(os.path.join(r, 'index.html')), 'img kosong -> tanpa index.html')
shutil.rmtree(r, ignore_errors=True)

print(f'\n{"="*66}\nHASIL: {"SEMUA LULUS" if not FAILS else "GAGAL: " + str(FAILS)}\n{"="*66}')
sys.exit(1 if FAILS else 0)
