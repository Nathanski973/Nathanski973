#Requires -Version 5.1
<#
.SYNOPSIS
    Vide les caches et fichiers temporaires. SIMULATION PAR DÉFAUT.

.DESCRIPTION
    Sans l'option -Executer, ce script se contente d'afficher ce qu'il
    supprimerait et combien de place cela libérerait. Rien n'est touché.

    Ce qu'il vide : fichiers temporaires, caches des navigateurs, vignettes
    de l'explorateur, rapports de plantage, caches de développement,
    corbeille.

    Ce qu'il ne touche JAMAIS : vos documents, vos téléchargements, vos mots
    de passe, favoris, historiques et cookies de navigateur, et tout ce qui
    est en dehors de la liste des emplacements de cache (voir
    lib\Commun.ps1, fonction Get-EmplacementsNettoyage).

    Les caches sont supprimés définitivement, et non mis à la corbeille :
    les envoyer à la corbeille ne libérerait aucune place, puisque la
    corbeille occupe le même disque. Utilisez -VersCorbeille si vous
    préférez malgré tout pouvoir revenir en arrière.

.PARAMETER Executer
    Supprime réellement. Sans cette option, simulation seule.

.PARAMETER AgeJours
    Pour les fichiers temporaires uniquement : ne touche pas à ceux modifiés
    depuis moins de N jours, car un logiciel ouvert peut encore s'en servir.
    Par défaut 7.

.PARAMETER Categories
    Limite le nettoyage à certaines catégories : temp, navigateurs,
    miniatures, journaux, developpement, corbeille.
    Par défaut, toutes.

.PARAMETER VersCorbeille
    Envoie les fichiers à la corbeille au lieu de les supprimer. Plus sûr,
    mais ne libère de la place qu'une fois la corbeille vidée.

.EXAMPLE
    .\3-nettoyer.ps1
    Montre ce qui serait supprimé et l'espace récupérable. Ne supprime rien.

.EXAMPLE
    .\3-nettoyer.ps1 -Executer
    Nettoyage réel, après confirmation.

.EXAMPLE
    .\3-nettoyer.ps1 -Categories temp,journaux -Executer
    Nettoie uniquement les temporaires et les rapports d'erreur.
#>

[CmdletBinding()]
param(
    [switch]$Executer,
    [int]$AgeJours = 7,
    [ValidateSet('temp', 'navigateurs', 'miniatures', 'journaux', 'developpement', 'corbeille')]
    [string[]]$Categories,
    [switch]$VersCorbeille
)

. (Join-Path $PSScriptRoot 'lib\Commun.ps1')

Assert-Windows
Initialize-Rapport

if ($null -eq $Categories -or $Categories.Count -eq 0) {
    $Categories = @('temp', 'navigateurs', 'miniatures', 'journaux', 'developpement', 'corbeille')
}

$estAdministrateur = Test-Administrateur
$limiteAge = (Get-Date).AddDays(-$AgeJours)


# ===========================================================================
# Suppression d'une cible (fichier isolé ou contenu d'un dossier)
# ===========================================================================

function Remove-Cible {
    <#
        Supprime le contenu d'un dossier, ou un fichier isolé.
        Le dossier lui-même est conservé : seul son contenu part.
        Retourne { Octets, Fichiers, Echecs }.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Chemin,
        [datetime]$PlusVieuxQue,
        [switch]$Simulation,
        [switch]$Corbeille
    )

    $octets = [long]0
    $fichiers = 0
    $echecs = 0

    $filtrerParAge = $PSBoundParameters.ContainsKey('PlusVieuxQue')

    if (-not (Test-Path -LiteralPath $Chemin -PathType Container)) {
        # Cible isolée (ex. thumbcache_1024.db)
        try {
            $element = Get-Item -LiteralPath $Chemin -Force -ErrorAction Stop
            if ($filtrerParAge -and $element.LastWriteTime -gt $PlusVieuxQue) {
                return [pscustomobject]@{ Octets = 0; Fichiers = 0; Echecs = 0 }
            }
            $taille = $element.Length
            if (-not $Simulation) {
                if ($Corbeille) {
                    if (-not (Remove-VersCorbeille -Chemin $element.FullName)) { throw 'corbeille indisponible' }
                }
                else {
                    Remove-Item -LiteralPath $element.FullName -Force -ErrorAction Stop
                }
            }
            $octets += $taille
            $fichiers++
        }
        catch { $echecs++ }

        return [pscustomobject]@{ Octets = $octets; Fichiers = $fichiers; Echecs = $echecs }
    }

    # Cible = dossier : on vide son contenu, on garde le dossier.
    foreach ($element in (Get-ChildItem -LiteralPath $Chemin -File -Recurse -Force -ErrorAction SilentlyContinue)) {
        if ($filtrerParAge -and $element.LastWriteTime -gt $PlusVieuxQue) { continue }

        $taille = $element.Length
        try {
            if (-not $Simulation) {
                if ($Corbeille) {
                    if (-not (Remove-VersCorbeille -Chemin $element.FullName)) { throw 'corbeille indisponible' }
                }
                else {
                    Remove-Item -LiteralPath $element.FullName -Force -ErrorAction Stop
                }
            }
            $octets += $taille
            $fichiers++
        }
        catch {
            # Fichier verrouillé par un logiciel ouvert : on passe au suivant.
            $echecs++
        }
    }

    # Les sous-dossiers devenus vides sont retirés, du plus profond au moins profond.
    if (-not $Simulation) {
        $sousDossiers = @(Get-ChildItem -LiteralPath $Chemin -Directory -Recurse -Force -ErrorAction SilentlyContinue) |
            Sort-Object -Property { $_.FullName.Length } -Descending

        foreach ($sousDossier in $sousDossiers) {
            try {
                if (-not (Get-ChildItem -LiteralPath $sousDossier.FullName -Force -ErrorAction SilentlyContinue)) {
                    Remove-Item -LiteralPath $sousDossier.FullName -Force -ErrorAction Stop
                }
            }
            catch { }
        }
    }

    return [pscustomobject]@{ Octets = $octets; Fichiers = $fichiers; Echecs = $echecs }
}


