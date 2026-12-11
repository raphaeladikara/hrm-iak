# Menjalankan API HRM di laptop dan membukanya ke internet lewat ngrok.
#   .\jalankan.ps1            API + ngrok (alamat publik dibagikan ke kelompok lain)
#   .\jalankan.ps1 -Lokal     API saja, hanya bisa dibuka dari laptop ini
#   .\jalankan.ps1 -Buka      sekalian buka dashboard di browser begitu siap
# Tekan Ctrl+C untuk berhenti. API dan ngrok ikut dimatikan.
param(
    [int]$Port = 5000,
    [switch]$Lokal,
    [switch]$Buka
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Pesan gagal yang mudah dibaca (tanpa jejak error PowerShell). Blok finally tetap berjalan.
function Gagal($pesan) {
    Write-Host ""
    Write-Host $pesan -ForegroundColor Red
    exit 1
}

$ProgressPreference = "SilentlyContinue"   # Invoke-WebRequest jauh lebih cepat tanpa progress bar
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$tools = Join-Path (Split-Path $PSScriptRoot -Parent) ".tools"

function Muat-Ulang-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# ---------- api\.env ----------
# Laptop baru cukup menempelkan DATABASE_URL dan DEMO_PASSWORD (minta ke Raphael lewat chat pribadi).
# JWT_SECRET dibuat acak otomatis. File .env tidak ikut ke GitHub.
function Baca-Env($kunci) {
    $b = Select-String -Path ".env" -Pattern "^$kunci=(.*)$" | Select-Object -First 1
    if ($b) { return $b.Matches[0].Groups[1].Value.Trim() } else { return "" }
}

function Tulis-Env($kunci, $nilai) {
    $path = (Resolve-Path ".env").Path
    $baris = [Collections.Generic.List[string]]([IO.File]::ReadAllLines($path))
    $ada = $false
    for ($i = 0; $i -lt $baris.Count; $i++) {
        if ($baris[$i].StartsWith("$kunci=")) { $baris[$i] = "$kunci=$nilai"; $ada = $true }
    }
    if (-not $ada) { $baris.Add("$kunci=$nilai") }
    [IO.File]::WriteAllLines($path, $baris, (New-Object Text.UTF8Encoding($false)))
}

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }

$url = Baca-Env "DATABASE_URL"
if (-not $url -or $url -match "PROJECT_REF") {
    Write-Host ""
    Write-Host "api\.env belum berisi alamat database. Tempel DATABASE_URL dari Raphael (diawali postgresql://)."
    do { $url = (Read-Host "DATABASE_URL").Trim() } while ($url -notmatch "^postgres(ql)?://\S+")
    Tulis-Env "DATABASE_URL" $url
}
if ((Baca-Env "JWT_SECRET").Length -lt 32) {
    $acak = New-Object byte[] 36
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($acak)
    Tulis-Env "JWT_SECRET" ([Convert]::ToBase64String($acak) -replace "[+/=]", "x")
}
if ((Baca-Env "DEMO_PASSWORD").Length -lt 8) {
    Write-Host ""
    Write-Host "Password akun demo (rina, teguh, lina, dimas, sari). Minta ke Raphael, minimal 8 karakter."
    do { $pw = (Read-Host "DEMO_PASSWORD").Trim() } while ($pw.Length -lt 8)
    Tulis-Env "DEMO_PASSWORD" $pw
}

# ---------- Python ----------
# Python 3.11 sampai 3.13. Versi lain belum dicoba dengan paket di requirements.txt.
function Cari-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "3.12", "3.11", "3.13") {
            & py "-$v" -c "import sys" 2>$null
            if ($LASTEXITCODE -eq 0) { return , @("py", "-$v") }
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") {
        $ver = & python -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($ver -in "3.11", "3.12", "3.13") { return , @("python") }
    }
    foreach ($v in "312", "311", "313") {
        $exe = Join-Path $env:LOCALAPPDATA "Programs\Python\Python$v\python.exe"
        if (Test-Path $exe) { return , @($exe) }
    }
    return $null
}

function Pasang-Python {
    Write-Host ""
    Write-Host "Python belum terpasang. Memasang Python 3.12 untuk akun Windows ini (sekali saja, 2-5 menit)..."
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        & winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        Muat-Ulang-Path
        if (Cari-Python) { return }
    }
    $exe = Join-Path $env:TEMP "python-3.12.10-amd64.exe"
    try {
        Invoke-WebRequest "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe" -OutFile $exe
    } catch {
        Gagal "Unduh Python gagal ($($_.Exception.Message)). Cek internet, atau pasang Python 3.12 dari python.org lalu jalankan lagi."
    }
    $p = Start-Process $exe -ArgumentList "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_launcher=1", "Include_test=0" -Wait -PassThru
    if ($p.ExitCode -ne 0) { Gagal "Pemasang Python berhenti dengan kode $($p.ExitCode). Pasang manual dari python.org lalu jalankan lagi." }
    Muat-Ulang-Path
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $py = Cari-Python
    if (-not $py) { Pasang-Python; $py = Cari-Python }
    if (-not $py) { Gagal "Python sudah dipasang tapi belum terbaca. Tutup jendela ini lalu jalankan lagi." }
    Write-Host "Membuat .venv dengan $($py -join ' ')..."
    if ($py.Count -gt 1) { & $py[0] $py[1] -m venv .venv } else { & $py[0] -m venv .venv }
    if ($LASTEXITCODE -ne 0) { Gagal "Gagal membuat .venv." }
}

