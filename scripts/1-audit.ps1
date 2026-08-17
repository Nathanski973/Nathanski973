#Requires -Version 5.1
<#
.SYNOPSIS
    Audit complet du stockage et des performances. LECTURE SEULE.

.DESCRIPTION
    Ce script ne modifie, ne déplace et ne supprime absolument rien.
    Il répond à trois questions :
      1. Est-ce que le manque de place ralentit vraiment cet ordinateur ?
      2. Où part la place exactement ?
      3. Que peut-on récupérer sans risque ?

    Un rapport texte est enregistré dans  Documents\Rangement-PC\.

.PARAMETER Complet
    Analyse aussi le disque système hors du profil utilisateur
    (Program Files, Windows, ProgramData). Plus long, et plus complet.

.PARAMETER SeuilGrosFichiersMo
    Taille à partir de laquelle un fichier est listé comme « gros ».
    Par défaut 50 Mo.

.EXAMPLE
    .\1-audit.ps1
    Audit standard du profil utilisateur.

.EXAMPLE
    .\1-audit.ps1 -Complet -SeuilGrosFichiersMo 200
    Audit de tout le disque, en ne listant que les fichiers de plus de 200 Mo.
#>

[CmdletBinding()]
param(
    [switch]$Complet,
    [int]$SeuilGrosFichiersMo = 50
)

. (Join-Path $PSScriptRoot 'lib\Commun.ps1')

Assert-Windows
Initialize-Rapport

$dateDebut = Get-Date
$seuilGrosFichiers = [long]$SeuilGrosFichiersMo * 1MB

Write-Titre "AUDIT DU STOCKAGE — $(Get-Date -Format 'dd/MM/yyyy à HH:mm')"
Write-Info "Aucune modification ne sera faite : ce script se contente de regarder."
if (-not (Test-Administrateur)) {
    Write-Info "Exécution sans droits administrateur : certains dossiers système seront ignorés."
}


# ===========================================================================
# 1. La machine
# ===========================================================================

Write-Section 'LA MACHINE'

$memoireTotale = 0
try {
    $systeme = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    $memoireTotale = [double]$systeme.TotalVisibleMemorySize * 1KB
    $memoireLibre = [double]$systeme.FreePhysicalMemory * 1KB
    $memoireUtiliseePct = if ($memoireTotale -gt 0) { (($memoireTotale - $memoireLibre) / $memoireTotale) * 100 } else { 0 }

    Write-Info ("Système        : {0} ({1})" -f $systeme.Caption, $systeme.OSArchitecture)
    Write-Info ("Mémoire vive   : {0} au total, {1} libre  {2} {3:N0} % utilisés" -f `
        (Format-Taille $memoireTotale), (Format-Taille $memoireLibre), `
        (Format-Barre $memoireUtiliseePct), $memoireUtiliseePct)

    $demarrage = $systeme.LastBootUpTime
    if ($demarrage) {
        $duree = (Get-Date) - $demarrage
        Write-Info ("Allumé depuis  : {0} jour(s) et {1} heure(s)" -f $duree.Days, $duree.Hours)
    }
}
catch {
    Write-Attention "Informations système indisponibles : $($_.Exception.Message)"
}

try {
    $processeur = Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop | Select-Object -First 1
    Write-Info ("Processeur     : {0}" -f $processeur.Name.Trim())
}
catch { }


# ===========================================================================
# 2. Les disques
# ===========================================================================

Write-Section 'ESPACE DISQUE'

$volumes = @()
try {
    $volumes = @(Get-CimInstance -ClassName Win32_LogicalDisk -Filter 'DriveType = 3' -ErrorAction Stop)
}
catch {
    Write-Attention "Impossible de lire les disques : $($_.Exception.Message)"
}

