# Perintah canonical repo ini — dipakai CI/tracker, bukan cuma dokumentasi.
#
# Butuh Rust 1.99+ di PATH dan TMPDIR yang punya ruang (bukan tmpfs 100MB):
#   export PATH=/home/container/rust-1.99.1/bin:$PATH
#   export TMPDIR=/home/container/work/tmp

.PHONY: all build test clean

all: build

## build generator lalu regenerate index.html
build:
	cd imgvault && cargo build --release
	./imgvault/target/release/imgvault build --root . --out index.html

## tes unit generator (9 tes: escape JSON, scan album, thumbnail, render)
test:
	cd imgvault && cargo test

## buang artefak build (~305MB)
clean:
	rm -rf imgvault/target
