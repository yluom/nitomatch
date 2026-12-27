# Remet les videos et les donnees de test en place. A lancer depuis n'importe ou :
#   powershell -ExecutionPolicy Bypass -File handoff\restaurer.ps1
# Prerequis : GitHub CLI connecte (gh auth login). Rien d'existant n'est ecrase.
param([string]$Racine = $HOME, [string]$Source = "")
$ErrorActionPreference = "Stop"
$tmp = Join-Path $Racine "nitomatch-test-data"
if ($Source) { $tmp = $Source }
else {
    gh release download test-data-v1 -R yluom/nitomatch -D $tmp --skip-existing
    if ($LASTEXITCODE -ne 0) { throw "Le telechargement a echoue." }
}
foreach ($l in Get-Content (Join-Path $tmp "SHA256SUMS.txt")) {
    $h, $n = $l -split " \*", 2
    if ((Get-FileHash (Join-Path $tmp $n) -Algorithm SHA256).Hash -ne $h) { throw "Fichier abime : $n" }
}
$labo = Join-Path $Racine "nitomatch-rapide"
$jobs = Join-Path $Racine "nitomatch\data\table_tennis"
$ids = @{ "match-1" = "32838f1f99c8"; "match-2" = "e27af07377f4"; "match-3" = "49ffa71c5385" }
if (Test-Path (Join-Path $labo "labo")) { throw "Deja present : $labo\labo" }
foreach ($id in $ids.Values) { if (Test-Path (Join-Path $jobs $id)) { throw "Deja present : $jobs\$id" } }
New-Item -ItemType Directory -Force $labo, $jobs | Out-Null
Expand-Archive (Join-Path $tmp "donnees.zip") $labo
foreach ($m in $ids.Keys) {
    Move-Item (Join-Path $labo "data\table_tennis\$($ids[$m])") $jobs
    Copy-Item (Join-Path $tmp "$m.mp4") (Join-Path $jobs "$($ids[$m])\input.mp4")
}
Remove-Item (Join-Path $labo "data") -Recurse
foreach ($c in "a", "b") { Copy-Item (Join-Path $tmp "extrait-$c.mp4") (Join-Path $labo "labo\ev\$c.mp4") }
# Les scripts citent C:/Users/MOI : on y met le vrai dossier.
$utf8 = New-Object System.Text.UTF8Encoding $false
$moi = Split-Path $HOME -Leaf
Get-ChildItem $labo -Recurse -File -Include *.py, *.sh, *.txt, *.json | ForEach-Object {
    $t = [IO.File]::ReadAllText($_.FullName, $utf8)
    if ($t.Contains("Users/MOI") -or $t.Contains("Users\MOI")) {
        $t = $t.Replace("Users/MOI", "Users/$moi").Replace("Users\MOI", "Users\$moi")
        [IO.File]::WriteAllText($_.FullName, $t, $utf8)
    }
}
Write-Host "Pret : $labo et $jobs"
