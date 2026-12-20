# Neovim Configuration Setup (Linux)

For an automated install, follow the [quick start](../README.md#one-command-install). To install just Neovim, run `python3 install.py --only nvim --with-tools` from the repository root. The manual steps below are for Linux.

## Requirements

- Neovim 0.11.7 or newer, Git and ripgrep
- Tree-sitter CLI 0.26.1+ for additional parsers on Neovim 0.12+
- Build tools (for compiling telescope-fzf-native):
    - Debian/Ubuntu: `sudo apt install -y build-essential`
    - Fedora: `sudo dnf groupinstall -y "Development Tools"`
    - Arch: `sudo pacman -S --needed base-devel`
- Python (for language specific plugins)
    - `sudo apt install python3`
    - `sudo apt install python3-venv` 
    - `sudo apt install python3-pip`
- NPM (for language servers)
    - `sudo apt install npm`
- Unzip (neccesary to uncompress some plugins)
    - `sudo apt install unzip`

## Configuration Path

Neovim uses `init.lua` as its main configuration file, located at:

```
~/.config/nvim/init.lua
```

If this directory or file doesn't exist, create them:

```bash
mkdir -p ~/.config/nvim
nvim ~/.config/nvim/init.lua
```

Paste the Neovim configuration into that file and save it.

## Installation

Open Neovim:
```bash
nvim
```

The first launch bootstraps lazy.nvim. Run `:Lazy` to monitor plugin installation.

Run `:Mason` and the plugin UI will open to install LSP servers / linters / formatters / debuggers.

---

## Nerd Fonts (for Icons)

Some plugins (e.g. `vim-devicons`) require a Nerd Font. Install one:

1. Visit [https://www.nerdfonts.com/](https://www.nerdfonts.com/)
2. Download a font (e.g. FiraCode Nerd Font).
3. Set it as your terminal’s font.

# Daily Usage

## Leader key
`<leader>` is **Space**.

---

## Fuzzy finding (Telescope)

| Action              | Keys        |
|---------------------|-------------|
| Find files          | `<leader>ff`|
| Live grep in project| `<leader>fg`|
| List open buffers   | `<leader>fb`|
| Search help         | `<leader>fh`|

---

## LSP navigation & actions

| Action                   | Keys                          |
|--------------------------|-------------------------------|
| Go to definition         | `gd`                          |
| References               | `gr`                          |
| Implementation           | `gI`                          |
| Hover docs               | `K`                           |
| Rename symbol            | `<leader>rn`                  |
| Code actions             | `<leader>ca`                  |
| Next diagnostic          | `]d`                          |
| Previous diagnostic      | `[d`                          |
| Show diagnostic at cursor| `:lua vim.diagnostic.open_float()` |

> The **W/E** markers in the sign column are LSP diagnostics (Warnings/Errors).  
> Use the keys above to inspect them.

---

## Autocompletion & snippets (nvim-cmp + LuaSnip)

- Trigger completion: **Ctrl-Space** (in Insert mode)  
- Accept: **Enter**  
- Next/Prev item: **Tab / Shift-Tab**  
- Snippet jump/expand: **Tab**  

---

## Formatting & linting

- **Format on save** via Conform (when a formatter is available).  
- **Linting** via nvim-lint runs after save or when leaving Insert mode; results show as diagnostics.

---

## Git

Signs in the gutter show changes (via **gitsigns**).

**Useful commands:**

```vim
:Gitsigns preview_hunk
:Gitsigns stage_hunk

:Gitsigns reset_hunk
```
