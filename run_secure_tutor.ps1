param(
    [int]$Port = 8443
)

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host " Local Intelligent Italian Tutor Launcher" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

Set-Location -Path $PSScriptRoot

function Get-LocalIPv4 {
    try {
        $defaultRoute = Get-NetRoute -DestinationPrefix "0.0.0.0/0" |
            Sort-Object RouteMetric |
            Select-Object -First 1

        if ($null -ne $defaultRoute) {
            $ip = Get-NetIPAddress -InterfaceIndex $defaultRoute.InterfaceIndex -AddressFamily IPv4 |
                Where-Object {
                    $_.IPAddress -notlike "127.*" -and
                    $_.IPAddress -notlike "169.254.*"
                } |
                Select-Object -First 1

            if ($null -ne $ip) {
                return $ip.IPAddress
            }
        }
    } catch {}

    $fallbackIp = Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object {
            $_.IPAddress -notlike "127.*" -and
            $_.IPAddress -notlike "169.254.*"
        } |
        Select-Object -First 1

    if ($null -eq $fallbackIp) {
        throw "Could not detect local IPv4 address."
    }

    return $fallbackIp.IPAddress
}

$LocalIP = Get-LocalIPv4

$SecretsDir = Join-Path $PSScriptRoot ".secrets"
$TokenFile = Join-Path $SecretsDir "italian_tutor_token.txt"

if (!(Test-Path $SecretsDir)) {
    New-Item -ItemType Directory -Path $SecretsDir | Out-Null
}

if (!(Test-Path $TokenFile)) {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()

    $token = [Convert]::ToBase64String($bytes)
    $token = $token.TrimEnd("=").Replace("+", "-").Replace("/", "_")

    Set-Content -Path $TokenFile -Value $token -Encoding UTF8
} else {
    $token = (Get-Content -Path $TokenFile -Raw).Trim()
}

$mkcert = Get-Command mkcert -ErrorAction SilentlyContinue

if ($null -eq $mkcert) {
    Write-Host "mkcert not found." -ForegroundColor Red
    Write-Host "Install it with:" -ForegroundColor Yellow
    Write-Host "winget install FiloSottile.mkcert" -ForegroundColor Yellow
    exit 1
}

$CertDir = Join-Path $PSScriptRoot "certs"
$CertFile = Join-Path $CertDir "italian-tutor.pem"
$KeyFile = Join-Path $CertDir "italian-tutor-key.pem"
$LastIPFile = Join-Path $CertDir "last_ip.txt"

if (!(Test-Path $CertDir)) {
    New-Item -ItemType Directory -Path $CertDir | Out-Null
}

$NeedCert = $false

if (!(Test-Path $CertFile) -or !(Test-Path $KeyFile)) {
    $NeedCert = $true
}

if (Test-Path $LastIPFile) {
    $LastIP = (Get-Content -Path $LastIPFile -Raw).Trim()
    if ($LastIP -ne $LocalIP) {
        $NeedCert = $true
    }
} else {
    $NeedCert = $true
}

if ($NeedCert) {
    Write-Host "Generating HTTPS certificate for IP: $LocalIP" -ForegroundColor Yellow

    mkcert `
        -cert-file $CertFile `
        -key-file $KeyFile `
        localhost 127.0.0.1 $LocalIP

    Set-Content -Path $LastIPFile -Value $LocalIP -Encoding UTF8
}

$env:ITALIAN_TUTOR_TOKEN = $token
$env:ITALIAN_TUTOR_ALLOWED_ORIGINS = "https://localhost:$Port,https://127.0.0.1:$Port,https://$LocalIP`:$Port"

Write-Host ""
Write-Host "Server IP:     $LocalIP" -ForegroundColor Green
Write-Host "HTTPS Port:    $Port" -ForegroundColor Green
Write-Host ""
Write-Host "Laptop URL:    https://localhost:$Port/app/" -ForegroundColor Cyan
Write-Host "Phone URL:     https://$LocalIP`:$Port/app/" -ForegroundColor Cyan
Write-Host "API Docs:      https://localhost:$Port/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "API Token:" -ForegroundColor Yellow
Write-Host $token -ForegroundColor Yellow
Write-Host ""
Write-Host "On iPhone: open the Phone URL in Safari." -ForegroundColor White
Write-Host "To install: Safari → Share → Add to Home Screen." -ForegroundColor White
Write-Host ""
Write-Host "Starting server..." -ForegroundColor Green
Write-Host ""

uv run uvicorn italian_agents.api_server:app `
    --host 0.0.0.0 `
    --port $Port `
    --ssl-certfile $CertFile `
    --ssl-keyfile $KeyFile
