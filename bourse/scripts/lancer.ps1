#Requires -Version 5.1
<#
.SYNOPSIS
    Installe au premier lancement, puis ouvre le tableau de bord boursier.

.DESCRIPTION
    Lancé par LANCER.bat (double-clic). Étapes :
      1. trouve Python 3.10 ou plus récent (propose de l'installer avec winget) ;
      2. crée un environnement isolé .venv dans le dossier bourse ;
      3. installe les composants quand requirements.txt change ;
      4. met à jour yfinance une fois par semaine (Yahoo change souvent son site) ;
      5. démarre l'application et ouvre le navigateur.

    Rien n'est installé en dehors du dossier bourse, sauf Python lui-même si
    vous acceptez de l'installer. Supprimer le dossier .venv remet tout à zéro
    sans toucher à vos données (dossier data).

.PARAMETER Demo
    Démarre avec des données simulées (utile sans connexion internet).

.PARAMETER Port
    Port local de l'application (8501 par défaut).

.EXAMPLE
    .\lancer.ps1 -Demo
#>
[CmdletBinding()]
param(
    [switch]$Demo,
    [int]$Port = 8501
)

# Python et pip écrivent sur la sortie d'erreur même quand tout va bien :
# en mode 'Stop', Windows PowerShell 5.1 en ferait des erreurs bloquantes.
# Chaque appel externe vérifie donc lui-même $LASTEXITCODE, et sa sortie part
# vers l'écran (Out-Host) : sinon elle se mêlerait aux valeurs renvoyées.
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$racine = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $racine '.venv'
$pythonVenv = Join-Path $venv 'Scripts\python.exe'
$exigences = Join-Path $racine 'requirements.txt'
$adresse = "http://localhost:$Port"
# Test en 127.0.0.1 : l'application n'écoute qu'en IPv4, et Windows perd 2 s
# à essayer "localhost" en IPv6 d'abord, soit tout le délai accordé au test.
$sante = "http://127.0.0.1:$Port/_stcore/health"

$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'


function Write-Etape  { param([string]$Texte = '') Write-Host ''; Write-Host ("  " + $Texte) -ForegroundColor Cyan }
function Write-Info   { param([string]$Texte = '') Write-Host ("  " + $Texte) -ForegroundColor Gray }
function Write-Ok     { param([string]$Texte = '') Write-Host ("  [OK]  " + $Texte) -ForegroundColor Green }
function Write-Probleme { param([string]$Texte = '') Write-Host ("  [X]   " + $Texte) -ForegroundColor Red }


function Get-VersionPython {
    <# Renvoie la version (ex. 3.13) d'un interpréteur, ou $null s'il ne répond pas. #>
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [string[]]$Arguments = @()
    )
    $global:LASTEXITCODE = 0
    try {
        $sortie = & $Exe @Arguments -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    }
    catch {
        return $null
    }
    # Le faux python.exe du Microsoft Store répond par le code 9009.
    if ($LASTEXITCODE -ne 0 -or -not $sortie) { return $null }
    try { return [version](("$sortie").Trim()) } catch { return $null }
}


function Find-Python {
    <# Cherche un Python >= 3.10, en préférant les versions les mieux supportées. #>
    $candidats = New-Object System.Collections.Generic.List[object]

    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in @('3.13', '3.12', '3.14', '3.11', '3.10', '3')) {
            $candidats.Add([pscustomobject]@{ Exe = 'py'; Arguments = @("-$v") })
        }
    }
    foreach ($nom in @('python', 'python3')) {
        $commande = Get-Command $nom -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($commande) {
            $candidats.Add([pscustomobject]@{ Exe = $commande.Source; Arguments = @() })
        }
    }
    # Installations récentes pas encore visibles dans le PATH de cette fenêtre.
    foreach ($dossier in @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), $env:ProgramFiles)) {
        if ($dossier -and (Test-Path -LiteralPath $dossier)) {
            Get-ChildItem -LiteralPath $dossier -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue |
                Sort-Object Name -Descending |
                ForEach-Object {
                    $exe = Join-Path $_.FullName 'python.exe'
                    if (Test-Path -LiteralPath $exe) {
                        $candidats.Add([pscustomobject]@{ Exe = $exe; Arguments = @() })
                    }
                }
        }
    }

    foreach ($candidat in $candidats) {
        $version = Get-VersionPython -Exe $candidat.Exe -Arguments $candidat.Arguments
        if ($version -and $version -ge [version]'3.10') {
            return [pscustomobject]@{ Exe = $candidat.Exe; Arguments = $candidat.Arguments; Version = $version }
        }
    }
    return $null
}


function Install-Python {
    <# Propose d'installer Python 3.13 avec winget. Renvoie $true si l'installation a été lancée. #>
    Write-Etape 'Python est introuvable sur cet ordinateur.'
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Info 'Installez Python 3.13 depuis https://www.python.org/downloads/windows/'
        Write-Info 'en cochant « Add python.exe to PATH », puis relancez LANCER.bat.'
        return $false
    }
    $reponse = Read-Host '  Installer Python 3.13 maintenant avec winget, le gestionnaire de Windows ? [O/n]'
    if ($reponse -and ($reponse.Trim().ToLower() -notin @('o', 'oui', 'y', 'yes'))) {
        Write-Info 'Installation annulée.'
        return $false
    }
    & winget install -e --id Python.Python.3.13 --accept-package-agreements --accept-source-agreements | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Probleme "winget n'a pas pu installer Python (code $LASTEXITCODE)."
        Write-Info 'Installez-le depuis https://www.python.org/downloads/windows/ puis relancez LANCER.bat.'
        return $false
    }
    # Recharge le PATH pour voir le nouveau Python sans rouvrir la fenêtre.
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
    return $true
}


