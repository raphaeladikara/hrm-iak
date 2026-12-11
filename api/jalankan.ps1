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

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ""
    Write-Host "File api\.env baru dibuat dari .env.example. Isi dulu tiga baris ini, lalu jalankan lagi:"
    Write-Host "  DATABASE_URL   alamat Supabase (Transaction pooler, port 6543)"
    Write-Host "  JWT_SECRET     kunci acak minimal 32 karakter"
    Write-Host "  DEMO_PASSWORD  password akun demo rina, teguh, lina, dimas, sari (sari juga Admin sistem)"
    Write-Host "Isinya minta ke Raphael lewat chat pribadi. File .env tidak ikut ke GitHub."
    Start-Process notepad.exe (Resolve-Path ".env")
    exit 1
}

$isi = Get-Content ".env" -Raw
if ($isi -match "PROJECT_REF" -or $isi -notmatch "(?m)^JWT_SECRET=\S{32,}") {
    Gagal "api\.env belum diisi: DATABASE_URL masih contoh atau JWT_SECRET kosong/terlalu pendek. Minta isinya ke Raphael."
}

# Cari Python 3.11 sampai 3.13. Versi lain belum dicoba dengan paket di requirements.txt.
function Cari-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "3.11", "3.12", "3.13") {
            & py "-$v" -c "import sys" 2>$null
            if ($LASTEXITCODE -eq 0) { return , @("py", "-$v") }
        }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $ver = & python -c "import sys; print('%d.%d' % sys.version_info[:2])"
        if ($ver -in "3.11", "3.12", "3.13") { return , @("python") }
    }
    Gagal "Python 3.11, 3.12, atau 3.13 belum terpasang. Pasang dari python.org atau: winget install Python.Python.3.12"
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $py = Cari-Python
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

# Mode lokal tidak ikut mengirim event ke kelompok lain. Pengiriman event cukup dari laptop yang
# menjalankan start.bat (ngrok), supaya event tidak dikirim dari banyak laptop sekaligus.
if ($Lokal) { $env:OUTBOX_OTOMATIS = "0" }

# Domain ngrok bisa diisi di .env (NGROK_DOMAIN=nama.ngrok-free.dev).
# Kalau kosong, ngrok memakai domain gratis bawaan akun.
$baris = Select-String -Path ".env" -Pattern '^NGROK_DOMAIN=(.*)$' | Select-Object -First 1
$domain = if ($baris) { $baris.Matches[0].Groups[1].Value.Trim() } else { "" }

# Port harus kosong. Kalau masih dipakai (misalnya jendela start sebelumnya belum ditutup),
# cek kesehatan di bawah bisa "berhasil" padahal yang menjawab API lama.
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Gagal "Port $Port sudah dipakai program lain (mungkin jendela start sebelumnya masih terbuka). Tutup dulu, atau jalankan: .\jalankan.ps1 -Port 5050"
}

if (-not $Lokal) {
    if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
        Gagal "ngrok belum terpasang. Jalankan: winget install ngrok.ngrok, buka jendela baru, lalu: ngrok config add-authtoken <token dari dashboard.ngrok.com>"
    }
    & ngrok config check *> $null
    if ($LASTEXITCODE -ne 0) {
        Gagal "Konfigurasi ngrok belum ada. Jalankan: ngrok config add-authtoken <token dari dashboard.ngrok.com>"
    }
    if (Get-Process ngrok -ErrorAction SilentlyContinue) {
        Gagal "ngrok sudah berjalan di laptop ini. Akun ngrok gratis hanya boleh satu tunnel; tutup ngrok yang lain dulu."
    }
}

# Cek database dulu (maksimal 10 detik) supaya penyebab gagal langsung terlihat.
& .venv\Scripts\python.exe cli.py cek-db
if ($LASTEXITCODE -ne 0) { Gagal "Database belum tersambung. Baca pesan di atas." }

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

    if (-not $Lokal) {
        $argNgrok = @("http", "$Port", "--log", "stdout", "--log-level", "warn")
        if ($domain) { $argNgrok += @("--url", "https://$domain") }
        $tunnel = Start-Process -FilePath (Get-Command ngrok).Source -ArgumentList $argNgrok -NoNewWindow -PassThru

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
        Write-Host "Bagikan ke kelompok CRM, SCM, dan Finance:"
        Write-Host "  Alamat API    : $publik/api/v1"
        Write-Host "  Minta token   : POST $publik/api/v1/auth/token"
        Write-Host "  Webhook event : POST $publik/api/v1/events"
        Write-Host "  Dokumentasi   : $publik/docs"
        Write-Host "Status koneksi ke modul lain: buka /koneksi dengan akun Admin sistem."
    } else {
        Write-Host "Mode lokal: tanpa ngrok dan tanpa mengirim event ke modul lain."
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
