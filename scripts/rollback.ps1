<#
.SYNOPSIS
    CircuitForge AI MCP 配置回滚脚本 (Windows PowerShell)
.DESCRIPTION
    依据 evidence\backups\backup_manifest.json 恢复被修改前的 Antigravity / Codex / OpenCode 配置文件，
    并校验恢复后文件的 SHA-256 哈希是否与备份前一致。
    默认执行 -DryRun 预览，传入 -Apply 执行真实回滚。
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Tag = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ManifestPath = Join-Path $RepoRoot "evidence\backups\backup_manifest.json"

if (-not (Test-Path $ManifestPath)) {
    Write-Error "Backup manifest not found: $ManifestPath"
    exit 1
}

$entries = Get-Content $ManifestPath -Raw | ConvertFrom-Json
if ($Tag) {
    $entries = $entries | Where-Object { $_.tag -eq $Tag }
}

# Pick the earliest original snapshot per original_path (clean pre-setup baseline)
$grouped = $entries | Group-Object -Property original_path
Write-Host "=== CircuitForge AI Rollback (Apply=$Apply) ===" -ForegroundColor Cyan

foreach ($g in $grouped) {
    $first = $g.Group | Sort-Object timestamp | Select-Object -First 1
    $orig = $first.original_path
    $bak = $first.backup_path
    Write-Host "Target: $orig (tag=$($first.tag), baseline_ts=$($first.timestamp), sha256=$($first.sha256))"
    if (-not $Apply) {
        Write-Host "  [DRY-RUN] Would restore from $bak" -ForegroundColor Yellow
        continue
    }
    if ($first.existed -and $bak -and (Test-Path $bak)) {
        Copy-Item -Path $bak -Destination $orig -Force
        $actualHash = (Get-FileHash -Path $orig -Algorithm SHA256).Hash.ToLower()
        if ($actualHash -ne $first.sha256.ToLower()) {
            Write-Error "Hash mismatch after restoring $orig! expected=$($first.sha256) actual=$actualHash"
            exit 1
        }
        Write-Host "  [RESTORED & VERIFIED] sha256=$actualHash" -ForegroundColor Green
    } elseif (-not $first.existed) {
        if (Test-Path $orig) {
            Remove-Item -Path $orig -Force
            Write-Host "  [REMOVED] File did not exist before setup." -ForegroundColor Green
        }
    } else {
        Write-Warning "  [SKIPPED] Backup file missing: $bak"
    }
}

if (-not $Apply) {
    Write-Host "`nDry-run complete. Re-run with -Apply to actually restore files." -ForegroundColor Cyan
}
exit 0
