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
    throw "File .env belum ada. Salin .env.example menjadi .env lalu isi DATABASE_URL dan JWT_SECRET."
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Membuat .venv dan memasang paket..."
    py -3.11 -m venv .venv
    & .venv\Scripts\python.exe -m pip install -q -r requirements.txt
}

# Domain ngrok bisa diisi di .env (NGROK_DOMAIN=nama.ngrok-free.dev).
# Kalau kosong, ngrok memakai domain gratis bawaan akun.
$baris = Select-String -Path ".env" -Pattern '^NGROK_DOMAIN=(.*)$' | Select-Object -First 1
$domain = if ($baris) { $baris.Matches[0].Groups[1].Value.Trim() } else { "" }

# Laptop tidak boleh sleep selama API menyala, supaya kelompok lain tetap bisa memanggil.
Add-Type -Namespace Win32 -Name Daya -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[void][Win32.Daya]::SetThreadExecutionState([uint32]2147483649)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

$api = Start-Process -FilePath ".venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "$Port" `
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
