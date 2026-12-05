# image-vault

Gallery gambar statis — single-file HTML, tanpa dependensi, siap GitHub Pages.

**Live:** https://sayagantenk61-dot.github.io/image-vault/

## Pakai

```bash
# 1. taruh gambar ke img/
cp foto-*.jpg img/

# 2. rebuild (thumb + index.html)
python3 build_gallery.py

# 3. push
git add -A && git commit -m "tambah gambar" && git push
```

Butuh **Pillow**. Kalau `python3` di sistem belum punya PIL, builder berhenti
dengan pesan jelas — pakai interpreter yang punya:

```bash
python3 -c "import PIL" || /home/container/jb/venv/bin/python build_gallery.py
```

`build_gallery.py` melakukan:

| Langkah | Detail |
|---|---|
| scan | `img/` — jpg/jpeg/png/webp/gif/avif/bmp |
| thumb | lebar max 720px, JPEG q82 progressive → `thumb/` |
| manifest | JSON ditanam langsung di `index.html` (tanpa fetch, aman dari CORS) |
| output | `index.html` single file |

## Ubah nama & tanggal

Edit dua baris di atas `build_gallery.py`, lalu rebuild:

```python
NAME = 'HAI YANG SHI YOU 902'
DATE = '5 Desember 2026'
```

`NAME` tampil di plat kuning paling atas + `<title>`; `DATE` tampil di badge
hitam di sebelahnya.

## Verifikasi

```bash
python3 verify.py     # exit 0 = semua lulus
```

Build dijalankan di temp dir — `index.html` repo **tidak** disentuh.
Menguji: output (nama/tanggal/manifest), escape HTML (NAME, DATE, nama file),
substitusi konstanta, struktur (JS syntax, CSS braces, tag balance), dan
regresi (idempotensi, thumb, slug, alpha, file rusak, img kosong).

## Fitur halaman

- Grid masonry responsif; kartu pertama jadi featured (span 2 kolom)
- Klik kartu → panel **turun dari atas** (bukan modal tengah), animasi `cubic-bezier(.16,1,.3,1)`
- Navigasi keyboard: `←` `→`, tutup `Esc`, klik gambar = next
- Search nama file realtime, toggle 1 kolom, tombol acak
- Counter `NN / NN` + total ukuran
- Tombol unduh file asli
- `loading="lazy"` + `decoding="async"`, preload tetangga saat lightbox dibuka

## Struktur

```
image-vault/
├── index.html          # hasil build (jangan edit manual)
├── build_gallery.py    # generator
├── img/                # gambar asli
└── thumb/              # thumbnail hasil generate
```

## Catatan

- Thumbnail selalu dibuat ulang, jadi jangan commit thumb manual — cukup jalankan builder.
- Nama file di-slug untuk nama thumb (`Foto Pantai 01.jpg` → `foto-pantai-01.jpg`).
- PNG transparan diratakan ke warna kertas `#FFF8E7`.
