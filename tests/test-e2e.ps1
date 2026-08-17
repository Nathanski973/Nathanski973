# Test de bout en bout des scripts 2-ranger.ps1 et 4-doublons.ps1.
# Astuce : les scripts appellent Assert-Windows, on en fabrique une copie
# neutralisee pour pouvoir les executer ici sous Linux. La logique testee
# (planification, deplacement, annulation, hachage) est identique.

$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot '..' 'scripts'
$bac = Join-Path ([System.IO.Path]::GetTempPath()) ('e2e-' + [guid]::NewGuid().ToString('N'))
$copie = Join-Path $bac '_scripts'

New-Item -ItemType Directory -Path $copie -Force | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $copie -Recurse -Force

foreach ($script in @('2-ranger.ps1', '4-doublons.ps1')) {
    $chemin = Join-Path $copie $script
    (Get-Content -LiteralPath $chemin -Raw) -replace '(?m)^Assert-Windows\r?$', '' |
        Set-Content -LiteralPath $chemin -NoNewline
}

$echecs = 0
function Verifier {
    param([string]$Nom, $Obtenu, $Attendu)
    if ("$Obtenu" -eq "$Attendu") { Write-Host ("  OK    {0}  =>  {1}" -f $Nom, $Obtenu) }
    else { Write-Host ("  ECHEC {0}  =>  obtenu [{1}] attendu [{2}]" -f $Nom, $Obtenu, $Attendu); $script:echecs++ }
}

# Read-Host ne lit l'entree standard que dans un processus a part entiere :
# on lance donc chaque script confirme dans un pwsh enfant, avec un fichier
# de reponses en entree. C'est aussi la facon la plus fidele de reproduire
# ce que fera l'utilisateur.
function Invoke-Confirme {
    param([string]$Script, [string[]]$Arguments = @(), [string]$Reponse = 'o')

    $moteur = if ($PSVersionTable.PSEdition -eq 'Core') { 'pwsh' } else { 'powershell' }

    $entree = Join-Path $bac 'reponse.txt'
    $sortie = Join-Path $bac 'sortie.txt'
    Set-Content -LiteralPath $entree -Value $Reponse

    Start-Process -FilePath $moteur `
                  -ArgumentList (@('-NoProfile', '-File', $Script) + $Arguments) `
                  -RedirectStandardInput $entree `
                  -RedirectStandardOutput $sortie `
                  -NoNewWindow -Wait | Out-Null

    return (Get-Content -LiteralPath $sortie -Raw -ErrorAction SilentlyContinue)
}

# =====================================================================
Write-Host "`n########## 2-ranger.ps1 ##########"
# =====================================================================

$vrac = Join-Path $bac 'Telechargements'
New-Item -ItemType Directory -Path $vrac -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $vrac 'MonDossierPerso') -Force | Out-Null

Set-Content -LiteralPath (Join-Path $vrac 'photo.jpg')        -Value 'img'
Set-Content -LiteralPath (Join-Path $vrac 'vacances.JPEG')    -Value 'img'
Set-Content -LiteralPath (Join-Path $vrac 'facture.pdf')      -Value 'pdf'
Set-Content -LiteralPath (Join-Path $vrac 'budget.xlsx')      -Value 'xls'
Set-Content -LiteralPath (Join-Path $vrac 'film.mp4')         -Value 'vid'
Set-Content -LiteralPath (Join-Path $vrac 'script.py')        -Value 'code'
Set-Content -LiteralPath (Join-Path $vrac 'truc.zzz')         -Value 'divers'
Set-Content -LiteralPath (Join-Path $vrac 'raccourci.lnk')    -Value 'lnk'
Set-Content -LiteralPath (Join-Path $vrac 'desktop.ini')      -Value 'ini'
Set-Content -LiteralPath (Join-Path $vrac 'MonDossierPerso/intouchable.txt') -Value 'ne pas bouger'

$avant = @(Get-ChildItem -LiteralPath $vrac -File).Count
Verifier 'fichiers au depart' $avant 9

# --- Simulation : rien ne doit bouger -------------------------------
& (Join-Path $copie '2-ranger.ps1') -Dossiers $vrac | Out-Null
Verifier 'simulation ne deplace rien' (@(Get-ChildItem -LiteralPath $vrac -File).Count) 9
Verifier 'simulation ne cree pas de dossier' (@(Get-ChildItem -LiteralPath $vrac -Directory).Count) 1

