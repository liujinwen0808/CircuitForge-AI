<#
.SYNOPSIS
    CircuitForge AI 幂等初始化脚本 (Windows PowerShell)
.DESCRIPTION
    可重复执行：检测必要免费依赖、备份待修改配置并合并 Antigravity / OpenCode(项目级) / Codex(若已安装) 的 lceda MCP 配置。
    不会重复写入配置，不会破坏已有项目文件，不会读取或输出密钥。
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== CircuitForge AI Setup (Idempotent) ===" -ForegroundColor Cyan
Write-Host "RepoRoot: $RepoRoot"

# 1. Check required free local dependencies
$missing = @()
foreach ($cmd in @("git", "python", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        $missing += $cmd
    }
}
if ($missing.Count -gt 0) {
    Write-Warning "Missing dependencies: $($missing -join ', '). Please install via official user-level installer."
    exit 1
}

# 2. Ensure runtime state directories exist (never overwrite existing files)
$dirs = @(
    ".circuitforge",
    ".circuitforge\locks",
    ".circuitforge\snapshots",
    "evidence\backups",
    "evidence\handoffs",
    "evidence\eda_exports",
    "evidence\logs"
)
foreach ($d in $dirs) {
    $full = Join-Path $RepoRoot $d
    if (-not (Test-Path $full)) {
        New-Item -ItemType Directory -Path $full -Force | Out-Null
    }
}

# 3. Run idempotent Python MCP backup + merge script
$pyScript = Join-Path $PSScriptRoot "configure_mcp.py"
$jsonOut = & python $pyScript
if ($LASTEXITCODE -ne 0) {
    Write-Error "configure_mcp.py failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}
Write-Host $jsonOut

# 4. Reload OpenCode if desktop CLI is available
$ocCli = Join-Path $env:APPDATA "ai.opencode.desktop\cli\2.2.5-x64\opencode-cli.exe"
if (-not (Test-Path $ocCli)) {
    $ocCliFound = Get-ChildItem -Path (Join-Path $env:APPDATA "ai.opencode.desktop\cli") -Filter "opencode-cli.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -Last 1
    if ($ocCliFound) { $ocCli = $ocCliFound.FullName }
}
if ($ocCli -and (Test-Path $ocCli)) {
    Push-Location $RepoRoot
    try {
        $reloadOut = & $ocCli reload 2>&1
        Write-Host "OpenCode reload: $reloadOut"
    } finally {
        Pop-Location
    }
}

Write-Host "Setup completed cleanly." -ForegroundColor Green
exit 0
