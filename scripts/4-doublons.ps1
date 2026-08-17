#Requires -Version 5.1
<#
.SYNOPSIS
    Repère les fichiers strictement identiques. LECTURE SEULE par défaut.

.DESCRIPTION
    Deux fichiers sont déclarés doublons uniquement s'ils ont exactement le
    même contenu : même taille ET même empreinte SHA-256. Le nom n'entre pas
    en compte, ce qui permet de retrouver « photo.jpg » et
    « photo - Copie (2).jpg ».

    Méthode : les fichiers sont d'abord regroupés par taille, ce qui est
    instantané. Seuls ceux qui partagent une taille au bit près sont ensuite
    hachés. Un fichier dont la taille est unique ne peut avoir de doublon,
    et n'est donc jamais lu.

    Les fichiers OneDrive « à la demande » sont ignorés : les hacher
    forcerait leur téléchargement complet.

    Un rapport CSV listant chaque groupe est enregistré dans
    Documents\Rangement-PC\.

.PARAMETER Dossiers
    Dossiers à examiner. Par défaut : Documents, Téléchargements, Bureau,
    Images, Vidéos et Musique.

.PARAMETER TailleMinimumMo
    Ignore les fichiers plus petits. Par défaut 1 Mo : en dessous, les
    doublons sont innombrables et sans intérêt.

.PARAMETER SupprimerDoublons
    Propose de supprimer les copies excédentaires. Une copie est toujours
    conservée par groupe. À combiner avec -Executer.

.PARAMETER Executer
    Applique réellement les suppressions. Sans cette option, simulation.

.EXAMPLE
    .\4-doublons.ps1
    Cherche les doublons et produit un rapport. Ne supprime rien.

.EXAMPLE
    .\4-doublons.ps1 -Dossiers "D:\Photos" -TailleMinimumMo 5
    Cherche dans un dossier précis, à partir de 5 Mo.

.EXAMPLE
    .\4-doublons.ps1 -SupprimerDoublons -Executer
    Supprime les copies en trop, en gardant un exemplaire de chaque fichier.
    Les copies partent à la corbeille : rien n'est perdu définitivement.
#>

[CmdletBinding()]
param(
    [string[]]$Dossiers,
    [int]$TailleMinimumMo = 1,
    [switch]$SupprimerDoublons,
    [switch]$Executer
)

. (Join-Path $PSScriptRoot 'lib\Commun.ps1')

Assert-Windows
Initialize-Rapport

if ($null -eq $Dossiers -or $Dossiers.Count -eq 0) {
    $Dossiers = @(
        (Get-CheminDocuments),
        (Get-CheminTelechargements),
        (Get-CheminBureau),
        [Environment]::GetFolderPath('MyPictures'),
        [Environment]::GetFolderPath('MyVideos'),
        [Environment]::GetFolderPath('MyMusic')
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) -and (Test-Path -LiteralPath $_) }
}

$tailleMinimum = [long]$TailleMinimumMo * 1MB

Write-Titre 'RECHERCHE DE FICHIERS EN DOUBLE'

Write-Rapport ''
Write-Info 'Dossiers examinés :'
foreach ($dossier in $Dossiers) { Write-Info ("  - " + $dossier) }
Write-Info ("Taille minimale retenue : {0} Mo" -f $TailleMinimumMo)


# ===========================================================================
# 1. Inventaire — regroupement par taille
# ===========================================================================

Write-Section 'INVENTAIRE'

$parTaille = @{}
$examines = 0
$ignoresNuage = 0

foreach ($dossier in $Dossiers) {
    if (-not (Test-Path -LiteralPath $dossier -PathType Container)) {
        Write-Attention "Dossier introuvable, ignoré : $dossier"
        continue
    }

    foreach ($fichier in (Get-ChildItem -LiteralPath $dossier -File -Recurse -Force -ErrorAction SilentlyContinue)) {

        if ($fichier.Length -lt $tailleMinimum) { continue }

        if (-not (Test-FichierLocal -Fichier $fichier)) {
            $ignoresNuage++
            continue
        }

        $examines++
        if (($examines % 500) -eq 0) {
            Write-Progress -Activity 'Inventaire' `
                           -Status ("{0:N0} fichiers retenus" -f $examines) `
                           -PercentComplete -1
        }

        $cle = $fichier.Length
        if (-not $parTaille.ContainsKey($cle)) {
            $parTaille[$cle] = New-Object System.Collections.Generic.List[object]
        }
        [void]$parTaille[$cle].Add($fichier)
    }
}

Write-Progress -Activity 'Inventaire' -Completed