$volumeSysteme = $null
foreach ($volume in $volumes) {
    $taille = [double]$volume.Size
    if ($taille -le 0) { continue }

    $libre = [double]$volume.FreeSpace
    $librePct = ($libre / $taille) * 100
    $utilisePct = 100 - $librePct

    $nom = if ([string]::IsNullOrWhiteSpace($volume.VolumeName)) { 'Sans nom' } else { $volume.VolumeName }

    $couleur = 'Green'
    if ($librePct -lt 20) { $couleur = 'Yellow' }
    if ($librePct -lt 10) { $couleur = 'Red' }

    Write-Rapport ''
    Write-Rapport ("  Lecteur {0}  ({1})" -f $volume.DeviceID, $nom) 'White'
    Write-Rapport ("    {0} {1:N0} % utilisés" -f (Format-Barre $utilisePct 30), $utilisePct) $couleur
    Write-Rapport ("    Total {0}   |   Utilisé {1}   |   Libre {2}" -f `
        (Format-Taille $taille), (Format-Taille ($taille - $libre)), (Format-Taille $libre)) 'Gray'

    if ($volume.DeviceID -eq $env:SystemDrive) {
        $volumeSysteme = [pscustomobject]@{
            Lettre   = $volume.DeviceID
            Taille   = $taille
            Libre    = $libre
            LibrePct = $librePct
        }
    }
}

# Type de disque : c'est souvent LA réponse à « pourquoi c'est lent ».
Write-Rapport ''
$disqueMecanique = $false
try {
    $disquesPhysiques = @(Get-PhysicalDisk -ErrorAction Stop)
    foreach ($disque in $disquesPhysiques) {
        $type = [string]$disque.MediaType
        $bus = [string]$disque.BusType

        if ($type -eq 'SSD' -or $bus -eq 'NVMe') {
            $libelle = if ($bus -eq 'NVMe') { 'SSD NVMe (très rapide)' } else { 'SSD (rapide)' }
            Write-Ok ("Disque « {0} » : {1}" -f $disque.FriendlyName, $libelle)
        }
        elseif ($type -eq 'HDD') {
            $disqueMecanique = $true
            Write-Attention ("Disque « {0} » : disque dur mécanique (lent)" -f $disque.FriendlyName)
        }
        else {
            Write-Info ("Disque « {0} » : type non déterminé ({1}, bus {2})" -f $disque.FriendlyName, $type, $bus)
        }
    }
}
catch {
    Write-Info "Type de disque non détectable sur ce système."
}


# ===========================================================================
# 3. Où part la place — un seul parcours, réutilisé plusieurs fois
# ===========================================================================

Write-Section 'OÙ PART LA PLACE'

$profil = $env:USERPROFILE.TrimEnd('\')
Write-Info "Analyse de $profil ..."
Write-Info "(cela peut prendre plusieurs minutes la première fois)"

$parDossier = @{}
$grosFichiers = New-Object System.Collections.Generic.List[object]
$totalProfil = [long]0
$compteur = 0

Get-ChildItem -LiteralPath $profil -Recurse -File -Force -ErrorAction SilentlyContinue |
    ForEach-Object {
        $compteur++
        if (($compteur % 5000) -eq 0) {
            Write-Progress -Activity 'Analyse du profil utilisateur' `
                           -Status ("{0:N0} fichiers examinés — {1}" -f $compteur, (Format-Taille $totalProfil)) `
                           -PercentComplete -1
        }

        $taille = $_.Length
        $totalProfil += $taille

        $relatif = $_.FullName.Substring($profil.Length).TrimStart('\')
        $separateur = $relatif.IndexOf('\')
        $racine = if ($separateur -ge 0) { $relatif.Substring(0, $separateur) } else { '(fichiers à la racine)' }

        if ($parDossier.ContainsKey($racine)) { $parDossier[$racine] += $taille }
        else { $parDossier[$racine] = [long]$taille }

        if ($taille -ge $seuilGrosFichiers) {
            [void]$grosFichiers.Add([pscustomobject]@{
                Taille   = $taille
                Chemin   = $_.FullName
                Modifie  = $_.LastWriteTime
            })
        }
    }

Write-Progress -Activity 'Analyse du profil utilisateur' -Completed

Write-Rapport ''
Write-Info ("{0:N0} fichiers, {1} au total dans votre profil utilisateur." -f $compteur, (Format-Taille $totalProfil))
Write-Rapport ''
Write-Rapport ("  {0} {1}" -f (Format-Colonne 'DOSSIER' 40), 'TAILLE') 'White'

foreach ($entree in ($parDossier.GetEnumerator() | Sort-Object -Property Value -Descending | Select-Object -First 20)) {
    $part = if ($totalProfil -gt 0) { ($entree.Value / $totalProfil) * 100 } else { 0 }
    Write-Rapport ("  {0} {1,12}   {2} {3,5:N1} %" -f `
        (Format-Colonne $entree.Key 40), (Format-Taille $entree.Value), (Format-Barre $part 15), $part)
}

if ($Complet) {
    Write-Rapport ''
    Write-Info "Analyse du reste du disque système (option -Complet)..."
    $racineSysteme = $env:SystemDrive + '\'
    foreach ($dossier in (Get-ChildItem -LiteralPath $racineSysteme -Directory -Force -ErrorAction SilentlyContinue)) {
        if ($dossier.Name -eq 'Users') { continue }
        Write-Progress -Activity 'Analyse du disque système' -Status $dossier.FullName -PercentComplete -1
        $mesure = Get-TailleDossier -Chemin $dossier.FullName
        Write-Rapport ("  {0} {1,12}" -f (Format-Colonne $dossier.FullName 40), (Format-Taille $mesure.Octets))
    }
    Write-Progress -Activity 'Analyse du disque système' -Completed
}


