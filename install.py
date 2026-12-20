#!/usr/bin/env python3
"""Install this checkout's dotfiles for the current user."""

import argparse
import codecs
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
HOOKS = {
    "bash": 'if command -v starship >/dev/null 2>&1; then eval "$(starship init bash)"; fi',
    "zsh": 'if command -v starship >/dev/null 2>&1; then eval "$(starship init zsh)"; fi',
    "fish": "if status is-interactive; and type -q starship\n    starship init fish | source\nend",
    "powershell": (
        "if (Get-Command starship -ErrorAction SilentlyContinue) {\n"
        "    Invoke-Expression (&starship init powershell)\n}"
    ),
}


def env_path(name, default):
    path = Path(os.environ.get(name) or default).expanduser()
    if not path.is_absolute():
        raise ValueError(f"{name} must be an absolute path: {path}")
    return path


def shell_profile(shell, home, config):
    if shell == "bash":
        if sys.platform == "darwin":
            # Terminal opens a login shell. Do not mask an existing login file.
            for name in (".bash_profile", ".bash_login", ".profile"):
                if (home / name).is_file():
                    return home / name
            return home / ".bash_profile"
        return home / ".bashrc"
    if shell == "zsh":
        return env_path("ZDOTDIR", home) / ".zshrc"
    if shell == "fish":
        return config / "fish/config.fish"
    # Ask PowerShell itself so redirected Documents folders work too.
    exe = shutil.which("pwsh") or shutil.which("powershell")
    if not exe:
        raise ValueError("PowerShell not found. Pass --profile PATH or --shell none.")
    command = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $PROFILE"
    output = subprocess.check_output([exe, "-NoProfile", "-NonInteractive", "-Command", command])
    return Path(output.decode("utf-8-sig").strip())


def read_existing(path):
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    return path.read_bytes() if path.exists() else None


def add_hook(original, shell, local_bin=False):
    # Preserve the profile byte for byte, including PowerShell BOMs and CRLF.
    data = original or b""
    encoding = "utf-8"
    if data.startswith(codecs.BOM_UTF16_LE):
        encoding = "utf-16-le"
    elif data.startswith(codecs.BOM_UTF16_BE):
        encoding = "utf-16-be"
    text = data.decode(encoding, errors="replace").lstrip("\ufeff")
    newline = "\r\n" if "\r\n" in text or (WINDOWS and "\n" not in text) else "\n"
    hook = HOOKS[shell].replace("\n", newline).encode(encoding)
    prefix = ""
    if local_bin:
        if shell == "fish":
            prefix = 'fish_add_path --global "$HOME/.local/bin"\n'
        else:
            prefix = ('case ":$PATH:" in\n    *":$HOME/.local/bin:"*) ;;\n'
                      '    *) export PATH="$HOME/.local/bin:$PATH" ;;\nesac\n')
    prefix = prefix.replace("\n", newline).encode(encoding)
    for line in text.splitlines():
        if re.search(rf"\bstarship\s+init\s+{shell}\b", line.split("#", 1)[0], re.I):
            # A config-only install can be followed by --with-tools.
            if prefix and prefix not in data:
                if hook in data:
                    return data.replace(hook, prefix + hook, 1)
                print("Existing Starship hook found. Ensure ~/.local/bin is on PATH before it.")
            return data
    if text and not text.endswith("\n"):
        data += newline.encode(encoding)
    return data + prefix + hook + newline.encode(encoding)


