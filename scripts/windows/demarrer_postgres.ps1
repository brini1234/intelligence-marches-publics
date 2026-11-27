# Démarre le serveur PostgreSQL 16 portable (Windows, sans service ni droits
# administrateur) s'il ne tourne pas déjà. Idempotent : sans effet si le
# serveur accepte déjà les connexions.
#
# Sur cette machine, PostgreSQL est installé en mode portable dans
# %USERPROFILE%\pgsql16 (l'installeur officiel exige une élévation UAC) :
# aucun service Windows ne le relance après un redémarrage du PC.
#
# Usage :
#   powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
# Variables optionnelles : PGSQL_BIN, PGSQL_DATA (chemins par défaut ci-dessous),
# PGPORT (5432 par défaut ; doit correspondre au port du postgresql.conf de PGSQL_DATA).

$bin  = if ($env:PGSQL_BIN)  { $env:PGSQL_BIN }  else { Join-Path $env:USERPROFILE "pgsql16\extracted\pgsql\bin" }
$data = if ($env:PGSQL_DATA) { $env:PGSQL_DATA } else { Join-Path $env:USERPROFILE "pgsql16\data" }
$log  = Join-Path (Split-Path $data -Parent) "logfile.log"
$port = if ($env:PGPORT) { $env:PGPORT } else { "5432" }

& (Join-Path $bin "pg_isready.exe") -h localhost -p $port -q
if ($LASTEXITCODE -eq 0) {
    Write-Output "PostgreSQL accepte déjà les connexions sur localhost:$port."
    exit 0
}

Write-Output "Démarrage de PostgreSQL ($data) ..."
& (Join-Path $bin "pg_ctl.exe") start -D $data -l $log -w -t 60
if ($LASTEXITCODE -ne 0) {
    Write-Output "Échec du démarrage — voir le journal : $log"
    exit 1
}
& (Join-Path $bin "pg_isready.exe") -h localhost -p $port
