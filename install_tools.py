"""Optional application installation for install.py --with-tools."""

import gzip
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

WINDOWS = os.name == "nt"


def linux_release(tool, dry_run):
    """Use upstream builds where distribution packages are missing or too old."""
    local = Path.home() / ".local"
    link = local / "bin" / tool
    if link.is_file() and os.access(link, os.X_OK):
        return
    if link.exists() or link.is_symlink():
        raise FileExistsError(f"Will not overwrite {link}")
    arch = platform.machine()
    if arch not in ("x86_64", "aarch64"):
        raise ValueError(f"Install {tool} manually on {arch}, then rerun.")
    arm = arch == "aarch64"
    repo, name = {
        "nvim": ("neovim/neovim", f"nvim-linux-{'arm64' if arm else 'x86_64'}.tar.gz"),
        "starship": ("starship/starship", f"starship-{arch}-unknown-linux-musl.tar.gz"),
        "tree-sitter": ("tree-sitter/tree-sitter", f"tree-sitter-linux-{'arm64' if arm else 'x64'}.gz"),
    }[tool]
    print(f"Install  {repo} release {name} -> {link}")
    if dry_run:
        return
    if not hasattr(tarfile, "data_filter"):
        raise ValueError("Update Python for safe archive extraction or install tools manually.")

    with urlopen(f"https://api.github.com/repos/{repo}/releases/latest", timeout=30) as response:
        assets = json.load(response)["assets"]
    asset = next((item for item in assets if item["name"] == name), None)
    if not asset or not asset.get("digest"):
        raise ValueError(f"No checksummed release found for {name}")
    with urlopen(asset["browser_download_url"], timeout=120) as response:
        data = response.read()
    if "sha256:" + hashlib.sha256(data).hexdigest() != asset["digest"]:
        raise ValueError(f"Checksum mismatch for {name}")

    link.parent.mkdir(parents=True, exist_ok=True)
    opt = local / "opt"
    opt.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=opt) as tmp:
        stage = Path(tmp) / tool
        stage.mkdir()
        if tool == "tree-sitter":
            binary = stage / tool
            binary.write_bytes(gzip.decompress(data))
        else:
            archive = Path(tmp) / name
            archive.write_bytes(data)
            with tarfile.open(archive) as package:
                package.extractall(stage, filter="data")
            binary = stage / tool
            if tool == "nvim":
                binary = stage / name.removesuffix(".tar.gz") / "bin/nvim"
        binary.chmod(0o755)
        dest = opt / f"dotfiles-{tool}"
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(f"Will not overwrite {dest}")
        stage.rename(dest)
        try:
            link.symlink_to(dest / binary.relative_to(stage))
        except OSError:
            dest.rename(stage)
            raise


def install_tools(components, dry_run):
    """Return whether the user needs ~/.local/bin added to their PATH."""
    def run(*command):
        print("Run     ", " ".join(command), flush=True)
        if not dry_run:
            subprocess.run(command, check=True)

    tools = list(dict.fromkeys(components))
    if "nvim" in tools:
        tools.extend(["git", "rg", "node", "tree-sitter", "make"])
        if not any(shutil.which(cc) for cc in ("cc", "clang", "gcc", "cl")):
            tools.append("gcc")
        if not WINDOWS and not shutil.which("brew"):
            tools.extend(["npm", "unzip", "curl", "tar"])
    missing = [tool for tool in tools if not shutil.which(tool)]
    if not missing:
        return False

    if WINDOWS:
        ids = {
            "nvim": "Neovim.Neovim", "starship": "Starship.Starship", "git": "Git.Git",
            "rg": "BurntSushi.ripgrep.MSVC", "node": "OpenJS.NodeJS.LTS",
            "tree-sitter": "tree-sitter.tree-sitter-cli", "gcc": "MartinStorsjo.LLVM-MinGW.UCRT",
            "make": "ezwinports.make",
        }
        for tool in missing:
            run("winget", "install", "--exact", "--id", ids[tool], "--source", "winget")
        return False

    packages = {"nvim": "neovim", "rg": "ripgrep", "tree-sitter": "tree-sitter-cli"}
    if shutil.which("brew"):
        run("brew", "install", *(packages.get(tool, tool) for tool in missing))
        return False

    sudo = ["sudo"] if os.geteuid() else []
    packages["node"] = "nodejs"
    if shutil.which("pacman"):
        deps = [packages.get(tool, tool) for tool in missing]
        run(*sudo, "pacman", "-S", "--needed", *deps)
        return False

    apt = shutil.which("apt-get")
    if not (apt or shutil.which("dnf")):
        raise ValueError("No supported package manager. Install tools separately or omit --with-tools.")
    if apt:
        packages["gcc"] = "build-essential"
    upstream = ("nvim", "starship", "tree-sitter")
    deps = [packages.get(tool, tool) for tool in missing if tool not in upstream]
    if "nvim" in missing:
        deps.append("python3-pip")
        if apt:
            deps.append("python3-venv")
    if deps:
        if apt:
            run(*sudo, "apt-get", "update")
        run(*sudo, "apt-get" if apt else "dnf", "install", *deps)
    for tool in missing:
        if tool in upstream:
            linux_release(tool, dry_run)
    return str(Path.home() / ".local/bin") not in os.get_exec_path() and any(
        tool in upstream for tool in missing
    )
