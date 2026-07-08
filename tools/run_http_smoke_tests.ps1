param(
    [string]$BaseUrl = "https://localhost:8443",
    [string]$Token = $env:ITALIAN_TUTOR_TOKEN
)

Write-Host ""
Write-Host "============================================"
Write-Host " Local Tutor HTTP Smoke Tests - curl mode"
Write-Host "============================================"
Write-Host ""

if (!$Token -or $Token -eq "PASTE_TOKEN_PRINTED_BY_SERVER") {
    Write-Host "Missing real API token." -ForegroundColor Red
    Write-Host ""
    Write-Host "Start the server first, copy the API Token printed by the server, then run:" -ForegroundColor Yellow
    Write-Host 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_http_smoke_tests.ps1 -Token "REAL_TOKEN_HERE"'
    exit 1
}

$Curl = Get-Command curl.exe -ErrorAction SilentlyContinue
if (!$Curl) {
    Write-Host "curl.exe was not found. Windows 10/11 normally includes it." -ForegroundColor Red
    exit 1
}

$Results = New-Object System.Collections.Generic.List[Object]

function Add-Result {
    param(
        [string]$Method,
        [string]$Path,
        [bool]$Ok,
        [string]$Status,
        [string]$Message
    )
    $script:Results.Add([PSCustomObject]@{
        Path=$Path
        Method=$Method
        Ok=$Ok
        Status=$Status
        Message=$Message
    }) | Out-Null
}

function Invoke-CurlSmoke {
    param(
        [string]$Method,
        [string]$Path,
        [bool]$Auth = $true,
        [string]$Body = ""
    )

    $Url = "$BaseUrl$Path"
    $OutputFile = Join-Path $env:TEMP ("local_tutor_http_smoke_output_" + [Guid]::NewGuid().ToString("N") + ".json")
    $BodyFile = Join-Path $env:TEMP ("local_tutor_http_smoke_body_" + [Guid]::NewGuid().ToString("N") + ".json")

    $Args = @(
        "-k",
        "--http1.1",
        "--silent",
        "--show-error",
        "--location",
        "--connect-timeout", "10",
        "--max-time", "60",
        "-o", $OutputFile,
        "-w", "%{http_code}",
        "-H", "Connection: close",
        "-X", $Method
    )

    if ($Auth) {
        $Args += @("-H", "X-App-Token: $Token")
    }

    if ($Body -and $Body.Trim().Length -gt 0) {
        # Write JSON to a temp file. This avoids PowerShell quote escaping issues with curl.exe.
        Set-Content -Path $BodyFile -Value $Body -Encoding UTF8
        $Args += @("-H", "Content-Type: application/json", "--data-binary", "@$BodyFile")
    }

    $Args += @($Url)

    try {
        $Status = & curl.exe @Args
        $ExitCode = $LASTEXITCODE
        $Content = ""

        if (Test-Path $OutputFile) {
            $Content = Get-Content -Path $OutputFile -Raw -ErrorAction SilentlyContinue
        }

        $Ok = (
            $ExitCode -eq 0 -and
            $Status -match "^\d{3}$" -and
            [int]$Status -ge 200 -and
            [int]$Status -lt 300
        )

        if ($Ok) {
            Write-Host "[OK] $Method $Path ($Status)" -ForegroundColor Green
            Add-Result $Method $Path $true $Status "OK"
        } else {
            $Short = ($Content | Out-String).Trim()
            if ($Short.Length -gt 240) { $Short = $Short.Substring(0,240) + "..." }
            Write-Host "[FAIL] $Method $Path ($Status) curl_exit=$ExitCode $Short" -ForegroundColor Red
            Add-Result $Method $Path $false "$Status" "curl_exit=$ExitCode $Short"
        }
    }
    catch {
        Write-Host "[FAIL] $Method $Path :: $($_.Exception.Message)" -ForegroundColor Red
        Add-Result $Method $Path $false "EXCEPTION" $_.Exception.Message
    }
    finally {
        Remove-Item $OutputFile -Force -ErrorAction SilentlyContinue
        Remove-Item $BodyFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "Base URL: $BaseUrl"
Write-Host "Token length: $($Token.Length)"
Write-Host ""

Invoke-CurlSmoke "GET" "/health" $false
Invoke-CurlSmoke "GET" "/version" $true
Invoke-CurlSmoke "GET" "/settings" $true
Invoke-CurlSmoke "GET" "/dashboard/quick" $true
Invoke-CurlSmoke "GET" "/qa/self-test" $true
Invoke-CurlSmoke "GET" "/data/health" $true
Invoke-CurlSmoke "GET" "/knowledge/summary" $true
Invoke-CurlSmoke "GET" "/vector/summary" $true
Invoke-CurlSmoke "GET" "/road-signs/dashboard" $true
Invoke-CurlSmoke "GET" "/journey/dashboard" $true
Invoke-CurlSmoke "GET" "/charts/dashboard" $true
Invoke-CurlSmoke "GET" "/migration/status" $true
Invoke-CurlSmoke "GET" "/qa/errors" $true

Invoke-CurlSmoke "POST" "/smart-session/start" $true '{"topic":"http smoke test"}'
Invoke-CurlSmoke "POST" "/pronunciation/check" $true '{"expected_sentence":"Devo dare precedenza a destra.","transcript":"devo dare precedenza a destra"}'

$Failed = @($Results | Where-Object { -not $_.Ok })

Write-Host ""
Write-Host "============================================"
Write-Host " HTTP Smoke Test Summary"
Write-Host "============================================"
Write-Host "Passed: $($Results.Count - $Failed.Count)"
Write-Host "Failed: $($Failed.Count)"

$OutDir = Join-Path (Get-Location) "outputs"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutPath = Join-Path $OutDir "http_smoke_test_$Stamp.json"
$Results | ConvertTo-Json -Depth 5 | Set-Content -Path $OutPath -Encoding UTF8

Write-Host "Saved report: $OutPath"

if ($Failed.Count -gt 0) {
    Write-Host ""
    Write-Host "Failed endpoints:" -ForegroundColor Red
    $Failed | Format-Table -AutoSize
    Write-Host ""
    Write-Host "Checks:" -ForegroundColor Yellow
    Write-Host "1. Server must be running in another PowerShell window."
    Write-Host "2. Use the real token printed by the server."
    Write-Host "3. Test manually: curl.exe -k https://localhost:8443/health"
    exit 1
}

Write-Host ""
Write-Host "All HTTP smoke tests passed." -ForegroundColor Green
