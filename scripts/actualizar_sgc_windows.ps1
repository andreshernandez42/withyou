# WithYou: descarga una copia publica del catalogo SGC desde Windows.
# NO genera alertas; preserva el archivo previo si falla la descarga.
# Programar solo si el SGC autoriza el consumo automatizado de este feed.
param([string]$Raiz = 'C:\dev\withyou')
$ErrorActionPreference = 'Stop'
$carpeta = Join-Path $Raiz 'sgc-feed'
New-Item -ItemType Directory -Force -Path $carpeta | Out-Null
$url = 'https://archive.sgc.gov.co/feed/v1.0.1/summary/five_days_all.json'
$tmp = Join-Path $carpeta ('sgc_' + [guid]::NewGuid().ToString('N') + '.tmp')
$dest = Join-Path $carpeta 'five_days_all.json'
try {
    Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 40 -OutFile $tmp
    if ((Get-Item $tmp).Length -gt 12MB) { throw 'El archivo excede el limite admitido.' }
    $json = Get-Content -Raw -Encoding UTF8 $tmp | ConvertFrom-Json
    if ($json.type -ne 'FeatureCollection' -or $null -eq $json.features) {
        throw 'La respuesta no contiene FeatureCollection/features.'
    }
    if ($json.features.Count -gt 5000) { throw 'Demasiados eventos.' }
    # Al menos un evento debe identificarse como sismo con fecha.
    if ($json.features.Count -gt 0 -and
        @($json.features | Where-Object { $_.properties.type -eq 'earthquake' -and $_.properties.utcTime }).Count -eq 0) {
        throw 'No se encontraron sismos con hora verificable.'
    }
    Move-Item -LiteralPath $tmp -Destination $dest -Force
    Write-Host "SGC OK: $($json.features.Count) registros; $((Get-Date).ToString('s')); $dest" -ForegroundColor Green
} catch {
    Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
    Write-Error "Actualizacion fallida; se conserva el feed anterior. $($_.Exception.Message)"
    exit 1
}
