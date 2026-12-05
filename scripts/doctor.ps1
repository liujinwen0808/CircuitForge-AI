<#
.SYNOPSIS
    CircuitForge AI 健康检查脚本 (Windows PowerShell)
.DESCRIPTION
    检测操作系统、依赖工具、嘉立创 EDA CLI/桥接/模式/会话、Antigravity / OpenCode / Codex MCP 配置与连接状态，
    以及本机项目锁状态。不输出任何密钥。
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== CircuitForge AI Doctor ===" -ForegroundColor Cyan
Write-Host "Timestamp : $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')"
Write-Host "OS        : $([System.Environment]::OSVersion.VersionString)"
Write-Host "RepoRoot  : $RepoRoot"

Write-Host "`n[1/5] Core Toolchains" -ForegroundColor Yellow
foreach ($c in @("git", "python", "node", "npm")) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd) {
        $ver = (& $c --version 2>&1 | Select-Object -First 1)
        Write-Host ("  OK  {0,-8} {1} ({2})" -f $c, $ver, $cmd.Source)
    } else {
        Write-Host ("  FAIL {0,-8} NOT FOUND" -f $c) -ForegroundColor Red
    }
}

Write-Host "`n[2/5] JLCEDA Pro CLI & Bridge" -ForegroundColor Yellow
$lceda = (Get-Command lceda-pro -ErrorAction SilentlyContinue).Source
if (-not $lceda -and (Test-Path "E:\lceda-pro\lceda-pro.exe")) { $lceda = "E:\lceda-pro\lceda-pro.exe" }
if ($lceda) {
    Write-Host "  EXE: $lceda"
    # Note: per official lceda-pro --help, pipe to Out-String in PowerShell to capture GUI-subsystem stdout
    $docOut = (& $lceda doctor | Out-String).Trim()
    $modeOut = (& $lceda mode query | Out-String).Trim()
    $sessOut = (& $lceda session list | Out-String).Trim()
    Write-Host "  doctor      : $docOut"
    Write-Host "  mode query  : $modeOut"
    Write-Host "  session list: $sessOut"
} else {
    Write-Host "  FAIL lceda-pro executable not found" -ForegroundColor Red
}

Write-Host "`n[3/5] AI Clients MCP Status" -ForegroundColor Yellow
$agyCfg = Join-Path $env:USERPROFILE ".gemini\config\mcp_config.json"
if (Test-Path $agyCfg) {
    $agyJson = Get-Content $agyCfg -Raw | ConvertFrom-Json
    $hasLceda = [bool]($agyJson.mcpServers.lceda)
    Write-Host "  Antigravity : $agyCfg (lceda configured=$hasLceda)"
} else {
    Write-Host "  Antigravity : MISSING ($agyCfg)" -ForegroundColor Red
}

$ocProj = Join-Path $RepoRoot "opencode.json"
Write-Host "  OpenCode cfg: $ocProj (exists=$(Test-Path $ocProj))"
$ocCliFound = Get-ChildItem -Path (Join-Path $env:APPDATA "ai.opencode.desktop\cli") -Filter "opencode-cli.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -Last 1
if ($ocCliFound) {
    Push-Location $RepoRoot
    $ocList = (& $ocCliFound.FullName mcp list 2>&1 | Out-String).Trim()
    Pop-Location
    Write-Host "  OpenCode MCP:"
    $ocList -split "`n" | ForEach-Object { Write-Host "    $_" }
}

$codexFound = Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA "OpenAI\Codex\bin") -Filter "codex.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -Last 1
if ($codexFound) {
    $codexGet = (& $codexFound.FullName mcp get lceda 2>&1 | Out-String).Trim()
    Write-Host "  Codex MCP (lceda):"
    $codexGet -split "`n" | ForEach-Object { Write-Host "    $_" }
} else {
    Write-Host "  Codex       : NOT INSTALLED (use HANDOFF.md)"
}

Write-Host "`n[4/5] Active Project Locks" -ForegroundColor Yellow
$lockDir = Join-Path $RepoRoot ".circuitforge\locks"
if (Test-Path $lockDir) {
    $locks = Get-ChildItem $lockDir -Filter "*.lock.json" -ErrorAction SilentlyContinue
    if ($locks) {
        foreach ($l in $locks) { Write-Host "  LOCKED: $($l.FullName)" -ForegroundColor Magenta }
    } else {
        Write-Host "  OK  No stale locks"
    }
} else {
    Write-Host "  OK  Lock directory clean"
}

Write-Host "`n[5/5] Automated Unit Tests" -ForegroundColor Yellow
Push-Location $RepoRoot
& python -m unittest discover -s tests -p "test_*.py" -v
$testRc = $LASTEXITCODE
Pop-Location

if ($testRc -eq 0) {
    Write-Host "`nDoctor check PASSED." -ForegroundColor Green
} else {
    Write-Host "`nDoctor check found test failures (rc=$testRc)." -ForegroundColor Red
}
exit $testRc
