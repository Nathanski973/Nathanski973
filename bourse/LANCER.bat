@echo off
REM ---------------------------------------------------------------------
REM  Tableau de bord boursier - lanceur
REM
REM  Double-cliquez sur ce fichier. Au premier lancement, il installe ce
REM  qu'il faut dans le dossier .venv (2 a 5 minutes), puis ouvre le
REM  tableau de bord dans votre navigateur.
REM
REM  Option : LANCER.bat -Demo  pour des donnees simulees, sans internet.
REM ---------------------------------------------------------------------

REM Passe la console en UTF-8 pour que les accents s'affichent correctement.
chcp 65001 >nul 2>&1

title Tableau de bord boursier
cd /d "%~dp0"

if not exist "%~dp0scripts\lancer.ps1" (
    echo.
    echo   ERREUR : le dossier "scripts" est introuvable.
    echo   Verifiez que LANCER.bat est bien reste a cote du dossier "scripts".
    echo.
    pause
    exit /b 1
)

REM -ExecutionPolicy Bypass ne vaut que pour cette execution : le reglage
REM de la machine n'est pas modifie.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\lancer.ps1" %*

if errorlevel 1 (
    echo.
    echo   Le lanceur s'est arrete avec une erreur : lisez les messages ci-dessus.
    echo.
    pause
)

exit /b 0
