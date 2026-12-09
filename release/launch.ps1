$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not $env:POSSIBLY_PYTHON) { $env:POSSIBLY_PYTHON = (Get-Command python).Source }
if (-not $env:GODOT_BIN) { $env:GODOT_BIN = "godot" }
& $env:GODOT_BIN --path (Join-Path $Root "navigator") --rendering-method gl_compatibility @args
exit $LASTEXITCODE