# --- Execution reelle ------------------------------------------------
Invoke-Confirme -Script (Join-Path $copie '2-ranger.ps1') -Arguments @('-Dossiers', $vrac, '-Executer') | Out-Null

Verifier 'Images/photo.jpg'      (Test-Path (Join-Path $vrac 'Images/photo.jpg'))       'True'
Verifier 'Images/vacances.JPEG'  (Test-Path (Join-Path $vrac 'Images/vacances.JPEG'))   'True'
Verifier 'PDF/facture.pdf'       (Test-Path (Join-Path $vrac 'PDF/facture.pdf'))        'True'
Verifier 'Tableurs/budget.xlsx'  (Test-Path (Join-Path $vrac 'Tableurs/budget.xlsx'))   'True'
Verifier 'Videos/film.mp4'       (Test-Path (Join-Path $vrac 'Videos/film.mp4'))        'True'
Verifier 'Code/script.py'        (Test-Path (Join-Path $vrac 'Code/script.py'))         'True'
Verifier 'Divers/truc.zzz'       (Test-Path (Join-Path $vrac 'Divers/truc.zzz'))        'True'

Verifier 'raccourci reste en place' (Test-Path (Join-Path $vrac 'raccourci.lnk')) 'True'
Verifier 'desktop.ini reste'        (Test-Path (Join-Path $vrac 'desktop.ini'))   'True'
Verifier 'sous-dossier intact'      (Test-Path (Join-Path $vrac 'MonDossierPerso/intouchable.txt')) 'True'
Verifier 'plus rien en vrac'        (@(Get-ChildItem -LiteralPath $vrac -File).Count) 2

# --- Idempotence : un second passage ne doit rien trouver ------------
& (Join-Path $copie '2-ranger.ps1') -Dossiers $vrac | Out-Null
Verifier 'second passage stable' (@(Get-ChildItem -LiteralPath $vrac -File).Count) 2

# --- Annulation ------------------------------------------------------
$dossierRapports = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Rangement-PC'
$annulation = @(Get-ChildItem -LiteralPath $dossierRapports -Filter 'annulation_*.csv' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1)

if ($annulation.Count -eq 0) {
    Write-Host '  ECHEC aucun fichier d annulation produit'
    $echecs++
}
else {
    Invoke-Confirme -Script (Join-Path $copie '2-ranger.ps1') -Arguments @('-Annuler', $annulation[0].FullName) | Out-Null
    Verifier 'annulation : photo.jpg revenu'   (Test-Path (Join-Path $vrac 'photo.jpg'))   'True'
    Verifier 'annulation : facture.pdf revenu' (Test-Path (Join-Path $vrac 'facture.pdf')) 'True'
    Verifier 'annulation : tout en vrac'       (@(Get-ChildItem -LiteralPath $vrac -File).Count) 9
    Verifier 'annulation : sous-dossier intact' (Test-Path (Join-Path $vrac 'MonDossierPerso/intouchable.txt')) 'True'
}

# --- Anti-ecrasement --------------------------------------------------
$collision = Join-Path $bac 'Collision'
New-Item -ItemType Directory -Path (Join-Path $collision 'Images') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $collision 'Images/photo.jpg') -Value 'ORIGINAL'
Set-Content -LiteralPath (Join-Path $collision 'photo.jpg')        -Value 'NOUVEAU'
Invoke-Confirme -Script (Join-Path $copie '2-ranger.ps1') -Arguments @('-Dossiers', $collision, '-Executer') | Out-Null
Verifier 'original preserve' (Get-Content -LiteralPath (Join-Path $collision 'Images/photo.jpg') -Raw).Trim() 'ORIGINAL'
Verifier 'nouveau renomme'   (Test-Path (Join-Path $collision 'Images/photo (1).jpg')) 'True'

