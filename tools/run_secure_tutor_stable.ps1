Write-Host ""
Write-Host "============================================"
Write-Host " Local Intelligent Italian Tutor Stable Launcher"
Write-Host "============================================"
Write-Host ""

$ErrorActionPreference = "Stop"

if (!(Test-Path ".\pyproject.toml")) {
    Write-Host "Run this script from the project root." -ForegroundColor Red
    exit 1
}

$Port = 8443
$CertDir = Join-Path (Get-Location) "certs"
$CertFile = Join-Path $CertDir "italian-tutor.pem"
$KeyFile = Join-Path $CertDir "italian-tutor-key.pem"

New-Item -ItemType Directory -Force -Path $CertDir | Out-Null

function Get-LocalIP {
    $ip = Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object {
            $_.IPAddress -notlike "127.*" -and
            $_.IPAddress -notlike "169.254.*" -and
            $_.PrefixOrigin -ne "WellKnown"
        } |
        Select-Object -First 1 -ExpandProperty IPAddress

    if (!$ip) { $ip = "127.0.0.1" }
    return $ip
}

$IP = Get-LocalIP

Write-Host "Generating HTTPS certificate for IP: $IP" -ForegroundColor Cyan

$mkcert = Get-Command mkcert -ErrorAction SilentlyContinue
if ($mkcert) {
    Push-Location $CertDir
    mkcert -cert-file "italian-tutor.pem" -key-file "italian-tutor-key.pem" localhost 127.0.0.1 $IP
    Pop-Location
} else {
    Write-Host "mkcert not found. Reusing existing certificate if present." -ForegroundColor Yellow
    if (!(Test-Path $CertFile) -or !(Test-Path $KeyFile)) {
        Write-Host "Certificate not found. Run the original .\run_secure_tutor.ps1 once or install mkcert." -ForegroundColor Red
        exit 1
    }
}

if (!$env:ITALIAN_TUTOR_TOKEN) {
    $env:ITALIAN_TUTOR_TOKEN = "LT8IqAUqhQXvTJ50Cxe6kZZc70tMQ8riMNVfQVqT2hw"
}

$env:ITALIAN_TUTOR_SSL_CERTFILE = $CertFile
$env:ITALIAN_TUTOR_SSL_KEYFILE = $KeyFile
$env:ITALIAN_TUTOR_PORT = "$Port"
$env:ITALIAN_TUTOR_HOST = "0.0.0.0"

$LaptopUrl = "https://localhost:${Port}/app/?v=38d"
$PhoneUrl = "https://${IP}:${Port}/app/?v=38d"
$DocsUrl = "https://localhost:${Port}/docs"

Write-Host ""
Write-Host "Server IP:     $IP"
Write-Host "HTTPS Port:    $Port"
Write-Host ""
Write-Host "Laptop URL:    $LaptopUrl"
Write-Host "Phone URL:     $PhoneUrl"
Write-Host "API Docs:      $DocsUrl"
Write-Host ""
Write-Host "API Token:"
Write-Host $env:ITALIAN_TUTOR_TOKEN
Write-Host ""
Write-Host "Stable mode: Windows SelectorEventLoopPolicy enabled through server_launcher.py"
Write-Host "Starting server..."
Write-Host ""

uv run python -m italian_agents.server_launcher --host 0.0.0.0 --port $Port --ssl-certfile "$CertFile" --ssl-keyfile "$KeyFile"
