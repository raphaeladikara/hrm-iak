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

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ""
    Write-Host "File api\.env baru dibuat dari .env.example. Isi dulu tiga baris ini, lalu jalankan lagi:"
    Write-Host "  DATABASE_URL   alamat Supabase (Transaction pooler, port 6543)"
    Write-Host "  JWT_SECRET     kunci acak minimal 32 karakter"
    Write-Host "  DEMO_PASSWORD  password akun demo rina, teguh, lina, dimas, sari"
    Write-Host "Isinya minta ke Raphael lewat chat pribadi. File .env tidak ikut ke GitHub."
    Start-Process notepad.exe (Resolve-Path ".env")
    exit 1
}

$isi = Get-Content ".env" -Raw
if ($isi -match "PROJECT_REF" -or $isi -notmatch "(?m)^JWT_SECRET=\S{32,}") {
    throw "api\.env belum diisi: DATABASE_URL masih contoh atau JWT_SECRET kosong/terlalu pendek. Minta isinya ke Raphael."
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
    throw "Python 3.11, 3.12, atau 3.13 belum terpasang. Pasang dari python.org atau: winget install Python.Python.3.12"
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $py = Cari-Python
    Write-Host "Membuat .venv dengan $($py -join ' ')..."
    if ($py.Count -gt 1) { & $py[0] $py[1] -m venv .venv } else { & $py[0] -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw "Gagal membuat .venv." }
}

# Pasang ulang paket kalau requirements.txt berubah sejak terakhir dipasang (atau pemasangan sebelumnya gagal).
$tanda = ".venv\requirements.sha256"
$hash = (Get-FileHash "requirements.txt" -Algorithm SHA256).Hash
if (-not (Test-Path $tanda) -or (Get-Content $tanda -Raw).Trim() -ne $hash) {
    Write-Host "Memasang paket dari requirements.txt (pertama kali bisa 1-2 menit)..."
    & .venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Pemasangan paket gagal. Cek koneksi internet lalu jalankan lagi." }
    Set-Content $tanda $hash
}

# Mode lokal tidak ikut mengirim event ke kelompok lain. Pengiriman event cukup dari laptop yang
# menjalankan start.bat (ngrok), supaya event tidak dikirim dari banyak laptop sekaligus.
if ($Lokal) { $env:OUTBOX_OTOMATIS = "0" }

# Domain ngrok bisa diisi di .env (NGROK_DOMAIN=nama.ngrok-free.dev).
# Kalau kosong, ngrok memakai domain gratis bawaan akun.
$baris = Select-String -Path ".env" -Pattern '^NGROK_DOMAIN=(.*)$' | Select-Object -First 1
$domain = if ($baris) { $baris.Matches[0].Groups[1].Value.Trim() } else { "" }

# Laptop tidak boleh sleep selama API menyala, supaya kelompok lain tetap bisa memanggil.
Add-Type -Namespace Win32 -Name Daya -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[void][Win32.Daya]::SetThreadExecutionState([uint32]2147483649)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

$api = Start-Process -FilePath ".venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "main:create_app", "--factory", "--host", "127.0.0.1", "--port", "$Port" `
    -NoNewWindow -PassThru

try {
    # Tunggu API siap dan pastikan database tersambung
    $siap = $false
    foreach ($i in 1..30) {
        Start-Sleep -Seconds 1
        try {
            $h = Invoke-RestMethod "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 5
            Write-Host "API siap: status=$($h.status), database=$($h.database)"
            $siap = $true
            break
        } catch { }
        if ($api.HasExited) { throw "API berhenti saat start. Cek pesan error di atas." }
    }
    if (-not $siap) { throw "API tidak menjawab /api/v1/health setelah 30 detik." }

    Write-Host "Dashboard : http://127.0.0.1:$Port/"
    Write-Host "API docs  : http://127.0.0.1:$Port/docs"
    if ($Buka) { Start-Process "http://127.0.0.1:$Port/" }

    if ($Lokal) {
        Write-Host "Mode lokal. Tekan Ctrl+C untuk berhenti."
        Wait-Process -Id $api.Id
    } else {
        if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
            throw "ngrok belum terpasang. Jalankan: winget install ngrok.ngrok, lalu ngrok config add-authtoken <token>"
        }
        Write-Host "Membuka tunnel ngrok. Alamat publik tampil di baris 'Forwarding'."
        if ($domain) {
            ngrok http $Port --url "https://$domain"
        } else {
            ngrok http $Port
        }
    }
} finally {
    if (-not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    [void][Win32.Daya]::SetThreadExecutionState([uint32]2147483648)  # izinkan sleep lagi
    Write-Host "API dimatikan."
}