function Initialize-Venv {
    param([Parameter(Mandatory = $true)]$Python)
    if (Test-Path -LiteralPath $pythonVenv) {
        & $pythonVenv -c 'import sys' 2>$null
        if ($LASTEXITCODE -eq 0) { return $true }
        Write-Info "L'environnement .venv ne fonctionne plus (Python déplacé ou désinstallé ?) : recréation."
        Remove-Item -LiteralPath $venv -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Etape "Création de l'environnement isolé .venv (Python $($Python.Version))..."
    $argumentsPython = $Python.Arguments
    & $Python.Exe @argumentsPython -m venv $venv | Out-Host
    return (($LASTEXITCODE -eq 0) -and (Test-Path -LiteralPath $pythonVenv))
}


function Install-Composants {
    <# Installe les dépendances si requirements.txt a changé depuis la dernière fois. #>
    $empreinte = (Get-FileHash -LiteralPath $exigences -Algorithm SHA256).Hash
    $tampon = Join-Path $venv 'requirements.sha256'
    if ((Test-Path -LiteralPath $tampon) -and
        ((Get-Content -LiteralPath $tampon -Raw).Trim() -eq $empreinte)) {
        return $true
    }
    Write-Etape 'Installation des composants. Première fois : 2 à 5 minutes selon la connexion.'
    & $pythonVenv -m pip install --upgrade pip --quiet | Out-Host
    & $pythonVenv -m pip install -r $exigences | Out-Host
    if ($LASTEXITCODE -ne 0) { return $false }
    Set-Content -LiteralPath $tampon -Value $empreinte -Encoding Ascii
    Set-Content -LiteralPath (Join-Path $venv 'yfinance.date') -Value (Get-Date -Format 'yyyy-MM-dd') -Encoding Ascii
    Write-Ok 'Composants installés.'
    return $true
}


function Update-Yfinance {
    <# Yahoo modifie souvent son site : yfinance est corrigé en conséquence. #>
    $tampon = Join-Path $venv 'yfinance.date'
    $derniere = [datetime]::MinValue
    if (Test-Path -LiteralPath $tampon) {
        $texte = (Get-Content -LiteralPath $tampon -Raw).Trim()
        [void][datetime]::TryParseExact($texte, 'yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture,
            [Globalization.DateTimeStyles]::None, [ref]$derniere)
    }
    if (((Get-Date) - $derniere).TotalDays -lt 7) { return }
    Write-Info 'Mise à jour hebdomadaire de yfinance...'
    & $pythonVenv -m pip install --upgrade --quiet yfinance | Out-Host
    if ($LASTEXITCODE -eq 0) {
        Set-Content -LiteralPath $tampon -Value (Get-Date -Format 'yyyy-MM-dd') -Encoding Ascii
    }
    else {
        Write-Info 'Mise à jour impossible (pas de connexion ?) : on continue avec la version installée.'
    }
}


function Test-Application {
    <# Vrai si une instance répond déjà sur le port choisi. #>
    try {
        $reponse = Invoke-WebRequest -UseBasicParsing -Uri $sante -TimeoutSec 2
        return ($reponse.StatusCode -eq 200)
    }
    catch {
        return $false
    }
}


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

Write-Host ''
Write-Host '  Tableau de bord boursier' -ForegroundColor White
Write-Info $racine

if (Test-Application) {
    Write-Ok "L'application tourne déjà : ouverture de $adresse"
    Start-Process $adresse
    exit 0
}

$python = Find-Python
if (-not $python) {
    if (Install-Python) { $python = Find-Python }
    if (-not $python) {
        Write-Probleme 'Python reste introuvable.'
        Write-Info 'Fermez cette fenêtre et relancez LANCER.bat : une nouvelle fenêtre verra le Python installé.'
        exit 1
    }
}
Write-Ok "Python $($python.Version) trouvé."

if (-not (Initialize-Venv -Python $python)) {
    Write-Probleme "Impossible de créer l'environnement .venv."
    Write-Info "Vérifiez que le dossier n'est pas en lecture seule (évitez de lancer depuis le ZIP non extrait)."
    exit 1
}

if (-not (Install-Composants)) {
    Write-Probleme "L'installation des composants a échoué. Lisez les messages ci-dessus."
    Write-Info 'Causes fréquentes : pas de connexion internet, ou version de Python trop récente.'
    Write-Info 'Dans ce cas : winget install -e --id Python.Python.3.13, supprimez le dossier .venv, relancez.'
    exit 1
}

Update-Yfinance

if ($Demo) {
    $env:BOURSE_DEMO = '1'
    Write-Info 'Mode démonstration : données simulées.'
}

Write-Etape "Démarrage sur $adresse"
Write-Info "Le navigateur va s'ouvrir. Laissez cette fenêtre ouverte pendant l'utilisation."
Write-Info 'Pour arrêter : fermez cette fenêtre, ou Ctrl+C.'

# Ouvre le navigateur dès que le serveur répond (Streamlit est lancé en mode
# « headless » pour éviter sa question d'inscription au premier démarrage).
$ouverture = Start-Job -ArgumentList $adresse, $sante -ScriptBlock {
    param($url, $sante)
    $ProgressPreference = 'SilentlyContinue'
    for ($i = 0; $i -lt 120; $i++) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri $sante -TimeoutSec 2
            if ($r.StatusCode -eq 200) { Start-Process $url; return }
        }
        catch { }
        Start-Sleep -Milliseconds 500
    }
}

Push-Location -LiteralPath $racine
try {
    & $pythonVenv -m streamlit run app.py --server.port $Port
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
    Remove-Job -Job $ouverture -Force -ErrorAction SilentlyContinue
}
exit $code