# Pasang ulang paket kalau requirements.txt berubah sejak terakhir dipasang (atau pemasangan sebelumnya gagal).
$tanda = ".venv\requirements.sha256"
$hash = (Get-FileHash "requirements.txt" -Algorithm SHA256).Hash
if (-not (Test-Path $tanda) -or (Get-Content $tanda -Raw).Trim() -ne $hash) {
    Write-Host "Memasang paket dari requirements.txt (pertama kali bisa 1-2 menit)..."
    & .venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Gagal "Pemasangan paket gagal. Cek koneksi internet lalu jalankan lagi." }
    Set-Content $tanda $hash
}

# ---------- ngrok ----------
function Cari-Ngrok {
    $c = Get-Command ngrok -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $lokal = Join-Path $tools "ngrok.exe"
    if (Test-Path $lokal) { return $lokal }
    return $null
}

# Mengembalikan path ngrok yang siap dipakai, atau $null kalau tidak bisa (lalu lanjut mode lokal).
function Siapkan-Ngrok {
    $ngrok = Cari-Ngrok
    if (-not $ngrok) {
        Write-Host "ngrok belum ada. Mengunduh ngrok ke folder .tools (sekali saja)..."
        try {
            $zip = Join-Path $env:TEMP "ngrok-v3-windows-amd64.zip"
            Invoke-WebRequest "https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip" -OutFile $zip
            New-Item -ItemType Directory -Force $tools | Out-Null
            Expand-Archive $zip $tools -Force
        } catch {
            Write-Host "Unduh ngrok gagal: $($_.Exception.Message)" -ForegroundColor Yellow
        }
        $ngrok = Cari-Ngrok
        if (-not $ngrok) { return $null }
    }
    & $ngrok config check *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "ngrok butuh authtoken (gratis). Daftar atau masuk di https://dashboard.ngrok.com,"
        Write-Host "lalu salin dari menu Getting Started > Your Authtoken."
        $tok = (Read-Host "Tempel authtoken (kosongkan untuk lanjut tanpa ngrok)").Trim()
        if (-not $tok) { return $null }
        & $ngrok config add-authtoken $tok *> $null
        if ($LASTEXITCODE -ne 0) { Write-Host "ngrok menolak authtoken itu." -ForegroundColor Yellow; return $null }
    }
    if (Get-Process ngrok -ErrorAction SilentlyContinue) {
        Write-Host "ngrok sudah berjalan di laptop ini (akun gratis hanya boleh satu tunnel)." -ForegroundColor Yellow
        return $null
    }
    return $ngrok
}

# Port harus kosong. Kalau masih dipakai (misalnya jendela start sebelumnya belum ditutup),
# cek kesehatan di bawah bisa "berhasil" padahal yang menjawab API lama.
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Gagal "Port $Port sudah dipakai program lain (mungkin jendela start sebelumnya masih terbuka). Tutup dulu, atau jalankan: .\jalankan.ps1 -Port 5050"
}

$ngrokExe = $null
if (-not $Lokal) {
    $ngrokExe = Siapkan-Ngrok
    if (-not $ngrokExe) {
        Write-Host "Lanjut tanpa ngrok: dashboard tetap bisa dibuka di laptop ini, tapi kelompok lain belum bisa memanggil." -ForegroundColor Yellow
        $Lokal = [switch]$true
    }
}

# Domain ngrok bisa diisi di .env (NGROK_DOMAIN=nama.ngrok-free.dev).
# Kalau kosong, ngrok memakai domain gratis bawaan akun.
$domain = (Baca-Env "NGROK_DOMAIN") -replace "^https?://", "" -replace "/$", ""
# Tanpa domain tetap, alamat ngrok berganti tiap start dan kelompok lain harus diberi alamat baru.
if (-not $Lokal -and -not $domain) {
    Write-Host ""
    Write-Host "Supaya alamat HRM tidak berganti tiap start, pakai domain tetap gratis dari ngrok:"
    Write-Host "  https://dashboard.ngrok.com/domains  (contoh: nama-acak.ngrok-free.app)"
    $domain = ((Read-Host "Tempel domainnya (kosongkan untuk lewati)").Trim()) -replace "^https?://", "" -replace "/$", ""
    if ($domain) { Tulis-Env "NGROK_DOMAIN" $domain }
}

