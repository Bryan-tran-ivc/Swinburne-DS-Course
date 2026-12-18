<# : batch part. PowerShell reads this block as a comment; cmd runs it.
@echo off
rem FraudLens start-up. Double-click this file (Windows).
rem  1. Asks whether to turn on Lens (the AI chatbot; needs the NVIDIA GPU).
rem  2. Opens the back end and the front end in their own windows.
rem  3. Waits for Lens, signs in, loads every model once ("Compare all models"; nothing is saved)
rem     and asks Lens one question, so nothing is slow during a demo.
rem  4. Opens the app in the browser. Close the two server windows to stop FraudLens.
title FraudLens
choice /c YN /m "Turn on Lens, the AI chatbot (needs the NVIDIA GPU)"
if errorlevel 2 (set "FRAUDLENS_NOLENS=1") else (set "FRAUDLENS_NOLENS=0")
powershell -NoProfile -ExecutionPolicy Bypass -Command "$root = '%~dp0'; Invoke-Expression ([IO.File]::ReadAllText('%~f0'))"
echo.
pause
exit /b
#>

# ---- PowerShell part ------------------------------------------------------------------------
$NoLens = $env:FRAUDLENS_NOLENS -eq '1'
$ErrorActionPreference = 'Stop'
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$api = 'http://localhost:8000'
$app = 'http://localhost:5173'

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }

# ---- Checks before starting -----------------------------------------------------------------
if (-not (Test-Path $python)) { throw "Back-end Python not found at $python. Follow README section 2 first." }
foreach ($port in 8000, 5173) {
  if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $port is already in use. Stop the running FraudLens servers first."
  }
}
$freeGb = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
if (-not $NoLens -and $freeGb -lt 6) {
  Write-Host ("Only {0:N1} GB of memory is free. Lens may fail to load; close Discord, browsers and other heavy apps." -f $freeGb) -ForegroundColor Yellow
  if ((Read-Host 'Continue anyway? (y/n)') -ne 'y') { exit 1 }
}

# ---- Install packages added since the last start (e.g. after pulling a teammate's change) ---
# npm rewrites node_modules\.package-lock.json on every install, so an older copy means the
# project's package-lock.json changed since then.
$installed = Join-Path $frontend 'node_modules\.package-lock.json'
if (-not (Test-Path $installed) -or (Get-Item (Join-Path $frontend 'package-lock.json')).LastWriteTime -gt (Get-Item $installed).LastWriteTime) {
  Write-Step 'Installing front-end packages (package-lock.json changed)'
  Push-Location $frontend
  try { npm install; if ($LASTEXITCODE) { throw 'npm install failed; see the messages above.' } } finally { Pop-Location }
}
# The same for the back end: a stamp file records when requirements.txt was last installed.
$requirements = Join-Path $backend 'requirements.txt'
$stamp = Join-Path $backend '.venv\.fraudlens-requirements-installed'
if (-not (Test-Path $stamp) -or (Get-Item $requirements).LastWriteTime -gt (Get-Item $stamp).LastWriteTime) {
  Write-Step 'Checking back-end packages (requirements.txt changed)'
  & $python -m pip install --quiet --disable-pip-version-check -r $requirements
  if ($LASTEXITCODE) { throw 'pip install failed; see the messages above.' }
  Set-Content $stamp (Get-Date -Format o)
}

# ---- Start the servers (they inherit this window's environment, e.g. FRAUDLENS_DB_SCHEMA) ---
Write-Step 'Starting the back end and the front end in their own windows'
$assistant = if ($NoLens) { 'off' } else { 'on' }
Start-Process powershell -WorkingDirectory $backend -ArgumentList '-NoExit', '-Command',
  "`$env:FRAUDLENS_ASSISTANT='$assistant'; `$host.UI.RawUI.WindowTitle='FraudLens back end'; & '$python' -m uvicorn app.main:app --port 8000"
Start-Process powershell -WorkingDirectory $frontend -ArgumentList '-NoExit', '-Command',
  "`$host.UI.RawUI.WindowTitle='FraudLens front end'; npm run dev"

