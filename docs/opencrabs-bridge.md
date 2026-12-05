# opencrabs_bridge — catatan mekanisme

Hasil reverse engineering statis + observasi runtime, 2026-12-05.
Binary: `/home/container/opencrabs_bridge` — ELF x86-64, 4,920,376 B, Rust
(stripped, simbol mangled `opencrabs_bridge` terlihat di symbol table).

## Identitas

- `OpenCrabs Rust bridge listening on http://` (string banner di binary)
- `OPENCRABS_CLIENT_VERSION=0.3.82` (env proses)
- Versi crate dari path debug: tokio, hyper/hyper-util, reqwest (blocking),
  rustls + tokio-rustls (TLS, tanpa openssl), httparse, httparse-based parser,
  base64, bytes, futures, httparse `Invalid*` error set.
- User agent internal: `OpenCrabs/` + versi.

## Konfigurasi (env, dari /proc/<pid>/environ)

| env | nilai |
|---|---|
| `BRIDGE_LISTEN` | `127.0.0.1:8088` |
| `BRIDGE_UPSTREAM` | `https://inference.opencrabs.com` |
| `OPENCRABS_API_KEY` | (REDACTED — format `ocp_…`, tidak ditulis di sini) |
| `OPENCRABS_CLIENT_VERSION` | `0.3.82` |
| `BRIDGE_LOG_FILE` | `/home/container/bridge.log` |

## Mekanisme

1. **Reverse proxy lokal OpenAI-compatible.** Listen `127.0.0.1:8088`
   (hyper server, tokio). Endpoint terlihat di log:
   - `GET /v1/models` dan `GET /api/v1/models` → dijawab dari **local cache**
     (log: `200 (local cache, 0 ms)`), tidak selalu nabrak upstream. Payload
     hard-coded di binary: model tunggal `deepseek-v4.1-flash`,
     `owned_by: opencrabs`, context 200000.
   - `POST /v1/chat/completions` → diteruskan (proxy) ke
     `https://inference.opencrabs.com`, autentikasi pakai
     `OPENCRABS_API_KEY` (string `authorization` ada di binary).
   - `GET /` → 404.
2. **Logging access.** Tiap request ditulis ke `BRIDGE_LOG_FILE`:
   `POST /v1/chat/completions -> 200 (4877 ms)` — method, path, status,
   durasi ms.
3. **Retry/internal retry budget** — string `reqwest::retry`,
   `max_retries_per_request`, `retryable` → ada retry per request di sisi
   klien HTTP.
4. **TLS** — rustls penuh (bukan native-tls): HTTP/2, ALPN, session ticket,
   ECH string tersebar (kemampuan rustls, belum tentu dipakai).
5. **Koneksi upstream bisa TCP atau Unix socket** — simbol reqwest connect
   untuk `TcpStream` dan `UnixStream` dua-duanya ada; kemungkinan upstream
   alternatif via unix socket di build ini.
6. **Streaming** — string `http1 handshake complete, spawning background
   dispatcher task` + chunked parser → mendukung SSE/chunked streaming untuk
   completion.
7. **Proxy env standar** — `NO_PROXY`, `Proxy-Authorization` didukung
   (reqwest default).

## Runtime saat ini

- PID 17, jalan sejak start container, RAM ~7.7 MB, CPU rendah.
- `ss -tlnp`: listen `127.0.0.1:8088` (fd 3).
- Log: `/home/container/bridge.log` (~45 KB) — mayoritas `POST
  /v1/chat/completions -> 200`, durasi 2.7–40 detik (durasi tinggi =
  waktu generate model, bukan latency bridge).
- Tes langsung: `curl http://127.0.0.1:8088/v1/models` → 200 JSON model list;
  `POST /v1/chat/completions` → 200 completion normal.
- Hermes (chat agent di container ini) dikonfigurasi mengarah ke bridge ini —
  semua traffic LLM session ini lewat `127.0.0.1:8088`.

## Ringkasan satu kalimat

`opencrabs_bridge` = proxy HTTP lokal (Rust, hyper+reqwest+rustls) yang
menerima request OpenAI-compatible di `127.0.0.1:8088`, menjawab `/models`
dari cache, meneruskan `/v1/chat/completions` ke `inference.opencrabs.com`
dengan API key dari env, mencatat tiap request ke `bridge.log`, dan retry
otomatis untuk request yang gagal.
