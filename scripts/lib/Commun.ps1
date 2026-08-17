#Requires -Version 5.1
<#
    Commun.ps1 — Fonctions partagées par la boîte à outils « Rangement PC ».

    Ce fichier ne fait rien tout seul : il est chargé par les autres scripts
    via  . (Join-Path $PSScriptRoot 'lib\Commun.ps1')

    Compatible Windows PowerShell 5.1 (installé d'origine sur Windows)
    et PowerShell 7 ou supérieur.
#>

# On veut continuer malgré les erreurs d'accès (dossiers système protégés),
# chaque appel sensible gère son erreur explicitement.
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'Continue'

try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }


# ---------------------------------------------------------------------------
# Affichage
# ---------------------------------------------------------------------------

function Write-Titre {
    param([Parameter(Mandatory = $true)][string]$Texte)
    $ligne = '=' * 76
    Write-Rapport ''
    Write-Rapport $ligne 'Cyan'
    Write-Rapport ("  " + $Texte) 'Cyan'
    Write-Rapport $ligne 'Cyan'
}

function Write-Section {
    param([Parameter(Mandatory = $true)][string]$Texte)
    Write-Rapport ''
    Write-Rapport ("--- " + $Texte + " " + ('-' * [Math]::Max(1, 72 - $Texte.Length))) 'DarkCyan'
}

function Write-Info      { param([string]$Texte = '') Write-Rapport ("  " + $Texte) 'Gray' }
function Write-Ok        { param([string]$Texte = '') Write-Rapport ("  [OK]  " + $Texte) 'Green' }
function Write-Attention { param([string]$Texte = '') Write-Rapport ("  [!]   " + $Texte) 'Yellow' }
function Write-Probleme  { param([string]$Texte = '') Write-Rapport ("  [X]   " + $Texte) 'Red' }
function Write-Conseil   { param([string]$Texte = '') Write-Rapport ("  ->    " + $Texte) 'Magenta' }


# ---------------------------------------------------------------------------
# Rapport : tout ce qui est affiché est aussi mémorisé pour être enregistré
# ---------------------------------------------------------------------------

function Initialize-Rapport {
    $Global:RangementPcRapport = New-Object System.Collections.Generic.List[string]
}

function Write-Rapport {
    param(
        [string]$Texte = '',
        [string]$Couleur = 'Gray'
    )
    Write-Host $Texte -ForegroundColor $Couleur
    if ($null -ne $Global:RangementPcRapport) {
        [void]$Global:RangementPcRapport.Add($Texte)
    }
}

function Get-DossierRapports {
    <# Dossier où sont déposés rapports, journaux et fichiers d'annulation. #>
    $documents = [Environment]::GetFolderPath('MyDocuments')
    if ([string]::IsNullOrWhiteSpace($documents)) {
        $documents = Join-Path $env:USERPROFILE 'Documents'
    }
    $dossier = Join-Path $documents 'Rangement-PC'
    if (-not (Test-Path -LiteralPath $dossier)) {
        New-Item -ItemType Directory -Path $dossier -Force -ErrorAction SilentlyContinue | Out-Null
    }
    return $dossier
}

function New-CheminRapport {
    param(
        [Parameter(Mandatory = $true)][string]$Prefixe,
        [string]$Extension = 'txt'
    )
    $horodatage = Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'
    return (Join-Path (Get-DossierRapports) ('{0}_{1}.{2}' -f $Prefixe, $horodatage, $Extension))
}

function Save-Rapport {
    param([Parameter(Mandatory = $true)][string]$Chemin)
    if ($null -eq $Global:RangementPcRapport) { return }
    try {
        Set-Content -LiteralPath $Chemin -Value $Global:RangementPcRapport -Encoding UTF8 -ErrorAction Stop
        Write-Host ''
        Write-Host ("  Rapport enregistré : " + $Chemin) -ForegroundColor Green
    }
    catch {
        Write-Host ("  Impossible d'enregistrer le rapport : " + $_.Exception.Message) -ForegroundColor Red
    }
}


# ---------------------------------------------------------------------------
# Formatage
# ---------------------------------------------------------------------------

