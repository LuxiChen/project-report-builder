#!/bin/sh
set -eu
case "$0" in */*) here=${0%/*} ;; *) here=. ;; esac
root=$(CDPATH= cd -P "$here" && pwd)
unset PYTHONPATH PYTHONHOME
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -I -B -c 'import sys, venv, ensurepip, ssl; sys.exit(not ((3,11) <= sys.version_info < (3,15)))' >/dev/null 2>&1; then
    exec "$py" -B "$root/runtime.py" "$@"
  fi
done
case "$(uname -s)" in Darwin) os=darwin;; Linux) os=linux;; *) echo 'Unsupported system' >&2; exit 1;; esac
case "$(uname -m)" in x86_64|amd64) cpu=x64;; arm64|aarch64) cpu=arm64;; *) echo 'Unsupported CPU' >&2; exit 1;; esac
platform="$os-$cpu"
digest=
while read -r app target sha url; do
  if [ "$app" = python ] && [ "$target" = "$platform" ]; then digest=$sha; break; fi
done < "$root/runtimes.lock"
[ "${#digest}" = 64 ] || exit 1
case "$url" in https://github.com/astral-sh/python-build-standalone/releases/download/*) ;; *) exit 1;; esac
base="$HOME/.project-report-builder/runtime"
dest="$base/python-$(printf '%.12s' "$digest")"
if [ ! -x "$dest/bin/python3" ]; then
  echo "Preparing private Python runtime for $platform ..."
  umask 077
  mkdir -p "$base"
  tmp=$(mktemp -d "$base/download.XXXXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  file="$tmp/python.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 --max-time 240 -o "$file" "$url"
  else
    wget --https-only -q -O "$file" "$url"
  fi
  if command -v sha256sum >/dev/null 2>&1; then actual=$(sha256sum "$file"); else actual=$(shasum -a 256 "$file"); fi
  [ "${actual%% *}" = "$digest" ] || { echo 'Python checksum mismatch' >&2; exit 1; }
  tar -xzf "$file" -C "$tmp"
  [ -x "$tmp/python/bin/python3" ] && [ ! -e "$dest" ] || exit 1
  mv "$tmp/python" "$dest"
  rm -rf -- "$tmp"
  trap - EXIT
fi
exec "$dest/bin/python3" -B "$root/runtime.py" "$@"
