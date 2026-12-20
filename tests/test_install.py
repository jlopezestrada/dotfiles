"""Run from the checkout with python3 -B -m unittest discover -s tests."""

import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import install
import install_tools


class InstallerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="dotfiles test ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = dict(os.environ, HOME=tmp.name, USERPROFILE=tmp.name, SHELL="/bin/bash",
                   LOCALAPPDATA=str(self.home / "Local"), XDG_CONFIG_HOME=str(self.home / ".config"))
        for var in ("STARSHIP_CONFIG", "NVIM_APPNAME", "ZDOTDIR"):
            env.pop(var, None)
        context = patch.dict(os.environ, env, clear=True)
        context.start()
        self.addCleanup(context.stop)
        self.nvim = self.home / ".config/nvim"
        self.prompt = self.home / ".config/starship.toml"
        self.rc = self.home / ".bashrc"

    def cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(install.ROOT / "install.py"), *args],
            cwd=self.home, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_preview_install_and_repeat(self):
        args = ["--shell", "bash", "--profile", str(self.rc)]
        self.assertIn("init.lua", self.cli(*args, "--dry-run"))
        self.assertEqual(list(self.home.iterdir()), [])
        self.cli(*args)
        for src, dst in [("nvim/init.lua", self.nvim / "init.lua"),
                         ("starship/starship.toml", self.prompt)]:
            self.assertEqual(dst.read_bytes(), (install.ROOT / src).read_bytes())
        tmux = self.home / ".tmux.conf"
        if install.WINDOWS:
            self.assertFalse(tmux.exists())
        else:
            self.assertEqual(tmux.read_bytes(), (install.ROOT / "tmux/.tmux.conf").read_bytes())
        self.assertFalse((self.nvim / "init.vim").exists())
        self.assertIn("up to date", self.cli(*args))
        self.assertEqual(self.rc.read_text().count("starship init bash"), 1)
        self.assertFalse(list(self.home.rglob("*.bak-*")))

    def test_conflicts_and_unrelated_files(self):
        self.nvim.mkdir(parents=True)
        original = self.nvim / "init.lua"
        old = self.nvim / "init.vim"
        other = self.nvim / "lazy-lock.json"
        for path in (original, old, other):
            path.write_text(path.name)
        self.cli("--only", "nvim")
        for path in (original, old):
            copies = list(self.nvim.glob(path.name + ".bak-*"))
            self.assertEqual([copy.read_text() for copy in copies], [path.name])
        self.assertFalse(old.exists())
        self.assertEqual(other.read_text(), other.name)
        self.assertFalse(self.prompt.exists())
        self.assertFalse(self.rc.exists())

    def test_powershell_profile_and_windows_paths(self):
        os.environ.pop("XDG_CONFIG_HOME")
        profile = self.home / "Documents/PowerShell/Profile.ps1"
        profile.parent.mkdir(parents=True)
        data = "# My profile\r\n$Greeting = 'Hola José'".encode("utf-16")
        profile.write_bytes(data)
        with patch.object(install, "WINDOWS", True), redirect_stdout(io.StringIO()):
            plan = install.plan_install(["nvim", "starship"], "powershell", profile)
            install.apply(plan, False)
            self.assertEqual(install.plan_install(["nvim", "starship"], "powershell", profile), [])
        self.assertTrue((self.home / "Local/nvim/init.lua").is_file())
        self.assertTrue(profile.read_bytes().startswith(data))
        self.assertEqual(profile.read_bytes().decode("utf-16").count("starship init powershell"), 1)
        self.assertEqual(next(profile.parent.glob("*.bak-*")).read_bytes(), data)

    def test_add_local_bin_on_later_tool_install(self):
        for shell in ("bash", "zsh", "fish"):
            initial = install.add_hook(b"# starship init ignored\n", shell)
            updated = install.add_hook(initial, shell, local_bin=True)
            hook = f"starship init {shell}".encode()
            self.assertEqual(updated.count(hook), 1)
            self.assertLess(updated.index(b".local/bin"), updated.index(hook))
            self.assertEqual(install.add_hook(updated, shell, local_bin=True), updated)
            self.assertEqual(install.add_hook(updated, shell), updated)

    def test_existing_hook_and_overrides(self):
        os.environ.update(STARSHIP_CONFIG=str(self.home / "theme.toml"), NVIM_APPNAME="work",
                          ZDOTDIR=str(self.home / "shell"))
        rc = self.home / "shell/.zshrc"
        rc.parent.mkdir()
        original = b'alias ll="ls -l"\neval "$(starship init zsh)"\n'
        rc.write_bytes(original)
        self.cli("--only", "starship", "nvim", "--shell", "zsh")
        self.assertEqual(rc.read_bytes(), original)
        self.assertTrue((self.home / "theme.toml").exists())
        self.assertTrue((self.home / ".config/work/init.lua").exists())
        self.assertFalse(list(self.home.rglob("*.bak-*")))

    def test_skip_shell_and_directory_conflict(self):
        self.prompt.mkdir(parents=True)
        self.cli("--shell", "none", success=False)
        self.assertFalse(self.nvim.exists())
        self.prompt.rmdir()
        self.cli("--only", "starship", "--shell", "none")
        self.assertTrue(self.prompt.is_file())
        self.assertFalse(self.rc.exists())

    def test_overlapping_destinations_are_rejected(self):
        os.environ["STARSHIP_CONFIG"] = str(self.nvim / "init.lua")
        self.cli("--only", "starship", "nvim", "--shell", "none", success=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_failed_package_manager_does_not_change_configs(self):
        self.rc.write_text("# existing profile")
        with patch.object(sys, "argv", ["install.py", "--with-tools", "--shell", "bash",
                                       "--profile", str(self.rc)]), \
                patch("install_tools.install_tools", side_effect=OSError("failure")), \
                self.assertRaises(OSError):
            install.main()
        self.assertEqual(self.rc.read_text(), "# existing profile")
        self.assertEqual(list(self.home.iterdir()), [self.rc])

    def test_rollback_after_failed_write(self):
        self.rc.write_bytes(b"old")
        backup = self.home / "backup"
        plan = [(self.rc, b"new", backup), (self.rc / "impossible", b"error", None)]
        with self.assertRaises(OSError), redirect_stdout(io.StringIO()):
            install.apply(plan, False)
        self.assertEqual(self.rc.read_bytes(), b"old")
        self.assertEqual(list(self.home.iterdir()), [self.rc])

    @unittest.skipIf(os.name == "nt", "Unix symlink semantics")
    def test_symlink_backed_up_without_writing_through(self):
        other = self.home / "original"
        other.write_bytes(b"personal")
        tmux = self.home / ".tmux.conf"
        tmux.symlink_to(other.name)
        self.cli("--only", "tmux")
        self.assertFalse(tmux.is_symlink())
        self.assertEqual(other.read_bytes(), b"personal")
        self.assertEqual(next(self.home.glob(".tmux.conf.bak-*")).resolve(), other)

    def test_tool_preview_never_installs_or_downloads(self):
        with patch("shutil.which", return_value=None), patch("subprocess.run") as run, \
                patch("install_tools.urlopen") as download, patch.object(install_tools, "WINDOWS", True), \
                redirect_stdout(io.StringIO()) as output:
            install_tools.install_tools(["starship"], True)
        run.assert_not_called()
        download.assert_not_called()
        self.assertIn("Starship.Starship", output.getvalue())
        self.assertNotIn("Neovim", output.getvalue())

    @unittest.skipIf(os.name == "nt", "Linux release path")
    def test_release_digest_and_install(self):
        content = gzip.compress(b"fake binary")
        asset = {"name": "tree-sitter-linux-x64.gz", "browser_download_url": "https://example.test/asset"}
        link = self.home / ".local/bin/tree-sitter"

        def fetch(url, timeout):
            if url == asset["browser_download_url"]:
                return io.BytesIO(content)
            return io.BytesIO(json.dumps({"assets": [asset]}).encode())

        with patch("install_tools.urlopen", fetch), patch("platform.machine", return_value="x86_64"), \
                redirect_stdout(io.StringIO()):
            asset["digest"] = "sha256:incorrect"
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                install_tools.linux_release("tree-sitter", False)
            self.assertFalse(link.exists())
            asset["digest"] = "sha256:" + hashlib.sha256(content).hexdigest()
            install_tools.linux_release("tree-sitter", False)
            self.assertEqual(link.read_bytes(), b"fake binary")
            self.assertTrue(os.access(link, os.X_OK))