# Cek database dulu (maksimal 10 detik) supaya penyebab gagal langsung terlihat.
& .venv\Scripts\python.exe cli.py cek-db
if ($LASTEXITCODE -ne 0) { Gagal "Database belum tersambung. Baca pesan di atas. Kalau DATABASE_URL salah ketik, perbaiki di api\.env." }

# Akun demo dibuat sekali di database bersama. Yang sudah ada dilewati, jadi aman dijalankan tiap start.
& .venv\Scripts\python.exe cli.py akun-demo | Out-Null

# Laptop tidak boleh sleep selama API menyala, supaya kelompok lain tetap bisa memanggil.
Add-Type -Namespace Win32 -Name Daya -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[void][Win32.Daya]::SetThreadExecutionState([uint32]2147483649)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

$api = Start-Process -FilePath ".venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "main:create_app", "--factory", "--host", "127.0.0.1", "--port", "$Port" `
    -NoNewWindow -PassThru
$tunnel = $null

function Baca-Galat($err) {
    # Ambil pesan JSON {"error": {...}} dari API kalau ada.
    try { return (($err.ErrorDetails.Message | ConvertFrom-Json).error.message) } catch { return $null }
}

try {
    # Tunggu API siap dan pastikan database tersambung
    $siap = $false
    $galatDb = $null
    foreach ($i in 1..40) {
        Start-Sleep -Seconds 1
        if ($api.HasExited) { Gagal "API berhenti saat start. Cek pesan error di atas (biasanya isi api\.env yang salah)." }
        try {
            $h = Invoke-RestMethod "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 5
            Write-Host "API siap: status=$($h.status), database=$($h.database)"
            $siap = $true
            break
        } catch {
            # API sudah hidup tapi database menolak: tidak perlu menunggu 40 detik.
            if ($_.Exception.Response) {
                $galatDb = Baca-Galat $_
                if ($i -ge 3) { break }
            }
        }
    }
    if (-not $siap) {
        Write-Host ""
        if ($galatDb) {
            Write-Host "API menyala, tapi database Supabase tidak bisa dipakai: $galatDb"
        } else {
            Write-Host "API tidak menjawab /api/v1/health."
        }
        Gagal "API belum siap. Cek pesan di atas."
    }

    Write-Host ""
    Write-Host "Dashboard : http://127.0.0.1:$Port/"
    Write-Host "API docs  : http://127.0.0.1:$Port/docs"
    Write-Host "Demo banyak role sekaligus (sesi terpisah per alamat, buka di Chrome/Edge):"
    Write-Host "  http://sari.localhost:$Port   http://lina.localhost:$Port   http://dimas.localhost:$Port   http://rina.localhost:$Port"

    if (-not $Lokal) {
        $argNgrok = @("http", "$Port", "--log", "stdout", "--log-level", "warn")
        if ($domain) { $argNgrok += @("--url", "https://$domain") }
        $tunnel = Start-Process -FilePath $ngrokExe -ArgumentList $argNgrok -NoNewWindow -PassThru

        # Alamat publik dibaca dari API lokal ngrok (port 4040), juga dipakai halaman Koneksi modul.
        $publik = $null
        foreach ($i in 1..20) {
            Start-Sleep -Seconds 1
            if ($tunnel.HasExited) { Gagal "ngrok berhenti. Cek pesan di atas: domain NGROK_DOMAIN salah atau authtoken tidak cocok." }
            try {
                $t = Invoke-RestMethod "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2
                $publik = ($t.tunnels | Where-Object { $_.public_url -like "https://*" } | Select-Object -First 1).public_url
                if ($publik) { break }
            } catch { }
        }
        if (-not $publik) { Gagal "Tunnel ngrok tidak muncul setelah 20 detik." }

        Write-Host ""
        Write-Host "Alamat publik HRM: $publik"
        Write-Host "Buka http://127.0.0.1:$Port/koneksi (akun Admin sistem) untuk API key yang dibagikan ke Finance, CRM, dan SCM,"
        Write-Host "dan untuk mengisi alamat API Finance dan CRM."
    } else {
        Write-Host "Mode lokal: tanpa ngrok, kelompok lain tidak bisa memanggil API HRM."
    }

    if ($Buka) { Start-Process "http://127.0.0.1:$Port/" }
    Write-Host ""
    Write-Host "Tekan Ctrl+C atau tutup jendela ini untuk berhenti."
    Wait-Process -Id $api.Id
} finally {
    if ($tunnel -and -not $tunnel.HasExited) { Stop-Process -Id $tunnel.Id -Force }
    if (-not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    [void][Win32.Daya]::SetThreadExecutionState([uint32]2147483648)  # izinkan sleep lagi
    Write-Host "API dimatikan."
}
