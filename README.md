# Dotfiles

My [Neovim](nvim/README.md), [Starship](starship/README.md) and [tmux](tmux/README.md) settings.

## Quick install

Clone this repository or use **Code → Download ZIP** and extract it. Open a terminal in the folder containing `install.py`. Use **Python 3.10+** as your regular user. No pip packages are needed.

### Linux, WSL or macOS

```sh
python3 install.py --with-tools
```

### Windows PowerShell

```powershell
py -3 .\install.py --with-tools --profile "$PROFILE"
```

Use the PowerShell window you want to configure. On native Windows the installer skips tmux. Run the Linux command inside WSL for a separate Linux setup.

**Already have the tools?** Omit `--with-tools` to install only the configuration. Add `--dry-run` to either command for a preview without downloads or writes.

## First launch

1. Reopen your terminal. Select a [Nerd Font](https://www.nerdfonts.com/font-downloads) such as JetBrainsMono Nerd Font for the prompt and editor icons.
2. Open `nvim` with internet access and let the initial downloads finish. Check `:Lazy` for plugins and `:Mason` for language servers and debuggers. Reopen Neovim once the parsers finish installing.
3. For an existing tmux session, run `tmux source-file ~/.tmux.conf`. New servers read it automatically.

## Choose what to install

Run these examples from the repository folder. In PowerShell, replace `python3` with `py -3`.

```sh
python3 install.py --with-tools --dry-run
python3 install.py --only nvim
python3 install.py --only starship tmux --shell zsh
python3 install.py --shell none
```

The installer uses `$SHELL` on Unix and PowerShell on Windows. Use `--shell bash`, `zsh`, `fish` or `powershell` to override detection. Use `--profile PATH` for a custom startup file. With `--shell none` the prompt theme is copied and your profile stays untouched.

| Component | Linux, WSL and macOS | Native Windows |
| --- | --- | --- |
| Neovim | `~/.config/nvim/init.lua` | `%LOCALAPPDATA%\nvim\init.lua` |
| Starship | `~/.config/starship.toml` | `%USERPROFILE%\.config\starship.toml` |
| Shell | Bash, Zsh or Fish startup file | PowerShell `$PROFILE` |
| tmux | `~/.tmux.conf` | Skipped |

Neovim respects `XDG_CONFIG_HOME` and `NVIM_APPNAME`. Starship respects `STARSHIP_CONFIG`. Zsh respects `ZDOTDIR`. Existing Starship initialization lines are kept. PowerShell execution policy is left unchanged.

## Updates and recovery

The installer copies files, so the checkout can be moved or deleted. To update, run `git pull --ff-only` in your clone and rerun the installer. Identical files are skipped.

- Before replacing a file, the installer renames the original beside it with a timestamped suffix such as `init.lua.bak-20261220-120000-123456`. It prints the exact paths. An existing file symlink is backed up as a link.
- Neovim cannot load both startup files. An old `init.vim` is moved to a backup. Other files in the Neovim folder stay in place.
- To restore, move the installed file aside and rename the desired backup to its original name. If restoring `init.vim`, also move the new `init.lua` aside. For files created from scratch, remove only the installed file or Starship block.
- A failed configuration write rolls back earlier file changes. Packages and plugin downloads are managed separately.

## What `--with-tools` does

This option checks for missing applications and, for Neovim, Git, ripgrep, Node.js, the Tree-sitter CLI, Make and a C compiler. Review any package manager prompts. Use a current **Neovim 0.11.7+**. Upgrade older installations separately.

| System | Installation method |
| --- | --- |
| Windows | WinGet |
| macOS or Linux with Homebrew | `brew install` |
| Arch Linux | `pacman` |
| Debian, Ubuntu, Fedora and compatible WSL distributions | APT or DNF for dependencies and tmux. Missing Neovim, Starship and Tree-sitter CLI come from their official GitHub releases on x86-64 and ARM64. |

On Linux the installer may use `sudo` for the package manager only. GitHub downloads are checked against the release SHA-256 digest and installed under `~/.local/opt/dotfiles-*` with links in `~/.local/bin`. Use an up-to-date Python with `tarfile.data_filter` for these downloads. If you manage your own shell profile, ensure `~/.local/bin` is on `PATH`.

The installer leaves fonts, language-specific formatters and the separate Go setup to you. To run the offline tests, use `python3 -B -m unittest discover -s tests`.
