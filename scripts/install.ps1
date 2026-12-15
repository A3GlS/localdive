$ErrorActionPreference = "Stop"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    $uvBin = Join-Path $env:USERPROFILE ".local\bin"
    if (Test-Path $uvBin) {
        $env:Path = "$uvBin;$env:Path"
    }
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv was installed but is not on PATH. Open a new PowerShell window and try again."
}

if ([string]::IsNullOrWhiteSpace($env:LOCALDIVE_SPEC)) {
    $onPyPI = $false
    try {
        & curl.exe -sf https://pypi.org/pypi/localdive/json | Out-Null
        $onPyPI = $LASTEXITCODE -eq 0
    } catch {
        $onPyPI = $false
    }
    if ($onPyPI) {
        $spec = "localdive[all]"
    } else {
        $spec = "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
    }
} else {
    $spec = $env:LOCALDIVE_SPEC
}

& uv tool install $spec
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Output ""
Write-Output "Next: localdive setup"
