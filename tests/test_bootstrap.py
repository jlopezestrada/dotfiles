"""Exercise the documented shell launchers against a local GitHub-style ZIP."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "https://github.com/jlopezestrada/dotfiles/archive/refs/heads/main.zip"


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="dotfiles test ")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.home = base / "user home"
        self.work = base / "tmp"
        self.bin = base / "bin"
        for folder in (self.home, self.work, self.bin):
            folder.mkdir()
        self.zip = base / "main.zip"
        with zipfile.ZipFile(self.zip, "w") as archive:
            for name in ("install.py", "install_tools.py", "nvim/init.lua",
                         "starship/starship.toml", "tmux/.tmux.conf"):
                archive.write(ROOT / name, "dotfiles-main/" + name)

        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        LOCALAPPDATA=str(self.home / "Local"), SHELL="/bin/bash",
                        TEMP=str(self.work), TMP=str(self.work), TMPDIR=str(self.work),
                        FIXTURE=str(self.zip), ARCHIVE=ARCHIVE, PYTHON_EXE=sys.executable,
                        LAUNCHER=str(ROOT / "install.ps1"))
        for key in ("NVIM_APPNAME", "STARSHIP_CONFIG", "XDG_CONFIG_HOME", "ZDOTDIR"):
            self.env.pop(key, None)
        if os.name != "nt":
            # Never call a live package manager. Supply only the tools needed here.
            for cmd in ("bash", "cp", "mktemp", "rm"):
                (self.bin / cmd).symlink_to(shutil.which(cmd))
            (self.bin / "python3").symlink_to(sys.executable)
            self.env["PATH"] = str(self.bin)
            self.stub("brew", "exit 42")
            self.stub("curl", """
                while [ "$1" != -o ]; do shift; done
                [ "$3" = "$ARCHIVE" ]
                cp "$FIXTURE" "$2"
            """)

    def stub(self, name, script):
        path = self.bin / name
        path.unlink(missing_ok=True)
        path.write_text("#!/bin/sh\nset -eu\n" + script + "\n")
        path.chmod(0o755)

    def launch(self, *args, success=True, shell=None):
        if os.name == "nt":
            harness = """
                $ErrorActionPreference = 'Stop'
                $PROFILE = Join-Path $env:USERPROFILE 'My Profile.ps1'
                function Invoke-WebRequest {
                    param([switch]$UseBasicParsing, $Uri, $OutFile)
                    if ($Uri -ne $env:ARCHIVE) { throw 'Unexpected URL' }
                    Copy-Item -LiteralPath $env:FIXTURE -Destination $OutFile
                }
                & ([scriptblock]::Create((Get-Content -Raw -LiteralPath $env:LAUNCHER))) """
            command = [shell or "pwsh", "-NoProfile", "-NonInteractive", "-Command",
                       harness + " ".join(args)]
            source = None
        else:
            command = ["bash", "-s", "--", *args]
            source = (ROOT / "install.sh").read_text()
        result = subprocess.run(command, input=source, cwd=self.home, env=self.env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertFalse(list(self.work.glob("dotfiles-*")))
        return result.stdout + result.stderr

    def assert_no_configs(self):
        for name in ("Local/nvim/init.lua", ".config/nvim/init.lua", ".config/starship.toml",
                     ".tmux.conf", ".bashrc", "My Profile.ps1", "packages", "python-ready"):
            self.assertFalse((self.home / name).exists(), name)

    def test_preview_install_and_repeat(self):
        windows = os.name == "nt"
        preview = self.launch("-DryRun" if windows else "--dry-run")
        self.assertIn("init.lua", preview)
        self.assert_no_configs()
        option = "-ConfigOnly" if windows else "--config-only"
        self.launch(option)
        self.assertIn("up to date", self.launch(option))
        config = self.home / ("Local" if windows else ".config")
        self.assertEqual((config / "nvim/init.lua").read_bytes(), (ROOT / "nvim/init.lua").read_bytes())
        self.assertTrue((self.home / ".config/starship.toml").is_file())
        self.assertEqual((self.home / ".tmux.conf").exists(), not windows)
        profile = self.home / ("My Profile.ps1" if windows else ".bashrc")
        self.assertEqual(profile.read_text().count("starship init"), 1)
        self.assertFalse(list(self.home.rglob("*.bak-*")))

    def test_bad_zip_does_not_change_home(self):
        self.zip.write_bytes(b"partial download")
        self.launch("-ConfigOnly" if os.name == "nt" else "--config-only", success=False)
        self.assert_no_configs()

    @unittest.skipUnless(os.name == "nt", "Windows PowerShell 5.1")
    def test_windows_powershell(self):
        self.launch("-ConfigOnly", "-Only", "starship", "-NoProfile", shell="powershell.exe")
        self.assertTrue((self.home / ".config/starship.toml").is_file())
        self.assertFalse((self.home / "My Profile.ps1").exists())
        self.assertFalse((self.home / "Local/nvim").exists())

    @unittest.skipIf(os.name == "nt", "Bash package manager stubs")
    def test_fresh_machine_and_default_tool_install(self):
        self.stub("python3", '[ -e "$HOME/python-ready" ] || exit 1\nexec "$PYTHON_EXE" "$@"')
        self.stub("brew", 'echo "$@" >> "$HOME/packages"\n: > "$HOME/python-ready"')
        self.launch("--dry-run")
        self.launch("--config-only", success=False)
        self.assert_no_configs()
        self.launch("--only", "starship")
        self.assertEqual((self.home / "packages").read_text().splitlines(),
                         ["install python", "install starship"])
        self.assertTrue((self.home / ".config/starship.toml").exists())
        self.assertFalse((self.home / ".tmux.conf").exists())

    @unittest.skipIf(os.name == "nt", "Bash downloader stubs")
    def test_failed_download_and_failed_install(self):
        self.stub("brew", "exit 5")
        self.launch("--only", "starship", success=False)
        self.stub("curl", "exit 22")
        self.launch("--config-only", success=False)
        self.assert_no_configs()
