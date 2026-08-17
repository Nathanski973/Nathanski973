#Requires -Version 5.1
<#
.SYNOPSIS
    Range les fichiers en vrac d'un dossier dans des sous-dossiers par catégorie.

.DESCRIPTION
    Par défaut, s'occupe de Téléchargements et du Bureau, et FONCTIONNE EN
    SIMULATION : il affiche ce qu'il ferait sans rien déplacer. Il faut
    ajouter -Executer pour que les fichiers bougent réellement.

    Rien n'est jamais supprimé, rien n'est jamais écrasé : en cas de nom déjà
    pris, le fichier devient « nom (1).ext ». Chaque exécution réelle produit
    un fichier d'annulation qui permet de tout remettre en place.

    Seuls les fichiers posés à la racine du dossier sont traités. Vos
    sous-dossiers existants ne sont ni ouverts, ni déplacés, ni modifiés.

.PARAMETER Dossiers
    Dossiers à ranger. Par défaut : Téléchargements et Bureau.

.PARAMETER Executer
    Applique réellement les déplacements. Sans cette option, simulation seule.

.PARAMETER ParAnnee
    Ajoute un niveau par année de modification : Images\2024\, Images\2025\...
    Recommandé au-delà de quelques centaines de fichiers.

.PARAMETER AgeMinimumJours
    Laisse tranquilles les fichiers modifiés il y a moins de N jours.
    Pratique pour ne pas déplacer ce que vous venez de télécharger.

.PARAMETER InclureRaccourcis
    Déplace aussi les raccourcis (.lnk, .url). Ignorés par défaut, car sur le
    Bureau ils sont justement à leur place.

.PARAMETER Annuler
    Chemin d'un fichier d'annulation produit par une exécution précédente.
    Remet chaque fichier là où il était.

.EXAMPLE
    .\2-ranger.ps1
    Simulation sur Téléchargements et Bureau. Ne touche à rien.

.EXAMPLE
    .\2-ranger.ps1 -Executer -ParAnnee
    Range réellement, avec un sous-dossier par année.

.EXAMPLE
    .\2-ranger.ps1 -Dossiers "D:\A trier" -AgeMinimumJours 30 -Executer
    Range un dossier précis, en laissant le mois écoulé de côté.

.EXAMPLE
    .\2-ranger.ps1 -Annuler "$env:USERPROFILE\Documents\Rangement-PC\annulation_2026-01-15_14-30-00.csv"
    Annule un rangement précédent.
#>

[CmdletBinding()]
param(
    [string[]]$Dossiers,
    [switch]$Executer,
    [switch]$ParAnnee,
    [int]$AgeMinimumJours = 0,
    [switch]$InclureRaccourcis,
    [string]$Annuler
)

. (Join-Path $PSScriptRoot 'lib\Commun.ps1')

Assert-Windows
Initialize-Rapport


# ===========================================================================
# Mode annulation
# ===========================================================================

if (-not [string]::IsNullOrWhiteSpace($Annuler)) {
    Write-Titre 'ANNULATION D''UN RANGEMENT'

    if (-not (Test-Path -LiteralPath $Annuler)) {
        Write-Probleme "Fichier d'annulation introuvable : $Annuler"
        exit 1
    }

    $operations = @()
    try {
        $operations = @(Import-Csv -LiteralPath $Annuler -Delimiter ';' -Encoding UTF8 -ErrorAction Stop)
    }
    catch {
        Write-Probleme "Fichier d'annulation illisible : $($_.Exception.Message)"
        exit 1
    }

    Write-Info ("{0} déplacement(s) à annuler." -f $operations.Count)
    if (-not (Confirmer "Remettre ces fichiers à leur emplacement d'origine ?")) {
        Write-Info 'Annulation abandonnée. Rien n''a été touché.'
        exit 0
    }

    $remis = 0
    $echecs = 0
    foreach ($operation in $operations) {
        if (-not (Test-Path -LiteralPath $operation.Destination)) {
            Write-Attention ("Introuvable, ignoré : {0}" -f $operation.Destination)
            $echecs++
            continue
        }
        try {
            $retour = Get-CheminUnique -Chemin $operation.Source
            Move-Item -LiteralPath $operation.Destination -Destination $retour -ErrorAction Stop
            $remis++
        }
        catch {
            Write-Probleme ("Échec sur {0} : {1}" -f $operation.Destination, $_.Exception.Message)
            $echecs++
        }
    }

    Write-Rapport ''
    Write-Ok ("{0} fichier(s) remis en place." -f $remis)
    if ($echecs -gt 0) { Write-Attention ("{0} échec(s)." -f $echecs) }
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'rangement_annulation')
    exit 0
}