def plan_install(components, shell, profile, local_bin=False):
    home = Path.home()
    default = env_path("LOCALAPPDATA", home / "AppData/Local") if WINDOWS else home / ".config"
    config = env_path("XDG_CONFIG_HOME", default)
    changes = {}

    def add(path, data):
        # Normalize parent aliases, but back up a file symlink itself.
        if not path.is_absolute():
            raise ValueError(f"Expected an absolute path: {path}")
        path = path.parent.resolve() / path.name
        if path in changes:
            raise ValueError(f"Overlapping destination: {path}")
        changes[path] = data

    if "nvim" in components:
        app = Path(os.environ.get("NVIM_APPNAME") or "nvim")
        if app.anchor or ".." in app.parts or not app.parts:
            raise ValueError(f"Invalid NVIM_APPNAME: {app}")
        directory = config / app
        # Neovim reports E5422 if both startup files exist.
        add(directory / "init.vim", None)
        add(directory / "init.lua", (ROOT / "nvim/init.lua").read_bytes())
    if "tmux" in components:
        if WINDOWS:
            raise ValueError("Run the tmux installer inside Linux or WSL.")
        add(home / ".tmux.conf", (ROOT / "tmux/.tmux.conf").read_bytes())
    if "starship" in components:
        target = env_path("STARSHIP_CONFIG", home / ".config/starship.toml")
        add(target, (ROOT / "starship/starship.toml").read_bytes())
        if shell in HOOKS:
            rc = profile or shell_profile(shell, home, config)
            add(rc, add_hook(read_existing(rc), shell, local_bin))
        elif shell != "none":
            print("Unknown shell. Skipping the Starship hook. Use --shell to choose one.")

    # Validate all destinations before changing any of them.
    plan = []
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for path, data in changes.items():
        current = read_existing(path)
        if current == data and not (data is None and path.is_symlink()):
            continue
        backup = None
        if current is not None or path.is_symlink():
            backup = path.with_name(f"{path.name}.bak-{stamp}")
            if backup.exists() or backup.is_symlink():
                raise FileExistsError(backup)
        plan.append((path, data, backup))
    return plan


def apply(plan, dry_run):
    if not plan:
        print("All selected files are up to date.")
    # Undo completed file operations in reverse order if a later write fails.
    with ExitStack() as rollback:
        for path, data, backup in plan:
            if backup:
                print(f"Back up  {path} -> {backup}")
            if data is not None:
                print(f"Install  {path}")
            if dry_run:
                continue
            if data is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                    temp = Path(handle.name)
                    rollback.callback(temp.unlink, missing_ok=True)
                    handle.write(data)
                if backup and not path.is_symlink():
                    temp.chmod(path.stat().st_mode & 0o777)
            if backup:
                path.rename(backup)
                rollback.callback(backup.replace, path)
            if data is not None:
                temp.replace(path)
                if not backup:
                    rollback.callback(path.unlink, missing_ok=True)
        rollback.pop_all()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="preview without making changes")
    parser.add_argument("--only", nargs="+", choices=("nvim", "starship", "tmux"),
                        help="install just the selected components")
    parser.add_argument("--shell", choices=(*HOOKS, "none"),
                        help="override shell detection or skip profile changes with 'none'")
    parser.add_argument("--profile", type=Path, help="override the shell startup file")
    parser.add_argument("--with-tools", action="store_true",
                        help="also install missing applications and build tools")
    args = parser.parse_args()
    if args.shell == "none" and args.profile:
        parser.error("--profile cannot be combined with --shell none")
    components = args.only or (["nvim", "starship"] if WINDOWS else ["nvim", "starship", "tmux"])
    shell = args.shell or ("powershell" if WINDOWS else Path(os.getenv("SHELL", "")).name)
    profile = args.profile.expanduser().absolute() if args.profile else None
    if args.dry_run:
        print("Preview only. No changes will be made.")
    plan = plan_install(components, shell, profile)
    if args.with_tools:
        from install_tools import install_tools
        local_bin = install_tools(components, args.dry_run)
        if local_bin and ("starship" not in components or shell not in ("bash", "zsh", "fish")):
            print('Add "$HOME/.local/bin" to PATH to use the installed programs.')
            local_bin = False
        # A package manager may have created or changed a destination.
        plan = plan_install(components, shell, profile, local_bin)
    apply(plan, args.dry_run)
    if not args.dry_run:
        if not args.with_tools:
            wanted = components + (["git", "rg", "node", "make"] if "nvim" in components else [])
            missing = [app for app in wanted if not shutil.which(app)]
            if missing:
                print(f"Missing on PATH: {', '.join(missing)}. Rerun with --with-tools to install.")
        if "starship" in components and shell in HOOKS:
            print("Restart your shell and select a Nerd Font for icons.")
        if "nvim" in components:
            print("Open Neovim 0.11.7+ with internet access. Check :Lazy and :Mason for progress.")
        if "tmux" in components:
            print("To reload a running tmux server, run: tmux source-file ~/.tmux.conf")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        sys.exit(f"Installation failed: {error}")
