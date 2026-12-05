//! imgvault — generator album gambar statis.
//!
//! Scan `albums/<slug>/` -> thumbnail JPEG -> `index.html` satu file,
//! siap GitHub Pages. Tanpa dependensi runtime di halaman.
//!
//! ```text
//! imgvault build [--root DIR] [--out FILE] [--thumb-max N] [--quality N]
//! ```

use std::env;
use std::fs::{self, File};
use std::io::BufWriter;
use std::path::{Path, PathBuf};
use std::process;

mod sha;

use image::codecs::jpeg::JpegEncoder;
use image::imageops::FilterType;
use image::{DynamicImage, Rgb, RgbImage};

/// Warna kertas tempat alpha diratakan (sama dengan --paper di CSS).
const PAPER: [u8; 3] = [255, 248, 231];
const IMAGE_EXTS: [&str; 3] = ["jpg", "jpeg", "png"];

#[derive(Debug)]
struct Photo {
    name: String,
    src: String,
    thumb: String,
    w: u32,
    h: u32,
    size: u64,
    tsize: u64,
}

#[derive(Debug)]
struct Album {
    slug: String,
    name: String,
    photos: Vec<Photo>,
}

// ---------------------------------------------------------------- util

fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            // JSON ini ditanam di dalam <script>: '<' mentah bisa menutup tag
            // lebih awal (</script>) dan memotong manifest. Escape ke \u.
            '<' => out.push_str("\\u003c"),
            '>' => out.push_str("\\u003e"),
            '&' => out.push_str("\\u0026"),
            '\u{2028}' => out.push_str("\\u2028"),
            '\u{2029}' => out.push_str("\\u2029"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn percent_encode(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for b in s.bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' | b'/' => {
                out.push(b as char)
            }
            _ => out.push_str(&format!("%{:02X}", b)),
        }
    }
    out
}

fn human(b: u64) -> String {
    if b < 1024 {
        format!("{} B", b)
    } else if b < 1024 * 1024 {
        format!("{:.1} KB", b as f64 / 1024.0)
    } else {
        format!("{:.1} MB", b as f64 / (1024.0 * 1024.0))
    }
}

fn prettify(slug: &str) -> String {
    slug.replace(['-', '_'], " ").to_uppercase()
}

fn read_sorted(dir: &Path) -> std::io::Result<Vec<PathBuf>> {
    let mut v: Vec<PathBuf> = fs::read_dir(dir)?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .collect();
    v.sort();
    Ok(v)
}

fn image_ext(p: &Path) -> Option<String> {
    let ext = p.extension()?.to_str()?.to_lowercase();
    IMAGE_EXTS.contains(&ext.as_str()).then_some(ext)
}

/// Ratakan alpha ke warna kertas (JPEG tidak punya alpha).
fn flatten(img: &DynamicImage) -> DynamicImage {
    let rgba = img.to_rgba8();
    let (w, h) = (rgba.width(), rgba.height());
    let mut out = RgbImage::new(w, h);
    for (x, y, p) in rgba.enumerate_pixels() {
        let a = p[3] as u32;
        let mix = |c: u8, bg: u8| -> u8 { ((c as u32 * a + bg as u32 * (255 - a)) / 255) as u8 };
        out.put_pixel(
            x,
            y,
            Rgb([
                mix(p[0], PAPER[0]),
                mix(p[1], PAPER[1]),
                mix(p[2], PAPER[2]),
            ]),
        );
    }
    DynamicImage::ImageRgb8(out)
}

fn save_jpeg(img: &DynamicImage, path: &Path, quality: u8) -> Result<(), String> {
    let file = File::create(path).map_err(|e| format!("{}: {}", path.display(), e))?;
    let enc = JpegEncoder::new_with_quality(BufWriter::new(file), quality);
    img.write_with_encoder(enc)
        .map_err(|e| format!("{}: {}", path.display(), e))
}

// ---------------------------------------------------------------- scan