# ---- Wait until both answer and Lens has loaded ---------------------------------------------
Write-Step ('Waiting for the back end' + $(if ($NoLens) { '' } else { ' and Lens (up to 5 minutes)' }))
$health = $null
$deadline = (Get-Date).AddMinutes(5)
while ((Get-Date) -lt $deadline) {
  try { $health = Invoke-RestMethod "$api/api/health" -TimeoutSec 5 } catch { $health = $null }
  if ($health -and ($NoLens -or $health.assistant -in 'ready', 'failed')) { break }
  Start-Sleep -Seconds 3
}
if (-not $health) { throw 'The back end did not start. Check the "FraudLens back end" window.' }
if (-not $NoLens) {
  if ($health.assistant -eq 'ready') { Write-Host 'Lens is ready.' -ForegroundColor Green }
  else { Write-Host "Lens is '$($health.assistant)'. See the back-end window; usually memory ran out." -ForegroundColor Yellow }
}
$deadline = (Get-Date).AddMinutes(2)
while ((Get-Date) -lt $deadline) {
  try { Invoke-WebRequest $app -UseBasicParsing -TimeoutSec 5 | Out-Null; break } catch { Start-Sleep -Seconds 2 }
}

# ---- Sign in (the warm-up calls need a session) ---------------------------------------------
Write-Step 'Signing in to warm up the models'
$user = if ($env:FRAUDLENS_DEMO_USER) { $env:FRAUDLENS_DEMO_USER } else { Read-Host 'Username' }
$plain = $env:FRAUDLENS_DEMO_PASSWORD
if (-not $plain) {
  $secure = Read-Host 'Password' -AsSecureString
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
$body = @{ username = $user; password = $plain } | ConvertTo-Json
$plain = $null
try {
  Invoke-RestMethod "$api/api/auth/login" -Method Post -ContentType 'application/json' -Body $body -SessionVariable session | Out-Null
} catch {
  throw "Sign-in failed: $($_.Exception.Message)"
}

# ---- Load every model once ------------------------------------------------------------------
Write-Step 'Loading every model (Compare all models once per dataset; nothing is saved)'
$datasets = (Invoke-RestMethod "$api/api/datasets" -WebSession $session).datasets
foreach ($d in $datasets) {
  try {
    $sample = (Invoke-RestMethod "$api/api/datasets/$($d.key)/samples?limit=1" -WebSession $session).items[0]
    $compare = @{ dataset = $d.key; base_sample_id = $sample.sample_id } | ConvertTo-Json
    $timer = [Diagnostics.Stopwatch]::StartNew()
    Invoke-RestMethod "$api/api/predictions/compare" -Method Post -ContentType 'application/json' -Body $compare -WebSession $session | Out-Null
    Write-Host ("  {0,-34} ready in {1,5:N1} s" -f $d.name, $timer.Elapsed.TotalSeconds) -ForegroundColor Green
  } catch {
    Write-Host ("  {0,-34} FAILED: {1}" -f $d.name, $_.Exception.Message) -ForegroundColor Red
  }
}

# ---- First Lens answer ----------------------------------------------------------------------
if (-not $NoLens -and $health.assistant -eq 'ready') {
  Write-Step 'Asking Lens a first question'
  try {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $chat = @{ prediction_id = $null; message = 'What is phishing?' } | ConvertTo-Json
    $reply = Invoke-RestMethod "$api/api/assistant/chat" -Method Post -ContentType 'application/json' -Body $chat -WebSession $session -TimeoutSec 90
    Write-Host ("  Lens answered in {0:N1} s: {1}" -f $timer.Elapsed.TotalSeconds, ($reply.answer -replace '\s+', ' ').Substring(0, [Math]::Min(100, $reply.answer.Length))) -ForegroundColor Green
  } catch {
    Write-Host "  Lens did not answer: $($_.Exception.Message)" -ForegroundColor Yellow
  }
}

Invoke-RestMethod "$api/api/auth/logout" -Method Post -WebSession $session | Out-Null
Write-Step "FraudLens is ready at $app"
Start-Process $app
