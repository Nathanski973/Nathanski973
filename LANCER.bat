@echo off
REM ---------------------------------------------------------------------
REM  Rangement et nettoyage du PC - lanceur
REM
REM  Double-cliquez sur ce fichier pour ouvrir le menu.
REM  Pour un nettoyage complet (fichiers temporaires de Windows), faites
REM  un clic droit > Executer en tant qu'administrateur.
REM ---------------------------------------------------------------------

REM Passe la console en UTF-8 pour que les accents s'affichent correctement.
chcp 65001 >nul 2>&1

title Rangement et nettoyage du PC
cd /d "%~dp0"

if not exist "%~dp0scripts\menu.ps1" (
    echo.
    echo   ERREUR : le dossier "scripts" est introuvable.
    echo   Verifiez que LANCER.bat est bien reste a cote du dossier "scripts".
    echo.
    pause
    exit /b 1
)

REM -ExecutionPolicy Bypass ne vaut que pour cette execution : le reglage
REM de la machine n'est pas modifie.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\menu.ps1"

if errorlevel 1 (
    echo.
    echo   Le menu s'est termine avec une erreur.
    echo.
    pause
)

exit /b 0