# ===========================================================================
# Préparation
# ===========================================================================

if ($null -eq $Dossiers -or $Dossiers.Count -eq 0) {
    $Dossiers = @((Get-CheminTelechargements), (Get-CheminBureau))
}

Write-Titre 'RANGEMENT DES FICHIERS EN VRAC'

if ($Executer) { Write-ModeReel } else { Write-ModeSimulation }

Write-Rapport ''
Write-Info 'Dossiers concernés :'
foreach ($dossier in $Dossiers) { Write-Info ("  - " + $dossier) }
Write-Rapport ''
Write-Info 'Règles appliquées :'
Write-Info '  - seuls les fichiers à la racine sont traités, vos sous-dossiers sont intacts'
Write-Info '  - les fichiers cachés et système sont ignorés'
if (-not $InclureRaccourcis) { Write-Info '  - les raccourcis (.lnk, .url) restent en place' }
if ($AgeMinimumJours -gt 0) { Write-Info ("  - les fichiers de moins de {0} jour(s) restent en place" -f $AgeMinimumJours) }
if ($ParAnnee) { Write-Info '  - un sous-dossier par année sera créé' }
Write-Info '  - aucun fichier n''est supprimé, aucun n''est écrasé'

$index = New-IndexCategories
$extensionsRaccourcis = @('.lnk', '.url', '.website')
$fichiersProteges = @('desktop.ini', 'thumbs.db', '.ds_store')
$limiteAge = (Get-Date).AddDays(-$AgeMinimumJours)

$plan = New-Object System.Collections.Generic.List[object]
$ignores = 0


# ===========================================================================
# Construction du plan
# ===========================================================================

foreach ($dossier in $Dossiers) {

    if (-not (Test-Path -LiteralPath $dossier -PathType Container)) {
        Write-Attention "Dossier introuvable, ignoré : $dossier"
        continue
    }

    # Sans -Force : les fichiers cachés et système sont naturellement écartés.
    $fichiers = @(Get-ChildItem -LiteralPath $dossier -File -ErrorAction SilentlyContinue)

    foreach ($fichier in $fichiers) {

        if ($fichiersProteges -contains $fichier.Name.ToLowerInvariant()) { $ignores++; continue }

        if (-not $InclureRaccourcis -and ($extensionsRaccourcis -contains $fichier.Extension.ToLowerInvariant())) {
            $ignores++
            continue
        }

        if ($AgeMinimumJours -gt 0 -and $fichier.LastWriteTime -gt $limiteAge) { $ignores++; continue }

        $categorie = Get-CategorieFichier -Extension $fichier.Extension -Index $index

        $cibleDossier = Join-Path $dossier $categorie
        if ($ParAnnee) {
            $cibleDossier = Join-Path $cibleDossier ($fichier.LastWriteTime.Year.ToString())
        }

        [void]$plan.Add([pscustomobject]@{
            Source      = $fichier.FullName
            Nom         = $fichier.Name
            Categorie   = $categorie
            DossierCible = $cibleDossier
            Taille      = $fichier.Length
            Modifie     = $fichier.LastWriteTime
        })
    }
}


# ===========================================================================
# Présentation du plan
# ===========================================================================

Write-Section 'CE QUI SERAIT RANGÉ'

if ($plan.Count -eq 0) {
    Write-Ok 'Aucun fichier en vrac à ranger. Ces dossiers sont déjà propres.'
    if ($ignores -gt 0) { Write-Info ("({0} fichier(s) volontairement ignorés.)" -f $ignores) }
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'rangement')
    exit 0
}

