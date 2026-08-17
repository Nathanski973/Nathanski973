#Requires -Version 5.1
<#
.SYNOPSIS
    Menu de la boîte à outils, pour ceux qui préfèrent éviter la ligne de commande.

.DESCRIPTION
    Lancé par LANCER.bat (double-clic). Propose les scripts dans un ordre
    logique et rappelle à chaque fois ce qui est réversible et ce qui ne l'est pas.
#>

. (Join-Path $PSScriptRoot 'lib\Commun.ps1')

Assert-Windows

function Invoke-Script {
    param(
        [Parameter(Mandatory = $true)][string]$Nom,
        [hashtable]$Arguments = @{}
    )

    $chemin = Join-Path $PSScriptRoot $Nom
    if (-not (Test-Path -LiteralPath $chemin)) {
        Write-Host "  Script introuvable : $chemin" -ForegroundColor Red
        return
    }

    Write-Host ''
    try {
        & $chemin @Arguments
    }
    catch {
        Write-Host ''
        Write-Host "  Le script s'est interrompu : $($_.Exception.Message)" -ForegroundColor Red
    }

    Write-Host ''
    Write-Host '  --- Appuyez sur une touche pour revenir au menu ---' -ForegroundColor DarkGray
    [void]$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
}

function Show-Menu {
    Clear-Host
    Write-Host ''
    Write-Host '  ==========================================================' -ForegroundColor Cyan
    Write-Host '            RANGEMENT ET NETTOYAGE DE VOTRE PC' -ForegroundColor Cyan
    Write-Host '  ==========================================================' -ForegroundColor Cyan
    Write-Host ''

    if (Test-Administrateur) {
        Write-Host '  Mode administrateur : le nettoyage sera complet.' -ForegroundColor Green
    }
    else {
        Write-Host '  Mode normal. Pour un nettoyage complet, faites un clic droit' -ForegroundColor DarkGray
        Write-Host '  sur LANCER.bat > Executer en tant qu''administrateur.' -ForegroundColor DarkGray
    }

    Write-Host ''
    Write-Host '  COMPRENDRE' -ForegroundColor White
    Write-Host '    1. Audit complet                      (ne modifie rien)' -ForegroundColor Gray
    Write-Host ''
    Write-Host '  RANGER' -ForegroundColor White
    Write-Host '    2. Voir ce qui serait rangé           (ne modifie rien)' -ForegroundColor Gray
    Write-Host '    3. Ranger pour de vrai                (réversible)' -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  NETTOYER' -ForegroundColor White
    Write-Host '    4. Voir ce qui serait supprimé        (ne modifie rien)' -ForegroundColor Gray
    Write-Host '    5. Nettoyer pour de vrai              (définitif)' -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  DOUBLONS' -ForegroundColor White
    Write-Host '    6. Chercher les fichiers en double    (ne modifie rien)' -ForegroundColor Gray
    Write-Host '    7. Supprimer les copies en trop       (vers la corbeille)' -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  DIVERS' -ForegroundColor White
    Write-Host '    8. Ouvrir le dossier des rapports' -ForegroundColor Gray
    Write-Host '    0. Quitter' -ForegroundColor Gray
    Write-Host ''
}

while ($true) {
    Show-Menu
    $choix = "$(Read-Host '  Votre choix')".Trim()

    switch ($choix) {
        '1' { Invoke-Script -Nom '1-audit.ps1' }
        '2' { Invoke-Script -Nom '2-ranger.ps1' }
        '3' { Invoke-Script -Nom '2-ranger.ps1' -Arguments @{ Executer = $true } }
        '4' { Invoke-Script -Nom '3-nettoyer.ps1' }
        '5' { Invoke-Script -Nom '3-nettoyer.ps1' -Arguments @{ Executer = $true } }
        '6' { Invoke-Script -Nom '4-doublons.ps1' }
        '7' { Invoke-Script -Nom '4-doublons.ps1' -Arguments @{ SupprimerDoublons = $true; Executer = $true } }
        '8' {
            $dossier = Get-DossierRapports
            Write-Host ''
            Write-Host "  $dossier" -ForegroundColor Gray
            try { Start-Process -FilePath 'explorer.exe' -ArgumentList $dossier }
            catch { Write-Host '  Ouverture impossible.' -ForegroundColor Red }
            Start-Sleep -Seconds 2
        }
        '0' {
            Write-Host ''
            Write-Host '  À bientôt.' -ForegroundColor Cyan
            Write-Host ''
            exit 0
        }
        default {
            Write-Host '  Choix non reconnu.' -ForegroundColor Yellow
            Start-Sleep -Seconds 1
        }
    }
}