function Format-Taille {
    param([double]$Octets = 0)
    if ($Octets -ge 1TB) { return ('{0:N2} To' -f ($Octets / 1TB)) }
    if ($Octets -ge 1GB) { return ('{0:N2} Go' -f ($Octets / 1GB)) }
    if ($Octets -ge 1MB) { return ('{0:N1} Mo' -f ($Octets / 1MB)) }
    if ($Octets -ge 1KB) { return ('{0:N0} Ko' -f ($Octets / 1KB)) }
    return ('{0:N0} o' -f $Octets)
}

function Format-Colonne {
    <# Complète ou tronque une chaîne pour obtenir une largeur fixe. #>
    param(
        [string]$Texte = '',
        [Parameter(Mandatory = $true)][int]$Largeur
    )
    if ($Texte.Length -gt $Largeur) {
        if ($Largeur -le 1) { return $Texte.Substring(0, $Largeur) }
        return ($Texte.Substring(0, $Largeur - 1) + '…')
    }
    return $Texte.PadRight($Largeur)
}

function Format-Barre {
    <# Petite barre de progression textuelle, ex. [#####-----] #>
    param(
        [double]$Pourcentage = 0,
        [int]$Largeur = 20
    )
    $p = [Math]::Max(0, [Math]::Min(100, $Pourcentage))
    $pleins = [int][Math]::Round(($p / 100) * $Largeur)
    return ('[' + ('#' * $pleins) + ('-' * ($Largeur - $pleins)) + ']')
}


# ---------------------------------------------------------------------------
# Système
# ---------------------------------------------------------------------------

function Test-Windows {
    if ($null -ne $env:OS -and $env:OS -eq 'Windows_NT') { return $true }
    if ($null -ne (Get-Variable -Name IsWindows -ErrorAction SilentlyContinue)) { return [bool]$IsWindows }
    return $false
}

function Assert-Windows {
    <# Arrête proprement le script s'il ne tourne pas sur Windows. #>
    if (-not (Test-Windows)) {
        Write-Host ''
        Write-Host '  Ces scripts sont conçus pour Windows uniquement.' -ForegroundColor Red
        Write-Host ''
        exit 1
    }
}

function Test-Administrateur {
    try {
        $identite = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($identite)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    }
    catch { return $false }
}


# ---------------------------------------------------------------------------
# Chemins usuels
# ---------------------------------------------------------------------------

function Get-CheminTelechargements {
    # Le dossier Téléchargements n'a pas d'API .NET dédiée : on lit la base de
    # registre, qui tient compte d'un éventuel déplacement du dossier.
    $guid = '{374DE290-123F-4565-9164-39C4925E467B}'
    $cle = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders'
    try {
        $valeur = Get-ItemPropertyValue -Path $cle -Name $guid -ErrorAction Stop
        if (-not [string]::IsNullOrWhiteSpace($valeur) -and (Test-Path -LiteralPath $valeur)) {
            return $valeur
        }
    }
    catch { }
    return (Join-Path $env:USERPROFILE 'Downloads')
}

function Get-CheminBureau {
    $chemin = [Environment]::GetFolderPath('Desktop')
    if ([string]::IsNullOrWhiteSpace($chemin)) {
        $chemin = Join-Path $env:USERPROFILE 'Desktop'
    }
    return $chemin
}

function Get-CheminDocuments {
    $chemin = [Environment]::GetFolderPath('MyDocuments')
    if ([string]::IsNullOrWhiteSpace($chemin)) {
        $chemin = Join-Path $env:USERPROFILE 'Documents'
    }
    return $chemin
}


# ---------------------------------------------------------------------------
# Mesure de taille
# ---------------------------------------------------------------------------