# ===========================================================================
# 4. Les gros fichiers
# ===========================================================================

Write-Section "LES PLUS GROS FICHIERS (au-delà de $SeuilGrosFichiersMo Mo)"

if ($grosFichiers.Count -eq 0) {
    Write-Info "Aucun fichier de plus de $SeuilGrosFichiersMo Mo dans votre profil."
    Write-Info "Relancez avec -SeuilGrosFichiersMo 10 pour descendre le seuil."
}
else {
    Write-Info ("{0:N0} fichiers dépassent {1} Mo." -f $grosFichiers.Count, $SeuilGrosFichiersMo)
    Write-Rapport ''
    $rang = 0
    foreach ($fichier in ($grosFichiers | Sort-Object -Property Taille -Descending | Select-Object -First 30)) {
        $rang++
        Write-Rapport ("  {0,2}. {1,10}  {2:dd/MM/yyyy}  {3}" -f `
            $rang, (Format-Taille $fichier.Taille), $fichier.Modifie, $fichier.Chemin)
    }
    if ($grosFichiers.Count -gt 30) {
        Write-Rapport ''
        Write-Info ("... et {0:N0} autres. La liste complète est dans le rapport CSV." -f ($grosFichiers.Count - 30))
    }

    $cheminCsv = New-CheminRapport -Prefixe 'audit_gros-fichiers' -Extension 'csv'
    try {
        $grosFichiers |
            Sort-Object -Property Taille -Descending |
            Select-Object @{ Name = 'TailleOctets'; Expression = { $_.Taille } },
                          @{ Name = 'TailleLisible'; Expression = { Format-Taille $_.Taille } },
                          @{ Name = 'DerniereModification'; Expression = { $_.Modifie } },
                          @{ Name = 'Chemin'; Expression = { $_.Chemin } } |
            Export-Csv -LiteralPath $cheminCsv -NoTypeInformation -Encoding UTF8 -Delimiter ';' -ErrorAction Stop
        Write-Info "Liste complète : $cheminCsv"
    }
    catch {
        Write-Attention "Export CSV impossible : $($_.Exception.Message)"
    }
}


# ===========================================================================
# 5. Ce qui est récupérable sans risque
# ===========================================================================

Write-Section 'ESPACE RÉCUPÉRABLE'

Write-Info "Mesure des caches et fichiers temporaires..."

$totalRecuperable = [long]0
$lignesRecuperables = @()

foreach ($emplacement in (Get-EmplacementsNettoyage)) {
    Write-Progress -Activity 'Mesure des caches' -Status $emplacement.Nom -PercentComplete -1

    $mesure = Measure-Emplacement -Emplacement $emplacement
    if ($mesure.Octets -le 0) { continue }

    $totalRecuperable += $mesure.Octets
    $lignesRecuperables += [pscustomobject]@{
        Nom      = $emplacement.Nom
        Octets   = $mesure.Octets
        Fichiers = $mesure.Fichiers
        Detail   = if ($emplacement.Admin -and -not (Test-Administrateur)) { 'admin requis' } else { '3-nettoyer.ps1' }
    }
}
Write-Progress -Activity 'Mesure des caches' -Completed

# La corbeille se mesure à part : elle n'est pas un dossier de cache ordinaire.
$tailleCorbeille = [long]0
foreach ($volume in $volumes) {
    $cheminCorbeille = Join-Path $volume.DeviceID '$Recycle.Bin'
    if (Test-Path -LiteralPath $cheminCorbeille) {
        $tailleCorbeille += (Get-TailleDossier -Chemin $cheminCorbeille).Octets
    }
}
if ($tailleCorbeille -gt 0) {
    $totalRecuperable += $tailleCorbeille
    $lignesRecuperables += [pscustomobject]@{
        Nom = 'Corbeille'; Octets = $tailleCorbeille; Fichiers = 0; Detail = '3-nettoyer.ps1'
    }
}

if ($lignesRecuperables.Count -eq 0) {
    Write-Ok "Rien de significatif à récupérer : cet ordinateur est déjà propre de ce côté."
}
else {
    Write-Rapport ''
    Write-Rapport ("  {0} {1,12}   {2}" -f (Format-Colonne 'EMPLACEMENT' 38), 'TAILLE', 'COMMENT LE VIDER') 'White'
    foreach ($ligne in ($lignesRecuperables | Sort-Object -Property Octets -Descending)) {
        Write-Rapport ("  {0} {1,12}   {2}" -f `
            (Format-Colonne $ligne.Nom 38), (Format-Taille $ligne.Octets), $ligne.Detail)
    }
    Write-Rapport ''
    Write-Ok ("Total récupérable par le script de nettoyage : environ {0}" -f (Format-Taille $totalRecuperable))
}

