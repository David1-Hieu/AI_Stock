param([string]$Python = "$env:USERPROFILE\.venv\Scripts\python.exe", [int]$Port = 5000)
$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path -LiteralPath $Python)) { throw "Không tìm thấy môi trường Python. Truyền -Python đường dẫn môi trường đã cài requirements." }
# Werkzeug on Windows can otherwise allow a second process on the same port.
$stockListeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
if ($stockListeners.Count -gt 0) {
    $stockListenerIds = ($stockListeners.OwningProcess | Sort-Object -Unique) -join ", "
    throw "Cong $Port dang duoc Flask/ung dung khac su dung (PID: $stockListenerIds). Dung dung tien trinh do truoc khi chay lai; khong khoi dong them ban trung."
}
$newsPreviousManagedRun = $env:AI_STOCK_MANAGED_RUN
$newsPreviousDebug = $env:FLASK_DEBUG
try {
    $env:AI_STOCK_MANAGED_RUN = "1"
    $env:FLASK_DEBUG = "0"
    & $Python -m services.runtime_checks
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $Python -m flask --app app run --host 127.0.0.1 --port $Port --no-reload
    $newsBackendExit = $LASTEXITCODE
} finally {
    $env:AI_STOCK_MANAGED_RUN = $newsPreviousManagedRun
    $env:FLASK_DEBUG = $newsPreviousDebug
}
exit $newsBackendExit
