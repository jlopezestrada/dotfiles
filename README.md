# Dotfiles

My [Neovim](nvim/README.md), [Starship](starship/README.md) and [tmux](tmux/README.md) settings.

## One-command install

Run this as your regular user in the terminal you want to configure. No Git checkout or manual ZIP download is required. The commands run code from this repository's `main` branch. You can review the [Bash launcher](install.sh), [PowerShell launcher](install.ps1) and [installer](install.py) first.

### Linux, WSL or macOS

```sh
curl -fsSL https://raw.githubusercontent.com/jlopezestrada/dotfiles/main/install.sh | bash
```

With only Wget available, use `wget -qO- https://raw.githubusercontent.com/jlopezestrada/dotfiles/main/install.sh | bash`. Use a supported Linux package manager or Homebrew on macOS.

### Windows PowerShell

```powershell
& ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/jlopezestrada/dotfiles/main/install.ps1)))
```

Use PowerShell 5.1 or 7 with WinGet. The launcher targets the current PowerShell profile and skips tmux. Run the Linux command inside WSL for a separate Linux setup.

### What happens

The launcher finds Python 3.10+ or asks the package manager to install it, downloads a ZIP of `main` to a temporary directory, runs `install.py --with-tools` and cleans up. Package managers may ask for confirmation or administrator credentials. Existing settings are backed up before replacement.

| Option | Linux, WSL or macOS | PowerShell |
| --- | --- | --- |
| Preview changes | Replace `\| bash` with `\| bash -s -- --dry-run` | Append `-DryRun` |
| Copy settings without installing programs | Replace `\| bash` with `\| bash -s -- --config-only` | Append `-ConfigOnly` |
| Neovim only | Replace `\| bash` with `\| bash -s -- --only nvim` | Append `-Only nvim` |

The online preview downloads a temporary copy and leaves your packages and settings alone. A detailed preview and a configuration-only install require an existing Python 3.10+.

## From a local copy

If you have already cloned or extracted the repository, run `python3 install.py --with-tools` from its root, or `py -3 .\install.py --with-tools --profile "$PROFILE"` in PowerShell. Omit `--with-tools` to copy settings only. Add `--dry-run` for an offline preview.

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

Rerun the same one-line command to refresh your settings from `main`. Identical files are skipped. With a local clone, run `git pull --ff-only` and rerun the installer.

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