function Get-TailleDossier {
    <#
        Retourne un objet { Octets, Fichiers, Inaccessibles } pour un dossier.
        Les dossiers protégés sont ignorés au lieu de faire échouer la mesure.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Chemin,
        [switch]$SansRecursion
    )

    $total = [long]0
    $nombre = 0
    $erreurs = @()

    if ([string]::IsNullOrWhiteSpace($Chemin) -or -not (Test-Path -LiteralPath $Chemin)) {
        return [pscustomobject]@{ Octets = $total; Fichiers = $nombre; Inaccessibles = 0 }
    }

    $parametres = @{
        LiteralPath = $Chemin
        File        = $true
        Force       = $true
        ErrorAction = 'SilentlyContinue'
    }
    if (-not $SansRecursion) { $parametres['Recurse'] = $true }

    foreach ($fichier in (Get-ChildItem @parametres -ErrorVariable +erreurs)) {
        $total += $fichier.Length
        $nombre++
    }

    return [pscustomobject]@{
        Octets        = $total
        Fichiers      = $nombre
        Inaccessibles = @($erreurs).Count
    }
}


# ---------------------------------------------------------------------------
# Suppression
# ---------------------------------------------------------------------------

function Test-FichierLocal {
    <#
        Vrai si le contenu du fichier est réellement présent sur le disque.

        Faux pour les liens et les fichiers « à la demande » de OneDrive :
        leur contenu est dans le nuage, et y toucher (par exemple pour
        calculer une empreinte) déclencherait un téléchargement complet.
    #>
    param([Parameter(Mandatory = $true)][System.IO.FileSystemInfo]$Fichier)

    $attributs = [int]$Fichier.Attributes

    if ($attributs -band 0x400) { return $false }      # point d'analyse (lien, jonction)
    if ($attributs -band 0x1000) { return $false }     # hors ligne
    if ($attributs -band 0x400000) { return $false }   # OneDrive « à la demande »

    return $true
}

function Get-CheminUnique {
    <#
        Si le chemin est déjà pris, renvoie « nom (1).ext », « nom (2).ext »...
        Aucun fichier n'est donc jamais écrasé.
    #>
    param([Parameter(Mandatory = $true)][string]$Chemin)

    if (-not (Test-Path -LiteralPath $Chemin)) { return $Chemin }

    $dossier = Split-Path -Path $Chemin -Parent
    $nom = [System.IO.Path]::GetFileNameWithoutExtension($Chemin)
    $extension = [System.IO.Path]::GetExtension($Chemin)

    for ($index = 1; $index -le 9999; $index++) {
        $candidat = Join-Path $dossier ('{0} ({1}){2}' -f $nom, $index, $extension)
        if (-not (Test-Path -LiteralPath $candidat)) { return $candidat }
    }

    throw "Impossible de trouver un nom libre pour $Chemin"
}