fn scan_albums(root: &Path, thumb_max: u32, quality: u8) -> Result<Vec<Album>, String> {
    let albums_dir = root.join("albums");
    if !albums_dir.is_dir() {
        return Err(format!("tidak ada folder albums/ di {}", root.display()));
    }
    let mut dirs = read_sorted(&albums_dir).map_err(|e| e.to_string())?;
    dirs.retain(|p| p.is_dir());
    if dirs.is_empty() {
        return Err("albums/ kosong — tidak ada album".into());
    }

    let mut albums = Vec::new();
    for dir in dirs {
        let slug = dir
            .file_name()
            .unwrap()
            .to_string_lossy()
            .to_string();
        let name = fs::read_to_string(dir.join("name.txt"))
            .ok()
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| prettify(&slug));

        let thumbs_dir = root.join("thumbs").join(&slug);
        fs::create_dir_all(&thumbs_dir).map_err(|e| e.to_string())?;

        let mut photos = Vec::new();
        for f in read_sorted(&dir).map_err(|e| e.to_string())? {
            if !f.is_file() {
                continue;
            }
            let fname = f
                .file_name()
                .unwrap()
                .to_string_lossy()
                .to_string();
            let ext = match image_ext(&f) {
                Some(e) => e,
                None => continue, // bukan gambar yang didukung -> abaikan
            };
            let stem = f
                .file_stem()
                .unwrap()
                .to_string_lossy()
                .to_string();

            let img = match image::open(&f) {
                Ok(i) => i,
                Err(e) => {
                    eprintln!("  lewati {} ({e})", fname);
                    continue;
                }
            };
            let (w, h) = (img.width(), img.height());
            if w == 0 || h == 0 {
                eprintln!("  lewati {} (dimensi 0)", fname);
                continue;
            }
            let flat = flatten(&img);

            let thumb_path = thumbs_dir.join(format!("{}.jpg", stem));
            if w > thumb_max {
                let nh = ((thumb_max as f64) * (h as f64 / w as f64)).round() as u32;
                let small = flat.resize_exact(thumb_max, nh.max(1), FilterType::Lanczos3);
                save_jpeg(&small, &thumb_path, quality)?;
            } else {
                save_jpeg(&flat, &thumb_path, quality)?;
            }
            let tsize = fs::metadata(&thumb_path).map_err(|e| e.to_string())?.len();
            let size = fs::metadata(&f).map_err(|e| e.to_string())?.len();

            photos.push(Photo {
                name: fname,
                src: percent_encode(&format!("albums/{}/{}.{}", slug, stem, ext)),
                thumb: percent_encode(&format!("thumbs/{}/{}.jpg", slug, stem)),
                w,
                h,
                size,
                tsize,
            });
        }
        if photos.is_empty() {
            return Err(format!("album '{}' kosong — tidak ada gambar valid", slug));
        }
        println!("  {} -> {} foto", name, photos.len());
        albums.push(Album { slug, name, photos });
    }
    Ok(albums)
}

// ---------------------------------------------------------------- json

fn json_photo(p: &Photo) -> String {
    format!(
        "{{\"name\":{},\"src\":{},\"thumb\":{},\"w\":{},\"h\":{},\"size\":{},\"tsize\":{}}}",
        json_escape(&p.name),
        json_escape(&p.src),
        json_escape(&p.thumb),
        p.w,
        p.h,
        p.size,
        p.tsize
    )
}

fn json_albums(albums: &[Album]) -> String {
    let mut s = String::from("[");
    for (i, a) in albums.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push_str(&format!(
            "{{\"name\":{},\"slug\":{},\"photos\":[",
            json_escape(&a.name),
            json_escape(&a.slug)
        ));
        for (j, p) in a.photos.iter().enumerate() {
            if j > 0 {
                s.push(',');
            }
            s.push_str(&json_photo(p));
        }
        s.push_str("]}");
    }
    s.push(']');
    s
}

// ---------------------------------------------------------------- template

const TEMPLATE: &str = include_str!("template.html");