# Gros postes que ces scripts ne touchent pas volontairement.
$signales = @()
foreach ($signale in (Get-EmplacementsSignales)) {
    if ([string]::IsNullOrWhiteSpace($signale.Chemin) -or -not (Test-Path -LiteralPath $signale.Chemin)) { continue }
    Write-Progress -Activity 'Mesure des gros postes' -Status $signale.Nom -PercentComplete -1
    $mesure = Get-TailleDossier -Chemin $signale.Chemin
    if ($mesure.Octets -lt 100MB) { continue }
    $signales += [pscustomobject]@{ Nom = $signale.Nom; Octets = $mesure.Octets; Remede = $signale.Remede }
}
Write-Progress -Activity 'Mesure des gros postes' -Completed

if ($signales.Count -gt 0) {
    Write-Rapport ''
    Write-Rapport '  Gros postes que ces scripts ne touchent PAS (à traiter autrement) :' 'White'
    Write-Rapport ''
    foreach ($signale in ($signales | Sort-Object -Property Octets -Descending)) {
        Write-Rapport ("  {0} {1,12}" -f (Format-Colonne $signale.Nom 38), (Format-Taille $signale.Octets)) 'Yellow'
        Write-Rapport ("      {0}" -f $signale.Remede) 'DarkGray'
    }
}


# ===========================================================================
# 6. Encombrement de Téléchargements et du Bureau
# ===========================================================================

Write-Section 'TÉLÉCHARGEMENTS ET BUREAU'

$index = New-IndexCategories
$maintenant = Get-Date

