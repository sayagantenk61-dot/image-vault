# image-vault

Album gambar statis — generator **Rust**, output satu file HTML tanpa dependensi.
Siap GitHub Pages.

**Live:** https://sayagantenk61-dot.github.io/image-vault/

## Struktur

```
albums/<slug>/name.txt      nama album (opsional, default: slug di-uppercase)
albums/<slug>/*.jpg|*.png   isi album
thumbs/<slug>/*.jpg         thumbnail, dibuat otomatis
imgvault/                   generator (Rust)
index.html                  hasil build
```

## Pakai

```bash
# taruh foto ke album
mkdir -p "albums/album-baru"
cp foto-*.jpg "albums/album-baru/"
printf 'ALBUM BARU 01\n' > "albums/album-baru/name.txt"

# build
cd imgvault && cargo build --release && cd ..
./imgvault/target/release/imgvault build --root . --out index.html

# publish
git add -A && git commit -m "album baru" && git push
```

Opsi build:

| flag | default | arti |
|---|---|---|
| `--root DIR` | `.` | akar repo (berisi `albums/`) |
| `--out FILE` | `index.html` | output |
| `--thumb-max N` | `720` | lebar maksimum thumbnail |
| `--quality N` | `82` | kualitas JPEG thumbnail |

## Verifikasi

```bash
make test      # = cd imgvault && cargo test
```

9 tes: escape JSON (termasuk `</script>` tidak boleh memotong manifest),
percent-encode, format byte, scan album + thumbnail, alpha diratakan ke warna
kertas, album kosong ditolak, `albums/` hilang ditolak, render menghasilkan HTML.

`make build` = build generator + regenerate `index.html`.

## Halaman

- **kolom** — kartu album (strip 3 thumbnail + jumlah foto). Klik → buka.
- **daftar** — baris album, **urutan diacak tiap load** (Fisher-Yates di
  browser); tombol `acak daftar` mengocok ulang.
- **panel** — turun dari atas berisi grid foto album. Klik foto → tampilan
  besar + navigasi `←`/`→`, `ESC` mundur satu langkah.

Semua teks album dipasang lewat `textContent` (bukan `innerHTML`), jadi nama
berisi `<`, `&`, atau kutip tetap aman.

## Catatan

- Thumbnail di-cache di `thumbs/`; hapus folder itu kalau ganti `--thumb-max`.
- Alpha PNG diratakan ke `#FFF8E7` (warna kertas) karena JPEG tanpa alpha.
- Format yang didukung: JPEG dan PNG (fitur crate `image` sengaja dibatasi
  ke dua itu — tanpa codec C, tanpa `libwebp`).