# ===========================================================================
# En-tête
# ===========================================================================

Write-Titre 'NETTOYAGE DES CACHES ET FICHIERS TEMPORAIRES'

if ($Executer) { Write-ModeReel } else { Write-ModeSimulation }

Write-Rapport ''
Write-Info ("Catégories retenues : {0}" -f ($Categories -join ', '))
Write-Info ("Fichiers temporaires : seuls ceux de plus de {0} jour(s) sont concernés." -f $AgeJours)
if ($VersCorbeille) { Write-Info 'Suppression vers la corbeille (récupérable).' }
else { Write-Info 'Suppression définitive des caches (c''est ce qui libère réellement la place).' }
if (-not $estAdministrateur) {
    Write-Info 'Sans droits administrateur : les temporaires de Windows seront ignorés.'
}

# Un navigateur ouvert verrouille son cache : autant prévenir avant.
$navigateursOuverts = @()
try {
    $navigateursOuverts = @(
        Get-Process -Name 'chrome', 'msedge', 'firefox', 'brave', 'opera', 'vivaldi' -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty ProcessName -Unique
    )
}
catch { }

if ($navigateursOuverts.Count -gt 0 -and ($Categories -contains 'navigateurs')) {
    Write-Rapport ''
    Write-Attention ("Navigateur(s) ouvert(s) : {0}" -f ($navigateursOuverts -join ', '))
    Write-Info 'Leur cache est verrouillé tant qu''ils tournent. Fermez-les pour un nettoyage complet.'
}


# ===========================================================================
# Garde-fou avant toute suppression
# ===========================================================================

if ($Executer) {
    Write-Rapport ''
    Write-Attention 'Vous êtes sur le point de supprimer réellement des fichiers.'
    if ($Categories -contains 'corbeille') {
        Write-Attention 'La corbeille sera vidée : son contenu ne sera plus récupérable.'
    }
    if (-not $VersCorbeille) {
        Write-Info 'Les caches seront supprimés définitivement (c''est voulu : cela libère la place).'
    }
    Write-Rapport ''
    if (-not (Confirmer 'Continuer ?')) {
        Write-Info 'Abandon. Aucun fichier n''a été supprimé.'
        Write-Info 'Astuce : lancez le script sans -Executer pour voir ce qu''il ferait.'
        exit 0
    }
}


# ===========================================================================
# Passage sur les emplacements
# ===========================================================================

Write-Section 'DÉTAIL'

$totalOctets = [long]0
$totalFichiers = 0
$totalEchecs = 0
$lignes = @()

$emplacements = @(Get-EmplacementsNettoyage | Where-Object { $Categories -contains $_.Categorie })