foreach ($cible in @((Get-CheminTelechargements), (Get-CheminBureau))) {
    if (-not (Test-Path -LiteralPath $cible)) { continue }

    $fichiers = @(Get-ChildItem -LiteralPath $cible -File -Force -ErrorAction SilentlyContinue)
    $sousDossiers = @(Get-ChildItem -LiteralPath $cible -Directory -Force -ErrorAction SilentlyContinue)

    Write-Rapport ''
    Write-Rapport ("  {0}" -f $cible) 'White'
    Write-Info ("{0:N0} fichier(s) en vrac à la racine, {1:N0} sous-dossier(s)." -f $fichiers.Count, $sousDossiers.Count)

    if ($fichiers.Count -eq 0) { continue }

    $octets = ($fichiers | Measure-Object -Property Length -Sum).Sum
    Write-Info ("Poids des fichiers en vrac : {0}" -f (Format-Taille $octets))

    $vieux = @($fichiers | Where-Object { ($maintenant - $_.LastWriteTime).TotalDays -gt 365 })
    if ($vieux.Count -gt 0) {
        $octetsVieux = ($vieux | Measure-Object -Property Length -Sum).Sum
        Write-Attention ("{0:N0} fichier(s) n'ont pas bougé depuis plus d'un an ({1})." -f $vieux.Count, (Format-Taille $octetsVieux))
    }

    $repartition = $fichiers |
        Group-Object -Property { Get-CategorieFichier -Extension $_.Extension -Index $index } |
        Sort-Object -Property Count -Descending

    foreach ($groupe in ($repartition | Select-Object -First 8)) {
        $poids = ($groupe.Group | Measure-Object -Property Length -Sum).Sum
        Write-Rapport ("      {0} {1,5:N0} fichier(s)  {2,10}" -f `
            (Format-Colonne $groupe.Name 16), $groupe.Count, (Format-Taille $poids))
    }

    if ($fichiers.Count -ge 30) {
        Write-Conseil "Ce dossier gagnerait à être trié : lancez  .\2-ranger.ps1"
    }
}


# ===========================================================================
# 7. Programmes lancés au démarrage
# ===========================================================================

Write-Section 'PROGRAMMES LANCÉS AU DÉMARRAGE'

$programmesDemarrage = @()
try {
    $programmesDemarrage = @(Get-CimInstance -ClassName Win32_StartupCommand -ErrorAction Stop)
}
catch {
    Write-Info "Liste de démarrage indisponible : $($_.Exception.Message)"
}

if ($programmesDemarrage.Count -gt 0) {
    Write-Info ("{0} programme(s) se lancent automatiquement avec Windows." -f $programmesDemarrage.Count)
    Write-Rapport ''
    foreach ($programme in ($programmesDemarrage | Sort-Object -Property Name)) {
        Write-Rapport ("      {0} {1}" -f (Format-Colonne $programme.Name 30), $programme.Location)
    }
    Write-Rapport ''
    if ($programmesDemarrage.Count -gt 12) {
        Write-Attention "C'est beaucoup. Chacun consomme de la mémoire en permanence."
        Write-Conseil "Ouvrez le Gestionnaire des tâches (Ctrl+Maj+Échap), onglet « Démarrage »,"
        Write-Conseil "et désactivez ce que vous ne reconnaissez pas ou n'utilisez pas tous les jours."
    }
    else {
        Write-Ok "Nombre raisonnable, rien d'alarmant de ce côté."
    }
}


# ===========================================================================
# 8. Verdict
# ===========================================================================

Write-Titre 'VERDICT'

$conseils = New-Object System.Collections.Generic.List[string]

if ($null -ne $volumeSysteme) {
    if ($volumeSysteme.LibrePct -lt 10) {
        Write-Probleme ("Disque système presque plein : {0:N1} % libres seulement." -f $volumeSysteme.LibrePct)
        Write-Info "À ce niveau, oui, le manque de place ralentit réellement Windows :"
        Write-Info "le fichier d'échange et les mises à jour n'ont plus de marge de manœuvre."
        [void]$conseils.Add("PRIORITÉ 1 : libérer de la place (scripts 3 et 4, puis Nettoyage de disque).")
    }
    elseif ($volumeSysteme.LibrePct -lt 20) {
        Write-Attention ("Disque système un peu juste : {0:N1} % libres." -f $volumeSysteme.LibrePct)
        Write-Info "Pas encore critique, mais la marge se réduit. Visez au moins 15 à 20 % libres."
        [void]$conseils.Add("Libérer de la place sans urgence (script 3).")
    }
    else {
        Write-Ok ("Espace disque confortable : {0:N1} % libres ({1})." -f `
            $volumeSysteme.LibrePct, (Format-Taille $volumeSysteme.Libre))
        Write-Info "Conclusion importante : le stockage n'est PAS la cause de vos ralentissements."
        Write-Info "Des fichiers inutiles qui dorment sur un disque ne coûtent aucune performance."
        [void]$conseils.Add("Le rangement reste utile pour s'y retrouver, mais n'attendez pas de gain de vitesse.")
    }
}

if ($disqueMecanique) {
    Write-Rapport ''
    Write-Attention "Cet ordinateur a un disque dur mécanique."
    Write-Info "C'est de très loin la première cause de lenteur sur une machine moderne."
    [void]$conseils.Add("Le remplacement du disque dur par un SSD est LE changement qui se ressent le plus.")
}

if ($memoireTotale -gt 0 -and $memoireTotale -lt 8GB) {
    Write-Rapport ''
    Write-Attention ("Seulement {0} de mémoire vive." -f (Format-Taille $memoireTotale))
    Write-Info "En dessous de 8 Go, Windows et un navigateur suffisent à saturer la mémoire."
    [void]$conseils.Add("Ajouter de la mémoire vive apporterait un gain net.")
}

if ($programmesDemarrage.Count -gt 12) {
    [void]$conseils.Add("Réduire les programmes au démarrage ($($programmesDemarrage.Count) actuellement).")
}

Write-Rapport ''
Write-Rapport '  CE QU''IL FAUT FAIRE, DANS L''ORDRE :' 'White'
Write-Rapport ''
$numero = 0
foreach ($conseil in $conseils) {
    $numero++
    Write-Conseil ("{0}. {1}" -f $numero, $conseil)
}

Write-Rapport ''
Write-Rapport '  Les scripts à votre disposition :' 'White'
Write-Info "  .\2-ranger.ps1     trie Téléchargements et Bureau par catégorie"
Write-Info "  .\3-nettoyer.ps1   vide les caches et fichiers temporaires"
Write-Info "  .\4-doublons.ps1   repère les fichiers en double"
Write-Rapport ''
Write-Info "Chacun démarre en mode simulation : il montre ce qu'il ferait sans rien faire."

$duree = (Get-Date) - $dateDebut
Write-Rapport ''
Write-Info ("Audit terminé en {0:N0} seconde(s)." -f $duree.TotalSeconds)

Save-Rapport -Chemin (New-CheminRapport -Prefixe 'audit')