/// Password gate: hash dikirim ke HTML, plaintext tidak pernah.
/// Sumber: env IMGVAULT_PASSWORD, atau file `<root>/.imgvault-pass`
/// (gitignored) — supaya password tidak ikut ter-commit ke repo publik.
fn album_password(root: &Path) -> Result<String, String> {
    if let Ok(p) = env::var("IMGVAULT_PASSWORD") {
        let p = p.trim().to_string();
        if !p.is_empty() {
            return Ok(p);
        }
    }
    let f = root.join(".imgvault-pass");
    match fs::read_to_string(&f) {
        Ok(s) => {
            let p = s.trim().to_string();
            if p.is_empty() {
                Err(format!("{}: kosong", f.display()))
            } else {
                Ok(p)
            }
        }
        Err(_) => Err(
            "password belum diset: buat .imgvault-pass di root atau set IMGVAULT_PASSWORD"
                .to_string(),
        ),
    }
}

fn render(
    albums: &[Album],
    out: &Path,
    count_album: usize,
    count_photo: usize,
    total: u64,
) -> Result<(), String> {
    let root = out.parent().unwrap_or_else(|| Path::new("."));
    let passhash = sha::hex(&album_password(root)?);
    let html = TEMPLATE
        .replace("__DATA__", &json_albums(albums))
        .replace("__PASSHASH__", &passhash)
        .replace("__COUNT_ALBUM__", &count_album.to_string())
        .replace("__COUNT_PHOTO__", &count_photo.to_string())
        .replace("__TOTAL__", &human(total));
    fs::write(out, html).map_err(|e| format!("{}: {}", out.display(), e))
}

// ---------------------------------------------------------------- cli

fn usage() -> ! {
    eprintln!(
        "imgvault — generator album gambar statis\n\n\
         PAKAI\n  imgvault build [--root DIR] [--out FILE] [--thumb-max N] [--quality N]\n\n\
         OPSI\n  --root DIR    akar repo (berisi albums/)          [default: .]\n  \
         --out FILE    output html                         [default: index.html]\n  \
         --thumb-max N lebar maksimum thumbnail            [default: 720]\n  \
         --quality N   kualitas JPEG thumbnail (1-100)     [default: 82]\n\n\
         STRUKTUR\n  albums/<slug>/name.txt   nama album (opsional, default: slug)\n  \
         albums/<slug>/*.jpg|png  foto album"
    );
    process::exit(2)
}

fn arg_value(args: &[String], key: &str) -> Option<String> {
    args.iter()
        .position(|a| a == key)
        .and_then(|i| args.get(i + 1))
        .cloned()
}

fn cmd_build(args: &[String]) {
    let root = PathBuf::from(arg_value(args, "--root").unwrap_or_else(|| ".".into()));
    let out = root.join(arg_value(args, "--out").unwrap_or_else(|| "index.html".into()));
    let thumb_max: u32 = arg_value(args, "--thumb-max")
        .and_then(|v| v.parse().ok())
        .unwrap_or(720);
    let quality: u8 = arg_value(args, "--quality")
        .and_then(|v| v.parse().ok())
        .filter(|&q| (1..=100).contains(&q))
        .unwrap_or(82);

    let t0 = std::time::Instant::now();
    let albums = match scan_albums(&root, thumb_max, quality) {
        Ok(a) => a,
        Err(e) => {
            eprintln!("galat: {e}");
            process::exit(1);
        }
    };
    let count_photo: usize = albums.iter().map(|a| a.photos.len()).sum();
    let total: u64 = albums
        .iter()
        .flat_map(|a| a.photos.iter())
        .map(|p| p.size)
        .sum();

    if let Err(e) = render(&albums, &out, albums.len(), count_photo, total) {
        eprintln!("galat: {e}");
        process::exit(1);
    }
    let meta = fs::metadata(&out).map(|m| m.len()).unwrap_or(0);
    let dt = t0.elapsed().as_secs_f64();
    println!(
        "\nOK {} album / {} foto -> {} ({}, {:.2}s)",
        albums.len(),
        count_photo,
        out.display(),
        human(meta),
        dt
    );
}