# --- Filtre d age -----------------------------------------------------
$recents = Join-Path $bac 'Recents'
New-Item -ItemType Directory -Path $recents -Force | Out-Null
Set-Content -LiteralPath (Join-Path $recents 'hier.pdf') -Value 'x'
Set-Content -LiteralPath (Join-Path $recents 'vieux.pdf') -Value 'x'
(Get-Item -LiteralPath (Join-Path $recents 'vieux.pdf')).LastWriteTime = (Get-Date).AddDays(-100)
Invoke-Confirme -Script (Join-Path $copie '2-ranger.ps1') -Arguments @('-Dossiers', $recents, '-AgeMinimumJours', '30', '-Executer') | Out-Null
Verifier 'recent laisse en place' (Test-Path (Join-Path $recents 'hier.pdf'))     'True'
Verifier 'ancien range'           (Test-Path (Join-Path $recents 'PDF/vieux.pdf')) 'True'

# =====================================================================
Write-Host "`n########## 4-doublons.ps1 ##########"
# =====================================================================

$photos = Join-Path $bac 'Photos'
New-Item -ItemType Directory -Path (Join-Path $photos 'copies') -Force | Out-Null

$contenuA = [byte[]]::new(2MB); (New-Object Random 42).NextBytes($contenuA)
$contenuB = [byte[]]::new(2MB); (New-Object Random 99).NextBytes($contenuB)
$contenuC = [byte[]]::new(2MB); (New-Object Random 7).NextBytes($contenuC)

# Deux exemplaires identiques, plus une copie enfouie -> 1 groupe de 3.
[IO.File]::WriteAllBytes((Join-Path $photos 'vacances.jpg'), $contenuA)
[IO.File]::WriteAllBytes((Join-Path $photos 'vacances - Copie.jpg'), $contenuA)
[IO.File]::WriteAllBytes((Join-Path $photos 'copies/vacances (2).jpg'), $contenuA)

# Meme taille exactement, contenu different -> ne doit PAS etre un doublon.
[IO.File]::WriteAllBytes((Join-Path $photos 'autre.jpg'), $contenuB)
[IO.File]::WriteAllBytes((Join-Path $photos 'encore.jpg'), $contenuC)

# Sous le seuil -> ignore meme si identiques.
$petit = [byte[]]::new(100KB)
[IO.File]::WriteAllBytes((Join-Path $photos 'petit1.jpg'), $petit)
[IO.File]::WriteAllBytes((Join-Path $photos 'petit2.jpg'), $petit)

# 6>&1 : Write-Host ecrit sur le flux d'information, pas sur la sortie standard.
$sortie = & (Join-Path $copie '4-doublons.ps1') -Dossiers $photos -TailleMinimumMo 1 6>&1 | Out-String

Verifier 'un seul groupe detecte' ([regex]::IsMatch($sortie, '1 groupe\(s\) de doublons')) 'True'
Verifier 'gain annonce 4 Mo'      ([regex]::IsMatch($sortie, '4[.,]0 Mo'))                 'True'
Verifier 'meme taille non confondue' ([regex]::IsMatch($sortie, 'autre\.jpg'))             'False'

$csv = @(Get-ChildItem -LiteralPath $dossierRapports -Filter 'doublons_*.csv' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1)
if ($csv.Count -eq 0) {
    Write-Host '  ECHEC aucun CSV de doublons produit'; $echecs++
}
else {
    $lignes = @(Import-Csv -LiteralPath $csv[0].FullName -Delimiter ';')
    Verifier 'CSV 3 lignes'      $lignes.Count 3
    Verifier 'CSV 1 conserve'    (@($lignes | Where-Object { $_.Role -eq 'CONSERVE' }).Count) 1
    Verifier 'CSV 2 doublons'    (@($lignes | Where-Object { $_.Role -eq 'DOUBLON' }).Count) 2
    $garde = ($lignes | Where-Object { $_.Role -eq 'CONSERVE' }).Chemin
    Verifier 'garde le chemin le plus court' ([IO.Path]::GetFileName($garde)) 'vacances.jpg'
}

Remove-Item -LiteralPath $bac -Recurse -Force -ErrorAction SilentlyContinue
# Le dossier de rapports n'est volontairement PAS supprime : sur une vraie
# machine il contient les rapports et fichiers d'annulation de l'utilisateur.
Write-Host "`n  Rapports de test laisses dans : $dossierRapports" -ForegroundColor DarkGray

Write-Host ''
if ($echecs -eq 0) { Write-Host 'TOUS LES TESTS DE BOUT EN BOUT PASSENT' -ForegroundColor Green; exit 0 }
else { Write-Host "$echecs ECHEC(S)" -ForegroundColor Red; exit 1 }