Write-Info ("{0:N0} fichier(s) d'au moins {1} Mo trouvés." -f $examines, $TailleMinimumMo)
if ($ignoresNuage -gt 0) {
    Write-Info ("{0:N0} fichier(s) OneDrive « à la demande » ignorés (contenu non présent localement)." -f $ignoresNuage)
}

# Seuls les groupes de taille identique peuvent contenir des doublons.
$candidats = @()
foreach ($groupe in $parTaille.GetEnumerator()) {
    if ($groupe.Value.Count -gt 1) { $candidats += , $groupe.Value }
}

$nombreCandidats = ($candidats | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
if ($null -eq $nombreCandidats) { $nombreCandidats = 0 }

Write-Info ("{0:N0} fichier(s) partagent leur taille avec un autre : seuls ceux-là seront lus." -f $nombreCandidats)

if ($nombreCandidats -eq 0) {
    Write-Rapport ''
    Write-Ok 'Aucun doublon possible. Rien à faire.'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
    exit 0
}


# ===========================================================================
# 2. Empreintes
# ===========================================================================

Write-Section 'VÉRIFICATION DU CONTENU'
Write-Info 'Calcul des empreintes SHA-256 des fichiers suspects...'

$parEmpreinte = @{}
$traites = 0
$illisibles = 0

foreach ($groupe in $candidats) {
    foreach ($fichier in $groupe) {
        $traites++
        Write-Progress -Activity 'Calcul des empreintes' `
                       -Status $fichier.Name `
                       -PercentComplete ([int](($traites / [Math]::Max(1, $nombreCandidats)) * 100))

        try {
            $empreinte = (Get-FileHash -LiteralPath $fichier.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
        }
        catch {
            $illisibles++
            continue
        }

        # La taille fait partie de la clé : deux tailles différentes ne
        # peuvent pas se retrouver dans le même groupe, même en cas de
        # collision d'empreinte.
        $cle = '{0}_{1}' -f $fichier.Length, $empreinte
        if (-not $parEmpreinte.ContainsKey($cle)) {
            $parEmpreinte[$cle] = New-Object System.Collections.Generic.List[object]
        }
        [void]$parEmpreinte[$cle].Add($fichier)
    }
}

Write-Progress -Activity 'Calcul des empreintes' -Completed

if ($illisibles -gt 0) {
    Write-Attention ("{0:N0} fichier(s) illisibles (verrouillés ou protégés), ignorés." -f $illisibles)
}


# ===========================================================================
# 3. Résultats
# ===========================================================================

Write-Section 'DOUBLONS TROUVÉS'

$groupesDoublons = @()
$placePerdue = [long]0

foreach ($entree in $parEmpreinte.GetEnumerator()) {
    if ($entree.Value.Count -lt 2) { continue }

    # On garde l'exemplaire au chemin le plus court — en pratique
    # l'emplacement d'origine plutôt qu'une copie enfouie — et à défaut
    # le plus ancien.
    $tries = $entree.Value | Sort-Object -Property @{ Expression = { $_.FullName.Length } },
                                                   @{ Expression = { $_.LastWriteTime } }

    $conserve = $tries[0]
    $aSupprimer = @($tries | Select-Object -Skip 1)
    $gain = ($aSupprimer | Measure-Object -Property Length -Sum).Sum
    $placePerdue += $gain

    $groupesDoublons += [pscustomobject]@{
        Taille     = $conserve.Length
        Nombre     = $entree.Value.Count
        Gain       = $gain
        Conserve   = $conserve
        ASupprimer = $aSupprimer
    }
}

if ($groupesDoublons.Count -eq 0) {
    Write-Ok 'Aucun doublon réel : les fichiers de même taille ont des contenus différents.'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
    exit 0
}

Write-Attention ("{0:N0} groupe(s) de doublons." -f $groupesDoublons.Count)
Write-Attention ("Place occupée inutilement : {0}" -f (Format-Taille $placePerdue))
Write-Rapport ''

$affiches = 0
foreach ($groupe in ($groupesDoublons | Sort-Object -Property Gain -Descending)) {
    $affiches++
    if ($affiches -gt 15) { break }

    Write-Rapport ("  {0} exemplaires de {1}  —  {2} récupérables" -f `
        $groupe.Nombre, (Format-Taille $groupe.Taille), (Format-Taille $groupe.Gain)) 'White'
    Write-Rapport ("      GARDÉ     {0}" -f $groupe.Conserve.FullName) 'Green'
    foreach ($copie in $groupe.ASupprimer) {
        Write-Rapport ("      en trop   {0}" -f $copie.FullName) 'DarkYellow'
    }
    Write-Rapport ''
}

if ($groupesDoublons.Count -gt 15) {
    Write-Info ("... et {0:N0} autre(s) groupe(s). Tout est dans le rapport CSV." -f ($groupesDoublons.Count - 15))
}


# ===========================================================================
# 4. Rapport CSV
# ===========================================================================

$cheminCsv = New-CheminRapport -Prefixe 'doublons' -Extension 'csv'
$lignesCsv = @()
$numeroGroupe = 0

foreach ($groupe in ($groupesDoublons | Sort-Object -Property Gain -Descending)) {
    $numeroGroupe++
    $lignesCsv += [pscustomobject]@{
        Groupe = $numeroGroupe; Role = 'CONSERVE'
        TailleOctets = $groupe.Conserve.Length
        TailleLisible = (Format-Taille $groupe.Conserve.Length)
        DerniereModification = $groupe.Conserve.LastWriteTime
        Chemin = $groupe.Conserve.FullName
    }
    foreach ($copie in $groupe.ASupprimer) {
        $lignesCsv += [pscustomobject]@{
            Groupe = $numeroGroupe; Role = 'DOUBLON'
            TailleOctets = $copie.Length
            TailleLisible = (Format-Taille $copie.Length)
            DerniereModification = $copie.LastWriteTime
            Chemin = $copie.FullName
        }
    }
}

try {
    $lignesCsv | Export-Csv -LiteralPath $cheminCsv -NoTypeInformation -Encoding UTF8 -Delimiter ';' -ErrorAction Stop
    Write-Rapport ''
    Write-Ok "Rapport détaillé : $cheminCsv"
    Write-Info 'Ouvrez-le dans Excel pour vérifier avant toute suppression.'
}
catch {
    Write-Attention "Export CSV impossible : $($_.Exception.Message)"
}


# ===========================================================================
# 5. Suppression éventuelle
# ===========================================================================

if (-not $SupprimerDoublons) {
    Write-Rapport ''
    Write-Conseil 'Pour supprimer les copies en trop (une copie est toujours gardée) :'
    Write-Info '  .\4-doublons.ps1 -SupprimerDoublons              (simulation)'
    Write-Info '  .\4-doublons.ps1 -SupprimerDoublons -Executer    (réel, vers la corbeille)'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
    exit 0
}

$total = ($groupesDoublons | ForEach-Object { $_.ASupprimer.Count } | Measure-Object -Sum).Sum

if (-not $Executer) {
    Write-Rapport ''
    Write-ModeSimulation
    Write-Info ("{0:N0} copie(s) seraient envoyées à la corbeille, soit {1} récupérés." -f $total, (Format-Taille $placePerdue))
    Write-Conseil 'Ajoutez  -Executer  pour appliquer.'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
    exit 0
}

Write-Rapport ''
Write-ModeReel
Write-Info ("{0:N0} copie(s) vont partir à la corbeille. Un exemplaire de chaque fichier est conservé." -f $total)
Write-Info 'Vérifiez le rapport CSV avant de confirmer si vous avez le moindre doute.'
Write-Rapport ''

if (-not (Confirmer 'Supprimer les copies en trop ?')) {
    Write-Info 'Abandon. Aucun fichier n''a été supprimé.'
    Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
    exit 0
}

$supprimes = 0
$echecs = 0
$libere = [long]0
$avancement = 0

foreach ($groupe in $groupesDoublons) {
    foreach ($copie in $groupe.ASupprimer) {
        $avancement++
        Write-Progress -Activity 'Suppression des doublons' `
                       -Status $copie.Name `
                       -PercentComplete ([int](($avancement / [Math]::Max(1, $total)) * 100))

        $taille = $copie.Length
        if (Remove-VersCorbeille -Chemin $copie.FullName) {
            $supprimes++
            $libere += $taille
        }
        else {
            Write-Probleme ("Échec : {0}" -f $copie.FullName)
            $echecs++
        }
    }
}

Write-Progress -Activity 'Suppression des doublons' -Completed

Write-Section 'RÉSULTAT'
Write-Ok ("{0:N0} copie(s) envoyées à la corbeille, {1} récupérés." -f $supprimes, (Format-Taille $libere))
if ($echecs -gt 0) { Write-Attention ("{0:N0} échec(s)." -f $echecs) }
Write-Rapport ''
Write-Info 'Les fichiers sont dans la corbeille : vérifiez, puis videz-la pour libérer la place.'

Save-Rapport -Chemin (New-CheminRapport -Prefixe 'doublons')
