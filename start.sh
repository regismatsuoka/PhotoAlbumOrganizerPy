#!/data/data/com.termux/files/usr/bin/env bash

set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
venv_python="$repo_root/.venv/bin/python"

if (( $# > 1 )); then
    printf 'Uso: %s [pasta-do-album]\n' "$0" >&2
    exit 2
fi

if (( $# == 1 )); then
    export PHOTO_ALBUM_FOLDER="$1"
fi

if [[ -n "${PHOTO_ALBUM_FOLDER:-}" && ! -d "$PHOTO_ALBUM_FOLDER" ]]; then
    printf 'A pasta do álbum não está disponível: %s\n' "$PHOTO_ALBUM_FOLDER" >&2
    printf 'No Termux, execute "termux-setup-storage" se a pasta estiver no armazenamento do Android.\n' >&2
    exit 1
fi

if [[ -z "${PREFIX:-}" || "$PREFIX" != /data/data/*/files/usr ]] && ! command -v termux-info >/dev/null 2>&1; then
    printf 'Este script deve ser executado no Termux.\n' >&2
    exit 1
fi

if ! command -v pkg >/dev/null 2>&1; then
    printf 'O gerenciador de pacotes do Termux (pkg) não foi encontrado.\n' >&2
    exit 1
fi

if ! dpkg-query -W -f='${db:Status-Abbrev}' x11-repo 2>/dev/null | grep -q '^ii '; then
    printf 'Ativando o repositório X11 do Termux.\n'
    pkg install -y x11-repo
fi

required_packages=(
    python
    python-dev
    libffi-dev
    clang
    make
    pkg-config
    openssl
    ca-certificates
    libjpeg-turbo
    libpng
    freetype
    sdl2
    sdl2-image
    sdl2-mixer
    sdl2-ttf
)
missing_packages=()
for package in "${required_packages[@]}"; do
    if ! dpkg-query -W -f='${db:Status-Abbrev}' "$package" 2>/dev/null | grep -q '^ii '; then
        missing_packages+=("$package")
    fi
done

if (( ${#missing_packages[@]} > 0 )); then
    printf 'Instalando dependências do Termux: %s\n' "${missing_packages[*]}"
    pkg install -y "${missing_packages[@]}"
fi

if ! python -c 'import ssl; assert ssl.OPENSSL_VERSION' >/dev/null 2>&1; then
    printf 'O módulo SSL do Python do Termux está indisponível.\n' >&2
    printf 'Execute: pkg upgrade -y && pkg reinstall python openssl ca-certificates\n' >&2
    printf 'Depois remova o ambiente quebrado e tente novamente: rm -rf "%s"\n' \
        "$repo_root/.venv" >&2
    exit 1
fi

cd "$repo_root"

if [[ ! -x "$venv_python" ]]; then
    python -m venv .venv
    "$venv_python" -m pip install --upgrade pip setuptools wheel
    if ! "$venv_python" -m pip install --only-binary :all: -r requirements.txt 2>/dev/null; then
        printf 'Instalando com compilação de source; isso pode levar vários minutos.\n'
        "$venv_python" -m pip install -r requirements.txt
    fi
fi

if ! "$venv_python" -c \
    "import importlib.util, sys; sys.exit(0 if all(importlib.util.find_spec(name) for name in ('kivy', 'photo_album_organizer')) else 1)" \
    2>/dev/null; then
    printf 'Dependências não estão completas; tente instalar manualmente:\n' >&2
    printf '%s -m pip install kivy pillow\n' "$venv_python" >&2
    exit 1
fi

# Kivy runs in Termux through the Termux:X11 display server on PrimeOS.
export DISPLAY="${DISPLAY:-:0}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$PREFIX/tmp/runtime-$UID}"
mkdir -p "$XDG_RUNTIME_DIR"

exec "$venv_python" -m photo_album_organizer.ui.app
