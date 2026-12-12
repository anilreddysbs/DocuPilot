$ErrorActionPreference = "Continue"

Write-Host "DocuPilot development prerequisite check" -ForegroundColor Cyan
Write-Host "----------------------------------------"

# Git
$gitCmd = Get-Command git -ErrorAction SilentlyContinue
if ($null -eq $gitCmd) {
    Write-Host "MISSING  git" -ForegroundColor Yellow
} else {
    Write-Host ("FOUND    git: {0}" -f (& git --version 2>&1 | Select-Object -First 1)) -ForegroundColor Green
}

# Python (check python first, then py launcher)
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if ($null -ne $pyCmd) {
    $pyOut = & python --version 2>&1 | Select-Object -First 1
    Write-Host ("FOUND    python: {0} ({1})" -f $pyOut, $pyCmd.Source) -ForegroundColor Green
} else {
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($null -ne $pyLauncher) {
        $pyOut = & py --version 2>&1 | Select-Object -First 1
        Write-Host ("FOUND    py: {0}" -f $pyOut) -ForegroundColor Green
    } else {
        Write-Host "MISSING  python / py" -ForegroundColor Yellow
    }
}

# Node.js and npm (PATH or user-local install)
$userNodeDir = Join-Path $env:LOCALAPPDATA "Programs\nodejs"
foreach ($pair in @(@{ Name = "node"; File = "node.exe" }, @{ Name = "npm"; File = "npm.cmd" })) {
    $cmd = Get-Command $pair.Name -ErrorAction SilentlyContinue
    if ($null -ne $cmd) {
        $out = & $pair.Name --version 2>&1 | Select-Object -First 1
        Write-Host ("FOUND    {0}: {1}" -f $pair.Name, $out) -ForegroundColor Green
    } else {
        $fallback = Join-Path $userNodeDir $pair.File
        if (Test-Path $fallback) {
            $out = & $fallback --version 2>&1 | Select-Object -First 1
            Write-Host ("FOUND    {0}: {1} ({2}; restart terminal to refresh PATH)" -f $pair.Name, $out, $fallback) -ForegroundColor Green
        } else {
            Write-Host ("MISSING  {0}" -f $pair.Name) -ForegroundColor Yellow
        }
    }
}

# LibreOffice (PATH or standard Windows install paths)
$sofficeCmd = Get-Command soffice -ErrorAction SilentlyContinue
$sofficePaths = @(
    "C:\Program Files\LibreOffice\program\soffice.exe",
    "C:\Program Files (x86)\LibreOffice\program\soffice.exe"
)
if ($null -ne $sofficeCmd) {
    Write-Host ("FOUND    soffice: {0}" -f $sofficeCmd.Source) -ForegroundColor Green
} else {
    $foundPath = $sofficePaths | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($foundPath) {
        Write-Host ("FOUND    soffice: {0} (not in PATH; configure LIBREOFFICE_PATH or add to PATH)" -f $foundPath) -ForegroundColor Green
    } else {
        Write-Host "MISSING  soffice (LibreOffice)" -ForegroundColor Yellow
    }
}

Write-Host "`nNote: This script only checks installed tools. It does not install or change anything."
