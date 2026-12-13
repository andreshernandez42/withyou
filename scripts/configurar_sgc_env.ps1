# Ejecutar SOLO en su propio PC; no envíe nunca .env a terceros.
param([string]$Raiz = 'C:\dev\withyou')
$ErrorActionPreference = 'Stop'
$archivo = Join-Path $Raiz '.env'
$feed = Join-Path $Raiz 'sgc-feed\five_days_all.json'
if (!(Test-Path -LiteralPath $archivo)) { throw 'No existe .env. Conserve sus claves actuales.' }
if (!(Test-Path -LiteralPath $feed)) { throw 'No hay feed SGC: ejecute actualizar_sgc_windows.ps1.' }
$age = (Get-Date) - (Get-Item -LiteralPath $feed).LastWriteTime
if ($age.TotalMinutes -gt 60) { throw 'Feed con mas de 60 minutos; descargue una version reciente primero.' }
$respaldo = Join-Path $env:LOCALAPPDATA 'WithYou\Respaldos'
New-Item -ItemType Directory -Path $respaldo -Force | Out-Null
$salida = Join-Path $respaldo ('.env_sgc_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.bak')
Copy-Item -LiteralPath $archivo -Destination $salida
$texto = Get-Content -LiteralPath $archivo -Raw -Encoding UTF8
$variables = [ordered]@{
    SGC_SOURCE = 'local_file'
    SGC_POLL_ENABLED = 'true'
    SGC_ALERTS_ENABLED = 'false'
    SGC_POLL_INTERVAL_SECONDS = '120'
    SGC_FILE_PATH = '/app/sgc-feed/five_days_all.json'
    SGC_FILE_MAX_AGE_MINUTES = '60'
}
foreach ($kv in $variables.GetEnumerator()) {
    $patron = '(?m)^' + [regex]::Escape($kv.Key) + '=.*$'
    $matches = [regex]::Matches($texto,$patron)
    if ($matches.Count -gt 1) { throw "Variable duplicada: $($kv.Key). Corrija manualmente." }
    $linea = $kv.Key + '=' + $kv.Value
    if ($matches.Count -eq 1) { $texto = [regex]::Replace($texto,$patron,$linea) }
    else { $texto = $texto.TrimEnd([char[]]@([char]10,[char]13)) + "`r`n" + $linea + "`r`n" }
}
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($archivo,$texto,$utf8)
Write-Host 'Configuracion de SGC aplicada (alertas automaticas DESACTIVADAS).' -ForegroundColor Green
Write-Host 'Respaldo privado creado en su equipo.'
