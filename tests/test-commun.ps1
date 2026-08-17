# Tests unitaires de scripts/lib/Commun.ps1.
# Lancer :  pwsh -File tests/test-commun.ps1   (ou powershell -File ...)
# N'ecrit que dans un dossier temporaire, supprime a la fin.

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..' 'scripts' 'lib' 'Commun.ps1')

$echecs = 0
function Verifier {
    param([string]$Nom, $Obtenu, $Attendu)
    if ("$Obtenu" -eq "$Attendu") {
        Write-Host ("  OK    {0}  =>  {1}" -f $Nom, $Obtenu)
    }
    else {
        Write-Host ("  ECHEC {0}  =>  obtenu [{1}] attendu [{2}]" -f $Nom, $Obtenu, $Attendu)
        $script:echecs++
    }
}

# Forcer une culture stable pour que les tests de format soient reproductibles.
[System.Threading.Thread]::CurrentThread.CurrentCulture = [System.Globalization.CultureInfo]::GetCultureInfo('en-US')

Write-Host "`n== Format-Taille =="
Verifier 'octets'   (Format-Taille 512)              '512 o'
Verifier 'kilo'     (Format-Taille 2048)             '2 Ko'
Verifier 'mega'     (Format-Taille (5.5 * 1MB))      '5.5 Mo'
Verifier 'giga'     (Format-Taille (3 * 1GB))        '3.00 Go'
Verifier 'tera'     (Format-Taille (2 * 1TB))        '2.00 To'
Verifier 'zero'     (Format-Taille 0)                '0 o'

Write-Host "`n== Format-Colonne =="
Verifier 'padding'    (Format-Colonne 'abc' 6)       'abc   '
Verifier 'troncature' (Format-Colonne 'abcdefgh' 5)  "abcd$([char]0x2026)"
Verifier 'exact'      (Format-Colonne 'abcde' 5)     'abcde'
Verifier 'vide'       (Format-Colonne '' 3)          '   '

Write-Host "`n== Format-Barre =="
Verifier 'vide'    (Format-Barre 0 10)    '[----------]'
Verifier 'plein'   (Format-Barre 100 10)  '[##########]'
Verifier 'moitie'  (Format-Barre 50 10)   '[#####-----]'
Verifier 'depasse' (Format-Barre 250 10)  '[##########]'
Verifier 'negatif' (Format-Barre -30 10)  '[----------]'

Write-Host "`n== Categories =="
$index = New-IndexCategories
Verifier 'jpg'      (Get-CategorieFichier -Extension '.jpg' -Index $index)   'Images'
Verifier 'JPG maj'  (Get-CategorieFichier -Extension '.JPG' -Index $index)   'Images'
Verifier 'pdf'      (Get-CategorieFichier -Extension '.pdf' -Index $index)   'PDF'
Verifier 'xlsx'     (Get-CategorieFichier -Extension '.xlsx' -Index $index)  'Tableurs'
Verifier 'exe'      (Get-CategorieFichier -Extension '.exe' -Index $index)   'Installateurs'
Verifier 'ps1'      (Get-CategorieFichier -Extension '.ps1' -Index $index)   'Scripts'
Verifier 'py'       (Get-CategorieFichier -Extension '.py' -Index $index)    'Code'
Verifier 'inconnu'  (Get-CategorieFichier -Extension '.zzz' -Index $index)   'Divers'
Verifier 'sans ext' (Get-CategorieFichier -Extension '' -Index $index)       'Divers'

# Aucune extension ne doit apparaitre dans deux categories a la fois.
$vues = @{}
$collisions = 0
foreach ($entree in (Get-TableCategories).GetEnumerator()) {
    foreach ($ext in $entree.Value) {
        if ($vues.ContainsKey($ext)) {
            Write-Host ("  ECHEC extension en double : {0} ({1} et {2})" -f $ext, $vues[$ext], $entree.Key)
            $collisions++
        }
        $vues[$ext] = $entree.Key
    }
}
Verifier 'extensions uniques' $collisions 0

Write-Host "`n== Get-CheminUnique =="
$bac = Join-Path ([System.IO.Path]::GetTempPath()) ('test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $bac -Force | Out-Null

$f1 = Join-Path $bac 'photo.jpg'
Verifier 'libre' (Get-CheminUnique $f1) $f1
Set-Content -LiteralPath $f1 -Value 'x'
Verifier 'pris 1' (Get-CheminUnique $f1) (Join-Path $bac 'photo (1).jpg')
Set-Content -LiteralPath (Join-Path $bac 'photo (1).jpg') -Value 'x'
Verifier 'pris 2' (Get-CheminUnique $f1) (Join-Path $bac 'photo (2).jpg')

$sansExt = Join-Path $bac 'LISEZMOI'
Set-Content -LiteralPath $sansExt -Value 'x'
Verifier 'sans extension' (Get-CheminUnique $sansExt) (Join-Path $bac 'LISEZMOI (1)')

Write-Host "`n== Get-TailleDossier =="
$arbre = Join-Path $bac 'arbre'
New-Item -ItemType Directory -Path (Join-Path $arbre 'sous') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $arbre 'a.txt') -Value ('a' * 100) -NoNewline
Set-Content -LiteralPath (Join-Path $arbre 'sous/b.txt') -Value ('b' * 200) -NoNewline
$mesure = Get-TailleDossier -Chemin $arbre
Verifier 'recursif octets'   $mesure.Octets   300
Verifier 'recursif fichiers' $mesure.Fichiers 2
$mesurePlate = Get-TailleDossier -Chemin $arbre -SansRecursion
Verifier 'non recursif octets' $mesurePlate.Octets 100
$mesureVide = Get-TailleDossier -Chemin (Join-Path $bac 'nexiste-pas')
Verifier 'dossier absent' $mesureVide.Octets 0

Write-Host "`n== Resolve-MotifsChemin =="
New-Item -ItemType Directory -Path (Join-Path $bac 'cache/p1/Cache') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $bac 'cache/p2/Cache') -Force | Out-Null
$resolus = @(Resolve-MotifsChemin -Motifs @((Join-Path $bac 'cache/*/Cache')))
Verifier 'joker deux profils' $resolus.Count 2
$absents = @(Resolve-MotifsChemin -Motifs @((Join-Path $bac 'nexiste-pas'), ''))
Verifier 'motifs absents' $absents.Count 0
$directs = @(Resolve-MotifsChemin -Motifs @($arbre))
Verifier 'chemin direct' $directs.Count 1

Write-Host "`n== Measure-Emplacement =="
$emplacement = [pscustomobject]@{ Nom = 'test'; Motifs = @($arbre, (Join-Path $arbre 'a.txt')) }
$m = Measure-Emplacement -Emplacement $emplacement
Verifier 'dossier + fichier isole' $m.Octets 400

Write-Host "`n== Test-FichierLocal =="
$normal = Get-Item -LiteralPath (Join-Path $arbre 'a.txt')
Verifier 'fichier normal' (Test-FichierLocal -Fichier $normal) 'True'

Remove-Item -LiteralPath $bac -Recurse -Force -ErrorAction SilentlyContinue

Write-Host ''
if ($echecs -eq 0) { Write-Host "TOUS LES TESTS PASSENT" -ForegroundColor Green; exit 0 }
else { Write-Host "$echecs ECHEC(S)" -ForegroundColor Red; exit 1 }
