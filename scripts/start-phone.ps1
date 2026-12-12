$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$wifi = Get-NetIPConfiguration | Where-Object {
    $_.IPv4DefaultGateway -and $_.IPv4Address -and $_.NetAdapter.Status -eq 'Up'
} | Sort-Object { $_.NetIPv4Interface.InterfaceMetric } | Select-Object -First 1
$ip = $wifi.IPv4Address.IPAddress | Select-Object -First 1
if (!$ip) { throw 'Connect the PC and phone to the same Wi-Fi first.' }
$python = Join-Path $PWD '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { py -3.12 -m venv .venv }
if (!(Test-Path $python)) { throw 'Python 3.12 is required.' }
& $python -m pip install -r requirements.txt --disable-pip-version-check
if ($LASTEXITCODE) { throw 'Could not install the backend dependencies.' }
$env:DATABASE_URL = 'sqlite:///data/deoria_pilot.db'
$env:SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:S3_ENDPOINT_URL = ''
$env:EXPO_PUBLIC_API_URL = "http://${ip}:8001/api/v1"
$env:REACT_NATIVE_PACKAGER_HOSTNAME = $ip
& $python -c "from backend.app.core.database import build_engine; from backend.app.models.community import PushDevice; PushDevice.__table__.create(build_engine(), checkfirst=True)"
if ($LASTEXITCODE) { throw 'Cannot prepare pilot notification table.' }
$api = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','backend.app.main:app','--host',$ip,'--port','8001' -WindowStyle Hidden -PassThru
try {
    $ready = $false
    foreach ($attempt in 1..45) {
        if ($api.HasExited) { throw 'Backend stopped. Check port 8001 and Python dependencies.' }
        try {
            $check = Invoke-RestMethod "http://${ip}:8001/health/ready" -TimeoutSec 2
            if ($check.status -eq 'ready') { $ready = $true; break }
        } catch { Start-Sleep -Seconds 1 }
    }
    if (!$ready) { throw 'Backend did not respond on Wi-Fi.' }
    Write-Host "Backend ready at $env:EXPO_PUBLIC_API_URL"
    Set-Location apps/mobile
    if (!(Test-Path node_modules/expo/bin/cli)) { npm.cmd ci }
    node node_modules/expo/bin/cli start --go --lan --port 8082
} finally {
    if (!$api.HasExited) { Stop-Process -InputObject $api }
}
