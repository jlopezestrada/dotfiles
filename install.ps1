# Run from the PowerShell host whose profile should load Starship.
param(
    [switch]$DryRun,
    [switch]$ConfigOnly,
    [switch]$NoProfile,
    [ValidateSet('nvim', 'starship')][string[]]$Only
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$archive = 'https://github.com/jlopezestrada/dotfiles/archive/refs/heads/main.zip'

function Find-DotfilesPython {
    # The per-user install may not be on this PowerShell process's PATH yet.
    $paths = @(Get-Command python.exe, python3.exe, py.exe -CommandType Application -All -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Source)
    $paths += Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
    foreach ($path in $paths) {
        # Skip the Store shortcuts that open an interactive app instead of Python.
        if ($path -match '\\WindowsApps\\python3?\.exe$' -or !(Test-Path -LiteralPath $path -PathType Leaf)) {
            continue
        }
        $prefix = @()
        if ([IO.Path]::GetFileName($path) -eq 'py.exe') { $prefix = @('-3') }
        & $path @prefix -I -c 'import sys; sys.exit(sys.version_info < (3, 10))'
        if ($LASTEXITCODE -eq 0) { return @{ Path = $path; Prefix = $prefix } }
    }
}

$python = Find-DotfilesPython
if (!$python) {
    if ($DryRun) {
        Write-Host 'Python 3.10+ is required for a detailed preview. No changes made.'
        return
    }
    if ($ConfigOnly -or !(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw 'Install Python 3.10+ or run with WinGet available and omit -ConfigOnly.'
    }
    & winget.exe install --exact --id Python.Python.3.13 --source winget --scope user
    if ($LASTEXITCODE -ne 0) { throw "WinGet could not install Python (exit $LASTEXITCODE)." }
    $python = Find-DotfilesPython
    if (!$python) { throw 'Python was installed. Reopen PowerShell and rerun the command.' }
}

$exe = $python.Path
$prefix = $python.Prefix
$options = @()
if (!$ConfigOnly) { $options += '--with-tools' }
if ($DryRun) { $options += '--dry-run' }
if ($Only) { $options += '--only'; $options += $Only }
if ($NoProfile) { $options += '--shell', 'none' }
else { $options += '--shell', 'powershell', '--profile', [string]$PROFILE }

$work = Join-Path ([IO.Path]::GetTempPath()) ("dotfiles-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
try {
    Write-Host 'Downloading jlopezestrada/dotfiles from main...'
    $zip = Join-Path $work 'main.zip'
    Invoke-WebRequest -UseBasicParsing -Uri $archive -OutFile $zip
    & $exe @prefix -I -m zipfile -e $zip $work
    if ($LASTEXITCODE -ne 0) { throw 'Could not extract the dotfiles archive.' }
    $installer = Join-Path $work 'dotfiles-main\install.py'
    & $exe @prefix -EsB $installer @options
    if ($LASTEXITCODE -ne 0) { throw "Dotfiles installation failed (exit $LASTEXITCODE)." }
}
finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
