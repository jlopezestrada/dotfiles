#!/usr/bin/env bash
# Keep the entire program in a subshell. A partial download cannot start setup.
(
    set -eo pipefail
    archive=https://github.com/jlopezestrada/dotfiles/archive/refs/heads/main.zip
    config_only=false
    preview=false
    options=()
    for arg in "$@"; do
        case "$arg" in
            --config-only) config_only=true; continue ;;
            --dry-run) preview=true ;;
            --help|-h)
                echo 'Usage: bash install.sh [--dry-run] [--config-only] [install.py options]'
                exit 0 ;;
        esac
        options+=("$arg")
    done

    # In "curl ... | bash", package managers still need the terminal for prompts.
    if [[ -p /dev/stdin ]] && ( : </dev/tty ) 2>/dev/null; then
        exec </dev/tty
    fi

    has_python() {
        command -v python3 >/dev/null &&
            python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))'
    }

    if ! has_python; then
        if "$preview"; then
            echo 'Python 3.10+ is required for a detailed preview. No changes made.'
            exit 0
        fi
        if "$config_only"; then
            echo 'Install Python 3.10+ first or omit --config-only.' >&2
            exit 1
        fi
        echo 'Installing Python 3 for the dotfiles installer...'
        elevate=()
        if (( EUID != 0 )); then elevate=(sudo); fi
        if command -v brew >/dev/null; then
            brew install python
        elif command -v apt-get >/dev/null; then
            "${elevate[@]}" apt-get update
            "${elevate[@]}" apt-get install python3
        elif command -v dnf >/dev/null; then
            "${elevate[@]}" dnf install python3
        elif command -v pacman >/dev/null; then
            "${elevate[@]}" pacman -S --needed python
        fi
        if ! has_python; then
            echo 'Python 3.10+ is still unavailable. Install it and rerun this command.' >&2
            exit 1
        fi
    fi

    work=$(mktemp -d "${TMPDIR:-/tmp}/dotfiles.XXXXXXXX")
    trap 'rm -rf -- "${work:?}"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM HUP
    echo 'Downloading jlopezestrada/dotfiles from main...'
    if command -v curl >/dev/null; then
        curl -fsSL --proto '=https' --retry 2 -o "$work/main.zip" "$archive"
    else
        wget -O "$work/main.zip" "$archive"
    fi
    python3 -I -m zipfile -e "$work/main.zip" "$work"
    if ! "$config_only"; then options=(--with-tools "${options[@]}"); fi
    python3 -EsB "$work/dotfiles-main/install.py" "${options[@]}"
)