$poidsTotal = ($plan | Measure-Object -Property Taille -Sum).Sum
Write-Info ("{0:N0} fichier(s) à ranger, {1} au total." -f $plan.Count, (Format-Taille $poidsTotal))
if ($ignores -gt 0) { Write-Info ("{0:N0} fichier(s) volontairement ignorés." -f $ignores) }

Write-Rapport ''
Write-Rapport ("  {0} {1,8}  {2,10}" -f (Format-Colonne 'CATÉGORIE' 20), 'FICHIERS', 'POIDS') 'White'

foreach ($groupe in ($plan | Group-Object -Property Categorie | Sort-Object -Property Count -Descending)) {
    $poids = ($groupe.Group | Measure-Object -Property Taille -Sum).Sum
    Write-Rapport ("  {0} {1,8:N0}  {2,10}" -f (Format-Colonne $groupe.Name 20), $groupe.Count, (Format-Taille $poids))
}

# Aperçu détaillé, limité pour rester lisible.
Write-Rapport ''
Write-Rapport '  Aperçu (20 premiers) :' 'White'
foreach ($operation in ($plan | Select-Object -First 20)) {
    Write-Rapport ("      {0}  ->  {1}\" -f (Format-Colonne $operation.Nom 44), $operation.Categorie) 'DarkGray'
}
if ($plan.Count -gt 20) {
    Write-Rapport ("      ... et {0:N0} autre(s)." -f ($plan.Count - 20)) 'DarkGray'
}


# ===========================================================================
# Exécution
# ===========================================================================

if (-not $Executer) {
    Write-Rapport ''
    Write-ModeSimulation
    Write-Rapport ''
    Write-Conseil 'Si ce plan vous convient, relancez la même commande en ajoutant  -Executer'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'rangement_simulation')
    exit 0
}

Write-Rapport ''
if (-not (Confirmer ("Déplacer réellement ces {0} fichier(s) ?" -f $plan.Count))) {
    Write-Info 'Abandon. Aucun fichier n''a été déplacé.'
    exit 0
}

$deplaces = 0
$echecs = 0
$journal = New-Object System.Collections.Generic.List[object]
$avancement = 0

foreach ($operation in $plan) {
    $avancement++
    Write-Progress -Activity 'Rangement en cours' `
                   -Status $operation.Nom `
                   -PercentComplete ([int](($avancement / $plan.Count) * 100))

    try {
        if (-not (Test-Path -LiteralPath $operation.DossierCible)) {
            New-Item -ItemType Directory -Path $operation.DossierCible -Force -ErrorAction Stop | Out-Null
        }

        $destination = Get-CheminUnique -Chemin (Join-Path $operation.DossierCible $operation.Nom)
        Move-Item -LiteralPath $operation.Source -Destination $destination -ErrorAction Stop

        [void]$journal.Add([pscustomobject]@{
            Source      = $operation.Source
            Destination = $destination
        })
        $deplaces++
    }
    catch {
        Write-Probleme ("{0} : {1}" -f $operation.Nom, $_.Exception.Message)
        $echecs++
    }
}

Write-Progress -Activity 'Rangement en cours' -Completed

Write-Section 'RÉSULTAT'
Write-Ok ("{0:N0} fichier(s) rangés." -f $deplaces)
if ($echecs -gt 0) {
    Write-Attention ("{0:N0} échec(s). Le plus souvent : fichier ouvert dans un autre logiciel." -f $echecs)
    Write-Info 'Fermez les logiciels concernés et relancez le script.'
}

if ($journal.Count -gt 0) {
    $cheminAnnulation = New-CheminRapport -Prefixe 'annulation' -Extension 'csv'
    try {
        $journal | Export-Csv -LiteralPath $cheminAnnulation -NoTypeInformation -Encoding UTF8 -Delimiter ';' -ErrorAction Stop
        Write-Rapport ''
        Write-Ok 'Rangement réversible. Pour tout remettre comme avant :'
        Write-Info ("  .\2-ranger.ps1 -Annuler `"{0}`"" -f $cheminAnnulation)
    }
    catch {
        Write-Attention "Fichier d'annulation non enregistré : $($_.Exception.Message)"
    }
}

Save-Rapport -Chemin (New-CheminRapport -Prefixe 'rangement')