fn main() {
    let args: Vec<String> = env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("build") => cmd_build(&args[2..]),
        Some("--help") | Some("-h") | Some("help") | None => usage(),
        Some(other) => {
            eprintln!("perintah tidak dikenal: {other}");
            usage();
        }
    }
}

// ---------------------------------------------------------------- test

#[cfg(test)]
mod tests {
    use super::*;
    use image::ImageFormat;
    use std::path::PathBuf;

    fn fixture(name: &str, w: u32, h: u32, alpha: bool) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "imgvault-test-{}-{}",
            std::process::id(),
            name
        ));
        fs::create_dir_all(&dir).unwrap();
        let img: DynamicImage = if alpha {
            DynamicImage::ImageRgba8({
                let mut im = image::RgbaImage::new(w, h);
                for p in im.pixels_mut() {
                    p.0 = [0, 0, 0, 0]; // transparan penuh
                }
                im
            })
        } else {
            DynamicImage::ImageRgb8(RgbImage::new(w, h))
        };
        let path = dir.join(name);
        img.save_with_format(&path, ImageFormat::Png).unwrap();
        path
    }

    #[test]
    fn json_escape_dasar() {
        assert_eq!(json_escape("a\"b\\c\nd"), "\"a\\\"b\\\\c\\nd\"");
        assert_eq!(json_escape("\t"), "\"\\t\"");
        assert_eq!(json_escape("\u{1}"), "\"\\u0001\"");
        assert_eq!(json_escape("über ✓"), "\"über ✓\"");
    }

    /// JSON ditanam di dalam <script>: '<' mentah memotong tag lebih awal.
    #[test]
    fn json_tidak_menutup_script() {
        let j = json_escape("</script><img onerror=x>");
        assert!(!j.contains('<'), "tidak boleh ada '<' mentah: {j}");
        assert!(!j.contains('>'), "tidak boleh ada '>' mentah: {j}");
        assert_eq!(j, "\"\\u003c/script\\u003e\\u003cimg onerror=x\\u003e\"");
        // tetap JSON valid setelah di-decode
        let back: String = serde_json::from_str(&j).unwrap();
        assert_eq!(back, "</script><img onerror=x>");
        // ampersand & separator baris unicode
        assert_eq!(json_escape("a&b"), "\"a\\u0026b\"");
        assert_eq!(json_escape("\u{2028}"), "\"\\u2028\"");
    }

    #[test]
    fn encode_persen() {
        assert_eq!(percent_encode("a b/c.png"), "a%20b/c.png");
        assert_eq!(percent_encode("cover-1.jpg"), "cover-1.jpg");
        assert_eq!(percent_encode("✓.png"), "%E2%9C%93.png");
    }

    #[test]
    fn human_format() {
        assert_eq!(human(999), "999 B");
        assert_eq!(human(1024), "1.0 KB");
        assert_eq!(human(1536), "1.5 KB");
        assert_eq!(human(1_048_576), "1.0 MB");
    }

    #[test]
    fn prettify_slug() {
        assert_eq!(prettify("hai-yang"), "HAI YANG");
    }

    #[test]
    fn scan_album_dan_thumb() {
        let root = std::env::temp_dir().join(format!("imgvault-scan-{}", std::process::id()));
        let album = root.join("albums").join("uji-album");
        fs::create_dir_all(&album).unwrap();
        fs::write(album.join("name.txt"), "UJI ALBUM 01").unwrap();
        fs::copy(fixture("besar.png", 1600, 900, false), album.join("besar.png")).unwrap();
        fs::copy(fixture("transparan.png", 400, 400, true), album.join("transparan.png")).unwrap();
        fs::write(album.join("catatan.txt"), "bukan gambar").unwrap();

        let albums = scan_albums(&root, 720, 82).unwrap();
        assert_eq!(albums.len(), 1);
        let a = &albums[0];
        assert_eq!(a.name, "UJI ALBUM 01", "name.txt menang atas slug");
        assert_eq!(a.photos.len(), 2, "txt diabaikan");
        assert_eq!(
            (a.photos[0].w, a.photos[0].h),
            (1600, 900),
            "dimensi asli tercatat"
        );
        let t = a
            .photos
            .iter()
            .find(|p| p.name == "besar.png")
            .expect("thumb besar");
        assert_eq!((t.w, t.h), (1600, 900), "dimensi foto = asli");
        assert!(
            root.join("thumbs").join("uji-album").join("besar.jpg").exists(),
            "file thumb dibuat"
        );
        let thumb_img = image::open(root.join("thumbs").join("uji-album").join("besar.jpg")).unwrap();
        assert_eq!(thumb_img.width(), 720, "thumb diskalakan ke 720");

        // transparan -> ratakan ke kertas
        let tp = root
            .join("thumbs")
            .join("uji-album")
            .join("transparan.jpg");
        let ti = image::open(&tp).unwrap().to_rgb8();
        let px = ti.get_pixel(ti.width() / 2, ti.height() / 2);
        assert!(
            px[0].abs_diff(PAPER[0]) <= 3
                && px[1].abs_diff(PAPER[1]) <= 3
                && px[2].abs_diff(PAPER[2]) <= 3,
            "alpha diratakan ke kertas {:?}",
            px.0
        );

        // JSON valid
        let j = json_albums(&albums);
        let parsed: serde_json::Value = serde_json::from_str(&j).expect("JSON valid");
        assert_eq!(parsed[0]["name"], "UJI ALBUM 01");
        assert_eq!(parsed[0]["photos"].as_array().unwrap().len(), 2);

        fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn album_tanpa_foto_ditolak() {
        let root = std::env::temp_dir().join(format!("imgvault-empty-{}", std::process::id()));
        let album = root.join("albums").join("kosong");
        fs::create_dir_all(&album).unwrap();
        let err = scan_albums(&root, 720, 82).unwrap_err();
        assert!(err.contains("kosong"), "pesan jelas: {err}");
        fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn albums_hilang_ditolak() {
        let root = std::env::temp_dir().join(format!("imgvault-none-{}", std::process::id()));
        fs::create_dir_all(&root).unwrap();
        let err = scan_albums(&root, 720, 82).unwrap_err();
        assert!(err.contains("tidak ada folder albums"), "pesan jelas: {err}");
        fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn render_menulis_html() {
        let root = std::env::temp_dir().join(format!("imgvault-rend-{}", std::process::id()));
        let album = root.join("albums").join("satu");
        fs::create_dir_all(&album).unwrap();
        fs::copy(fixture("satu.png", 100, 80, false), album.join("satu.png")).unwrap();
        fs::write(root.join(".imgvault-pass"), "rahasia-test\n").unwrap();
        let albums = scan_albums(&root, 720, 82).unwrap();
        let out = root.join("index.html");
        render(&albums, &out, albums.len(), 1, 1234).unwrap();
        let h = fs::read_to_string(&out).unwrap();
        assert!(h.contains("<!doctype html>"));
        assert!(!h.contains("__DATA__"), "placeholder habis");
        assert!(!h.contains("__PASSHASH__"), "passhash terisi");
        assert!(h.contains("satu.png"), "manifest terbenam");
        assert!(!h.contains("rahasia-test"), "plaintext password bocor ke html");
        assert!(h.contains(&sha::hex("rahasia-test")), "hash sha256 terbenam");
        fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn password_hilang_ditolak() {
        let root = std::env::temp_dir().join(format!("imgvault-nopass-{}", std::process::id()));
        fs::create_dir_all(&root).unwrap();
        let err = album_password(&root).unwrap_err();
        assert!(err.contains(".imgvault-pass"), "pesan menunjuk sumber: {err}");
        fs::remove_dir_all(&root).unwrap();
    }
}