function Remove-VersCorbeille {
    <#
        Envoie un fichier ou un dossier à la corbeille (récupérable), au lieu
        de le supprimer définitivement. Retourne $true en cas de succès.
    #>
    param([Parameter(Mandatory = $true)][string]$Chemin)

    try {
        Add-Type -AssemblyName Microsoft.VisualBasic -ErrorAction Stop
    }
    catch {
        Write-Probleme "Corbeille indisponible sur ce système : $($_.Exception.Message)"
        return $false
    }

    try {
        if (Test-Path -LiteralPath $Chemin -PathType Container) {
            [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory(
                $Chemin,
                [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
                [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
        }
        else {
            [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile(
                $Chemin,
                [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
                [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
        }
        return $true
    }
    catch {
        return $false
    }
}


# ---------------------------------------------------------------------------
# Interaction
# ---------------------------------------------------------------------------

function Confirmer {
    <# Pose une question fermée. Retourne $true pour oui, $false pour non. #>
    param(
        [Parameter(Mandatory = $true)][string]$Question,
        [switch]$OuiParDefaut
    )

    $suffixe = if ($OuiParDefaut) { '[O/n]' } else { '[o/N]' }

    while ($true) {
        $reponse = "$(Read-Host "  $Question $suffixe")".Trim().ToLowerInvariant()
        if ($reponse -eq '') { return [bool]$OuiParDefaut }
        if ($reponse -in @('o', 'oui', 'y', 'yes')) { return $true }
        if ($reponse -in @('n', 'non', 'no')) { return $false }
        Write-Host "  Réponse non comprise : tapez o pour oui, n pour non." -ForegroundColor Yellow
    }
}

function Write-ModeSimulation {
    <# Bandeau rappelant qu'aucune modification n'est effectuée. #>
    Write-Rapport ''
    Write-Rapport '  +--------------------------------------------------------------------+' 'Yellow'
    Write-Rapport '  |  MODE SIMULATION : rien ne sera modifié ni supprimé.               |' 'Yellow'
    Write-Rapport "  |  Relancez avec l'option  -Executer  pour appliquer réellement.     |" 'Yellow'
    Write-Rapport '  +--------------------------------------------------------------------+' 'Yellow'
}

function Write-ModeReel {
    Write-Rapport ''
    Write-Rapport '  +--------------------------------------------------------------------+' 'Red'
    Write-Rapport '  |  MODE RÉEL : les fichiers vont être déplacés ou supprimés.         |' 'Red'
    Write-Rapport '  +--------------------------------------------------------------------+' 'Red'
}


# ---------------------------------------------------------------------------
# Catalogue des emplacements nettoyables
#
# Cette liste est LA référence unique, partagée par 1-audit.ps1 (qui mesure)
# et 3-nettoyer.ps1 (qui vide). Les deux scripts parlent donc forcément du
# même périmètre : ce que l'audit annonce est exactement ce qui sera vidé.
# ---------------------------------------------------------------------------

function Resolve-MotifsChemin {
    <#
        Transforme une liste de chemins — pouvant contenir des jokers * ou ? —
        en liste de chemins réels existants.
    #>
    param([string[]]$Motifs)

    $resultats = @()
    foreach ($motif in $Motifs) {
        if ([string]::IsNullOrWhiteSpace($motif)) { continue }

        if ($motif -match '[\*\?]') {
            foreach ($trouve in (Resolve-Path -Path $motif -ErrorAction SilentlyContinue)) {
                $resultats += $trouve.Path
            }
        }
        elseif (Test-Path -LiteralPath $motif) {
            $resultats += $motif
        }
    }
    return $resultats
}

function Get-EmplacementsNettoyage {
    <#
        Emplacements que l'on peut vider sans rien casser.

        Categorie    : regroupement pour les options du script de nettoyage.
        Motifs       : chemins, jokers autorisés.
        Admin        : nécessite des droits administrateur.
        Note         : précision affichée à l'utilisateur.

        IMPORTANT : on ne vise QUE des dossiers de cache. Jamais les profils
        navigateur complets, qui contiennent mots de passe, favoris,
        historique et cookies.
    #>

    $navigateurs = @(
        @{ Nom = 'Chrome'; Base = (Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data') },
        @{ Nom = 'Edge'; Base = (Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data') },
        @{ Nom = 'Brave'; Base = (Join-Path $env:LOCALAPPDATA 'BraveSoftware\Brave-Browser\User Data') },
        @{ Nom = 'Opera'; Base = (Join-Path $env:APPDATA 'Opera Software\Opera Stable') },
        @{ Nom = 'Vivaldi'; Base = (Join-Path $env:LOCALAPPDATA 'Vivaldi\User Data') }
    )

    $emplacements = @()

    $emplacements += [pscustomobject]@{
        Nom = 'Fichiers temporaires (votre compte)'
        Categorie = 'temp'; Admin = $false
        Motifs = @($env:TEMP)
        Note = 'Fichiers de travail abandonnés par les logiciels.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Fichiers temporaires (Windows)'
        Categorie = 'temp'; Admin = $true
        Motifs = @((Join-Path $env:SystemRoot 'Temp'))
        Note = 'Nécessite de lancer le script en administrateur.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Rapports d''erreur Windows'
        Categorie = 'journaux'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WER\ReportArchive'),
                   (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WER\ReportQueue'))
        Note = 'Comptes rendus de plantages déjà envoyés ou périmés.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Vignettes de l''explorateur'
        Categorie = 'miniatures'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer\thumbcache_*.db'),
                   (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer\iconcache_*.db'))
        Note = 'Se reconstruisent toutes seules. Fermez l''explorateur si elles résistent.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Cache de polices et de shaders'
        Categorie = 'miniatures'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'D3DSCache'),
                   (Join-Path $env:LOCALAPPDATA 'NVIDIA\DXCache'),
                   (Join-Path $env:LOCALAPPDATA 'AMD\DxCache'))
        Note = 'Se reconstruit automatiquement au prochain jeu ou logiciel 3D.'
    }

    foreach ($navigateur in $navigateurs) {
        $base = $navigateur.Base
        if ([string]::IsNullOrWhiteSpace($base)) { continue }

        if ($navigateur.Nom -eq 'Opera') {
            $motifs = @((Join-Path $base 'Cache'), (Join-Path $base 'Code Cache'), (Join-Path $base 'GPUCache'))
        }
        else {
            # Le * couvre « Default », « Profile 1 », « Profile 2 »...
            $motifs = @((Join-Path $base '*\Cache\Cache_Data'),
                        (Join-Path $base '*\Code Cache'),
                        (Join-Path $base '*\GPUCache'),
                        (Join-Path $base '*\Service Worker\CacheStorage'),
                        (Join-Path $base 'ShaderCache'),
                        (Join-Path $base 'GrShaderCache'))
        }

        $emplacements += [pscustomobject]@{
            Nom = ('Cache {0}' -f $navigateur.Nom)
            Categorie = 'navigateurs'; Admin = $false
            Motifs = $motifs
            Note = 'Pages en cache uniquement. Mots de passe, favoris et historique intacts.'
        }
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Cache Firefox'
        Categorie = 'navigateurs'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'Mozilla\Firefox\Profiles\*\cache2'),
                   (Join-Path $env:LOCALAPPDATA 'Mozilla\Firefox\Profiles\*\startupCache'))
        Note = 'Pages en cache uniquement. Mots de passe, favoris et historique intacts.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Cache npm (Node.js)'
        Categorie = 'developpement'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'npm-cache'), (Join-Path $env:APPDATA 'npm-cache'))
        Note = 'Paquets retéléchargés au besoin.'
    }

    $emplacements += [pscustomobject]@{
        Nom = 'Cache pip (Python)'
        Categorie = 'developpement'; Admin = $false
        Motifs = @((Join-Path $env:LOCALAPPDATA 'pip\Cache'))
        Note = 'Paquets retéléchargés au besoin.'
    }

    return $emplacements
}

function Get-EmplacementsSignales {
    <#
        Emplacements volumineux que ces scripts NE touchent PAS, parce que les
        vider proprement demande un outil Windows dédié. On se contente de les
        mesurer et de dire quoi utiliser.
    #>
    return @(
        [pscustomobject]@{
            Nom = 'Cache de Windows Update'
            Chemin = (Join-Path $env:SystemRoot 'SoftwareDistribution\Download')
            Remede = 'Nettoyage de disque (cleanmgr) > Nettoyer les fichiers système'
        },
        [pscustomobject]@{
            Nom = 'Ancienne installation de Windows'
            Chemin = (Join-Path $env:SystemDrive '\Windows.old')
            Remede = 'Paramètres > Système > Stockage > Recommandations de nettoyage'
        },
        [pscustomobject]@{
            Nom = 'Dossier Téléchargements'
            Chemin = (Get-CheminTelechargements)
            Remede = 'À trier vous-même : voir 2-ranger.ps1 (rien n''y est supprimé automatiquement)'
        }
    )
}

function Measure-Emplacement {
    <#
        Mesure un emplacement du catalogue : résout ses motifs, additionne le
        poids des dossiers et fichiers correspondants.
    #>
    param([Parameter(Mandatory = $true)][object]$Emplacement)

    $octets = [long]0
    $fichiers = 0
    $chemins = @(Resolve-MotifsChemin -Motifs $Emplacement.Motifs)

    foreach ($chemin in $chemins) {
        if (Test-Path -LiteralPath $chemin -PathType Container) {
            $mesure = Get-TailleDossier -Chemin $chemin
            $octets += $mesure.Octets
            $fichiers += $mesure.Fichiers
        }
        else {
            try {
                $element = Get-Item -LiteralPath $chemin -Force -ErrorAction Stop
                $octets += $element.Length
                $fichiers++
            }
            catch { }
        }
    }

    return [pscustomobject]@{
        Octets   = $octets
        Fichiers = $fichiers
        Chemins  = $chemins
    }
}


# ---------------------------------------------------------------------------
# Catégories de fichiers (utilisées par l'audit et par le rangement)
# ---------------------------------------------------------------------------

function Get-TableCategories {
    return [ordered]@{
        'Images'        = @('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.heic', '.heif',
                            '.tif', '.tiff', '.svg', '.ico', '.raw', '.cr2', '.cr3', '.nef', '.arw', '.dng', '.psd', '.ai')
        # .ts est volontairement absent d'ici : il désigne aussi bien un flux
        # vidéo qu'un fichier TypeScript. Il est classé dans « Code », le cas
        # le plus fréquent. Les flux vidéo utilisent .mts et .m2ts.
        'Videos'        = @('.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.mpg',
                            '.mpeg', '.m4v', '.3gp', '.mts', '.m2ts', '.vob')
        'Audio'         = @('.mp3', '.wav', '.flac', '.aac', '.ogg', '.oga', '.wma', '.m4a',
                            '.opus', '.aiff', '.mid', '.midi', '.amr')
        'PDF'           = @('.pdf')
        'Documents'     = @('.doc', '.docx', '.docm', '.odt', '.rtf', '.txt', '.md', '.tex',
                            '.pages', '.epub', '.mobi', '.azw3', '.djvu', '.xps')
        'Tableurs'      = @('.xls', '.xlsx', '.xlsm', '.xlsb', '.ods', '.csv', '.tsv', '.numbers')
        'Presentations' = @('.ppt', '.pptx', '.pptm', '.odp', '.key')
        'Archives'      = @('.zip', '.rar', '.7z', '.tar', '.gz', '.tgz', '.bz2', '.xz', '.cab', '.arj')
        'Images-disque' = @('.iso', '.img', '.vhd', '.vhdx', '.vmdk', '.dmg', '.bin', '.nrg')
        'Installateurs' = @('.exe', '.msi', '.msix', '.msixbundle', '.appx', '.appxbundle', '.msp')
        'Scripts'       = @('.bat', '.cmd', '.ps1', '.psm1', '.vbs', '.sh', '.reg')
        'Code'          = @('.py', '.js', '.mjs', '.ts', '.jsx', '.tsx', '.html', '.htm', '.css',
                            '.scss', '.sass', '.json', '.xml', '.yml', '.yaml', '.toml', '.ini',
                            '.c', '.h', '.cpp', '.hpp', '.cs', '.java', '.kt', '.rb', '.go',
                            '.rs', '.php', '.swift', '.sql', '.ipynb', '.r', '.m', '.lua', '.pl')
        'Polices'       = @('.ttf', '.otf', '.woff', '.woff2', '.fon', '.eot')
        'Modeles-3D'    = @('.stl', '.obj', '.fbx', '.blend', '.3mf', '.dae', '.skp', '.step', '.stp')
        'Torrents'      = @('.torrent')
        'Raccourcis'    = @('.lnk', '.url', '.website')
    }
}

function New-IndexCategories {
    <#
        Construit une table extension -> catégorie, à faire UNE fois avant de
        parcourir des milliers de fichiers (bien plus rapide qu'une recherche
        linéaire par fichier).
    #>
    $index = @{}
    foreach ($entree in (Get-TableCategories).GetEnumerator()) {
        foreach ($extension in $entree.Value) {
            $index[$extension] = $entree.Key
        }
    }
    return $index
}

function Get-CategorieFichier {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Extension,
        [hashtable]$Index
    )
    if ([string]::IsNullOrWhiteSpace($Extension)) { return 'Divers' }
    if ($null -eq $Index) { $Index = New-IndexCategories }

    $extension = $Extension.ToLowerInvariant()
    if ($Index.ContainsKey($extension)) { return $Index[$extension] }
    return 'Divers'
}

# Liste de toutes les catégories possibles, y compris « Divers ».
function Get-NomsCategories {
    $noms = @((Get-TableCategories).Keys)
    $noms += 'Divers'
    return $noms
}
