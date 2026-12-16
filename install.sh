#!/bin/sh
# Installs the cadproof binary to ~/.local/bin (or $CADPROOF_BIN_DIR). Changes nothing else.
set -eu
repo=aishasalim/cadproof
dir=${CADPROOF_BIN_DIR:-$HOME/.local/bin}
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) t=aarch64-apple-darwin ;;
  Darwin-x86_64) t=x86_64-apple-darwin ;;
  Linux-x86_64) t=x86_64-unknown-linux-musl ;;
  Linux-aarch64 | Linux-arm64) t=aarch64-unknown-linux-musl ;;
  *) echo "No binary for this system. Use: cargo install --git https://github.com/$repo" >&2; exit 1 ;;
esac
f=cadproof-$t.tar.gz
url=https://github.com/$repo/releases/latest/download
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
curl -fsSLO "$url/$f"
curl -fsSLO "$url/$f.sha256"
if command -v sha256sum >/dev/null; then sha256sum -c "$f.sha256" >/dev/null; else shasum -a 256 -c "$f.sha256" >/dev/null; fi
tar xzf "$f"
mkdir -p "$dir"
install -m 755 cadproof "$dir/cadproof"
echo "Installed $dir/cadproof"
case ":$PATH:" in *":$dir:"*) ;; *) echo "$dir is not on PATH. Use the full path in the next command." ;; esac
echo "Next: claude mcp add --scope user cadproof -- $dir/cadproof mcp"
