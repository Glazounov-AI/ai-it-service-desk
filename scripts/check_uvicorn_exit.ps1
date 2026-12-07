param([int]$Port = 9990)
$ErrorActionPreference = 'Stop'
$remaining = @(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -match '^python(w|3(\.14)?)?\.exe$|^uvicorn\.exe$' -and $_.CommandLine -match 'uvicorn' })
$listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
if ($remaining.Count -or $listeners.Count) {
    $remaining | Select-Object ProcessId, ParentProcessId, Name
    $listeners | Select-Object LocalPort, OwningProcess
    throw 'Uvicorn process or listener remains; inspect before stopping anything.'
}
Write-Host '=== UVICORN EXIT PASS ==='