foreach ($emplacement in $emplacements) {

    if ($emplacement.Admin -and -not $estAdministrateur) {
        Write-Rapport ("  {0} {1}" -f (Format-Colonne $emplacement.Nom 40), 'ignoré (droits administrateur requis)') 'DarkGray'
        continue
    }

    $chemins = @(Resolve-MotifsChemin -Motifs $emplacement.Motifs)
    if ($chemins.Count -eq 0) { continue }

    Write-Progress -Activity 'Nettoyage' -Status $emplacement.Nom -PercentComplete -1

    $octets = [long]0
    $fichiers = 0
    $echecs = 0

    foreach ($chemin in $chemins) {
        $arguments = @{
            Chemin     = $chemin
            Simulation = (-not $Executer)
            Corbeille  = $VersCorbeille
        }
        # Le filtre d'âge ne vaut que pour les temporaires : un cache de
        # navigateur peut être vidé intégralement sans conséquence.
        if ($emplacement.Categorie -eq 'temp') { $arguments['PlusVieuxQue'] = $limiteAge }

        $resultat = Remove-Cible @arguments
        $octets += $resultat.Octets
        $fichiers += $resultat.Fichiers
        $echecs += $resultat.Echecs
    }

    if ($octets -eq 0 -and $fichiers -eq 0 -and $echecs -eq 0) { continue }

    $totalOctets += $octets
    $totalFichiers += $fichiers
    $totalEchecs += $echecs

    $verbe = if ($Executer) { 'libéré' } else { 'récupérable' }
    Write-Rapport ("  {0} {1,10} {2}   {3:N0} fichier(s)" -f `
        (Format-Colonne $emplacement.Nom 40), (Format-Taille $octets), $verbe, $fichiers) 'Green'

    if ($echecs -gt 0) {
        Write-Rapport ("      {0:N0} fichier(s) verrouillés, laissés en place" -f $echecs) 'DarkYellow'
    }
    if (-not [string]::IsNullOrWhiteSpace($emplacement.Note)) {
        Write-Rapport ("      {0}" -f $emplacement.Note) 'DarkGray'
    }

    $lignes += [pscustomobject]@{ Nom = $emplacement.Nom; Octets = $octets; Fichiers = $fichiers }
}

Write-Progress -Activity 'Nettoyage' -Completed


# ===========================================================================
# Corbeille
# ===========================================================================

if ($Categories -contains 'corbeille') {

    $tailleCorbeille = [long]0
    try {
        foreach ($volume in (Get-CimInstance -ClassName Win32_LogicalDisk -Filter 'DriveType = 3' -ErrorAction Stop)) {
            $cheminCorbeille = Join-Path $volume.DeviceID '$Recycle.Bin'
            if (Test-Path -LiteralPath $cheminCorbeille) {
                $tailleCorbeille += (Get-TailleDossier -Chemin $cheminCorbeille).Octets
            }
        }
    }
    catch { }

    if ($tailleCorbeille -gt 0) {
        if ($Executer) {
            try {
                Clear-RecycleBin -Force -ErrorAction Stop
                $totalOctets += $tailleCorbeille
                Write-Rapport ("  {0} {1,10} libéré" -f (Format-Colonne 'Corbeille' 40), (Format-Taille $tailleCorbeille)) 'Green'
                $lignes += [pscustomobject]@{ Nom = 'Corbeille'; Octets = $tailleCorbeille; Fichiers = 0 }
            }
            catch {
                Write-Attention "Corbeille non vidée : $($_.Exception.Message)"
            }
        }
        else {
            $totalOctets += $tailleCorbeille
            Write-Rapport ("  {0} {1,10} récupérable" -f (Format-Colonne 'Corbeille' 40), (Format-Taille $tailleCorbeille)) 'Green'
            Write-Rapport '      Attention : vider la corbeille est définitif.' 'DarkGray'
            $lignes += [pscustomobject]@{ Nom = 'Corbeille'; Octets = $tailleCorbeille; Fichiers = 0 }
        }
    }
}


# ===========================================================================
# Bilan
# ===========================================================================

Write-Section 'BILAN'

if ($totalOctets -eq 0) {
    Write-Ok 'Rien à nettoyer : tout est déjà propre.'
}
elseif ($Executer) {
    Write-Ok ("{0} libérés, {1:N0} fichier(s) supprimés." -f (Format-Taille $totalOctets), $totalFichiers)
    if ($totalEchecs -gt 0) {
        Write-Attention ("{0:N0} fichier(s) verrouillés n'ont pas pu être supprimés." -f $totalEchecs)
        Write-Info 'Fermez vos navigateurs et vos logiciels ouverts, puis relancez pour récupérer le reste.'
    }
}
else {
    Write-Ok ("{0} seraient libérés, sur {1:N0} fichier(s)." -f (Format-Taille $totalOctets), $totalFichiers)
    Write-Rapport ''
    Write-Conseil 'Pour appliquer réellement, relancez avec  -Executer'
}


# ===========================================================================
# Ce que ce script ne fait pas volontairement
# ===========================================================================

$signales = @()
foreach ($signale in (Get-EmplacementsSignales)) {
    if ([string]::IsNullOrWhiteSpace($signale.Chemin) -or -not (Test-Path -LiteralPath $signale.Chemin)) { continue }
    $mesure = Get-TailleDossier -Chemin $signale.Chemin
    if ($mesure.Octets -lt 500MB) { continue }
    $signales += [pscustomobject]@{ Nom = $signale.Nom; Octets = $mesure.Octets; Remede = $signale.Remede }
}

if ($signales.Count -gt 0) {
    Write-Section 'À TRAITER AUTREMENT'
    Write-Info 'Ces emplacements sont volumineux mais demandent un outil Windows dédié :'
    Write-Rapport ''
    foreach ($signale in ($signales | Sort-Object -Property Octets -Descending)) {
        Write-Rapport ("  {0} {1,10}" -f (Format-Colonne $signale.Nom 38), (Format-Taille $signale.Octets)) 'Yellow'
        Write-Rapport ("      {0}" -f $signale.Remede) 'DarkGray'
    }
}

$prefixe = if ($Executer) { 'nettoyage' } else { 'nettoyage_simulation' }
Save-Rapport -Chemin (New-CheminRapport -Prefixe $prefixe)
