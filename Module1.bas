Attribute VB_Name = "Module1"
Option Explicit

' =====================================================================
'  SYNCHRONISATION  PROJETS  ->  FICHES STRUCTURES REFERENTES (SR)
'  Suivi des porteurs de projets LFDE - version 2026
'
'  Corrige :
'   - l'erreur de compilation de l'ancienne version (boucle For Each absente)
'   - les feuilles SR protegees : la macro les deprotege puis les reprotege
'   - le format particulier de l'onglet GDI (en-tetes en ligne 12, pas 6)
'   - la colonne "Emplois crees" (PROJETS) -> GDI colonne M
'   - la colonne "Structure Referente 2" (PROJETS col S) -> fiches colonne J
'   - la correspondance des noms : insensible aux apostrophes droites/courbes
'     et aux tirets simples/demi-cadratins (plus aucun projet "perdu")
'   - conserve les saisies manuelles de GDI (Nb RDV, Heures, Financement)
'   - signale les projets dont la structure n'a pas d'onglet dedie
'
'  Mapping colonnes PROJETS -> fiche SR :
'    B=N. Dossier -> A     C=Statut -> B        D=Projet -> C
'    G=Porteur -> D        E=Secteur -> E       J=Demande SR -> F
'    N=Date PEC -> G       K=Etape -> H         Q=Parcours lance -> I
'    S=Structure Referente 2 -> J
'    (GDI seulement) T=Emplois crees -> M
' =====================================================================

Sub SynchroniserFichesSR()

    Const MDP As String = "gdi2024"      ' mot de passe de protection des fiches SR

    Dim wsProj As Worksheet, wsSR As Worksheet, ws As Worksheet
    Dim i As Long, j As Long, k As Long, r As Long, n As Long
    Dim lastRowProj As Long, lastRowSR As Long, hdrRow As Long
    Dim nbFiches As Long, nbLignes As Long, nbMem As Long
    Dim structL As String, msg As String
    Dim feuillesBloquees As String, orphelins As String
    Dim avecExtra As Boolean, connu As Boolean, etaitProtegee As Boolean
    Dim memDossier() As String
    Dim memRDV() As Variant, memHeures() As Variant, memFin() As Variant

    ' --- Correspondance onglet <-> valeur exacte de la colonne L de PROJETS ---
    Dim tabOnglet(0 To 18) As String
    Dim tabStructure(0 To 18) As String
    tabOnglet(0) = "GDI"
    tabStructure(0) = "Guyane Développement Innovation"
    tabOnglet(1) = "CIBIG"
    tabStructure(1) = "Centre d’Ingénierie Bio-Inspirée de Guyane (CIBIG)"
    tabOnglet(2) = "Réseau Entreprendre"
    tabStructure(2) = "Réseau Entreprendre Guyane"
    tabOnglet(3) = "Les 1ères"
    tabStructure(3) = "INCUBATEUR PEPINIERE AU FEMININ « PREMIERES GUYANE »"
    tabOnglet(4) = "BGE Guyane"
    tabStructure(4) = "Activité conseil – Bge Guyane"
    tabOnglet(5) = "CCI"
    tabStructure(5) = "Chambre de commerce et d’industrie de la région Guyane"
    tabOnglet(6) = "ADIE"
    tabStructure(6) = "ADIE GUYANE"
    tabOnglet(7) = "CIJE"
    tabStructure(7) = "Coopérative d’initiatives Jeunes Entrepreneur.e.s"
    tabOnglet(8) = "Initiative Guyane"
    tabStructure(8) = "Initiative Guyane"
    tabOnglet(9) = "Onyx Conseils"
    tabStructure(9) = "Onyx Conseil"
    tabOnglet(10) = "Sud Concept"
    tabStructure(10) = "Sud Concept"
    tabOnglet(11) = "PETRA"
    tabStructure(11) = "PETRA"
    tabOnglet(12) = "DADT"
    tabStructure(12) = "Dispositif d’Appui au Développement Territorial – Collectivité Territoriale de Guyane"
    tabOnglet(13) = "Pôle Ressources"
    tabStructure(13) = "Pôle Ressources de Guyane"
    tabOnglet(14) = "Ch. Agriculture"
    tabStructure(14) = "Chambre d'Agriculture de Guyane"
    tabOnglet(15) = "CAE Guyane"
    tabStructure(15) = "CAE Sud Guyane"
    tabOnglet(16) = "PEI"
    tabStructure(16) = "PEI"
    tabOnglet(17) = "GCV"
    tabStructure(17) = "Guyane Cosmetic Valley"
    tabOnglet(18) = "Chambre Métiers"
    tabStructure(18) = "CHAMBRE DE METIERS ET DE L’ARTISANAT DE LA GUYANE"

    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationManual

    ' --- Reperer l'onglet PROJETS ("Dossier" en cellule B3) ---
    Set wsProj = Nothing
    For Each ws In ThisWorkbook.Worksheets
        If InStr(1, CStr(ws.Cells(3, 2).Value), "Dossier", vbTextCompare) > 0 Then
            Set wsProj = ws
            Exit For
        End If
    Next ws
    If wsProj Is Nothing Then
        Application.Calculation = xlCalculationAutomatic
        Application.ScreenUpdating = True
        MsgBox "Onglet PROJETS introuvable ('N. Dossier' attendu en B3).", _
               vbCritical, "Suivi LFDE"
        Exit Sub
    End If
    lastRowProj = wsProj.Cells(wsProj.Rows.Count, 2).End(xlUp).Row

    nbFiches = 0
    nbLignes = 0

    ' --- Boucle sur chaque paire onglet / structure ---
    For k = 0 To 18

        ' Retrouver la feuille de la structure (si elle existe)
        Set wsSR = Nothing
        For Each ws In ThisWorkbook.Worksheets
            If ws.Name = tabOnglet(k) Then
                Set wsSR = ws
                Exit For
            End If
        Next ws
        If wsSR Is Nothing Then GoTo Suivant

        ' Deprotection eventuelle (on memorise l'etat pour reproteger a la fin)
        etaitProtegee = wsSR.ProtectContents
        If etaitProtegee Then
            On Error Resume Next
            wsSR.Unprotect MDP
            On Error GoTo 0
            If wsSR.ProtectContents Then
                feuillesBloquees = feuillesBloquees & vbLf & "   - " & wsSR.Name
                GoTo Suivant
            End If
        End If

        ' Ligne d'en-tete de la fiche ("Dossier" en colonne A, cherchee lignes 1 a 30)
        hdrRow = 0
        For r = 1 To 30
            If InStr(1, CStr(wsSR.Cells(r, 1).Value), "Dossier", vbTextCompare) > 0 Then
                hdrRow = r
                Exit For
            End If
        Next r
        If hdrRow = 0 Then GoTo Reproteger

        ' La fiche possede-t-elle les colonnes de suivi K..N ? (cas GDI)
        avecExtra = (InStr(1, CStr(wsSR.Cells(hdrRow, 11).Value), "RDV", vbTextCompare) > 0)

        ' Sauvegarde des saisies manuelles (Nb RDV=K, Heures=L, Financement=N)
        ' rapprochees ensuite par numero de dossier
        nbMem = 0
        lastRowSR = wsSR.Cells(wsSR.Rows.Count, 1).End(xlUp).Row
        If avecExtra And lastRowSR > hdrRow Then
            ReDim memDossier(1 To lastRowSR - hdrRow)
            ReDim memRDV(1 To lastRowSR - hdrRow)
            ReDim memHeures(1 To lastRowSR - hdrRow)
            ReDim memFin(1 To lastRowSR - hdrRow)
            For i = hdrRow + 1 To lastRowSR
                If CStr(wsSR.Cells(i, 1).Value) <> "" Then
                    nbMem = nbMem + 1
                    memDossier(nbMem) = CStr(wsSR.Cells(i, 1).Value)
                    memRDV(nbMem) = wsSR.Cells(i, 11).Value
                    memHeures(nbMem) = wsSR.Cells(i, 12).Value
                    memFin(nbMem) = wsSR.Cells(i, 14).Value
                End If
            Next i
        End If

        ' Effacer les anciennes lignes de donnees
        If lastRowSR > hdrRow Then
            If avecExtra Then
                wsSR.Range("A" & (hdrRow + 1) & ":N" & lastRowSR).ClearContents
            Else
                wsSR.Range("A" & (hdrRow + 1) & ":J" & lastRowSR).ClearContents
            End If
        End If

        ' Recopier les projets rattaches a cette structure (colonne L de PROJETS)
        j = hdrRow + 1
        For i = 4 To lastRowProj
            If MemeStructure(CStr(wsProj.Cells(i, 12).Value), tabStructure(k)) Then
                wsSR.Cells(j, 1).Value = wsProj.Cells(i, 2).Value    ' N. Dossier
                wsSR.Cells(j, 2).Value = wsProj.Cells(i, 3).Value    ' Statut
                wsSR.Cells(j, 3).Value = wsProj.Cells(i, 4).Value    ' Projet
                wsSR.Cells(j, 4).Value = wsProj.Cells(i, 7).Value    ' Porteur
                wsSR.Cells(j, 5).Value = wsProj.Cells(i, 5).Value    ' Secteur
                wsSR.Cells(j, 6).Value = wsProj.Cells(i, 10).Value   ' Demande SR
                wsSR.Cells(j, 7).Value = wsProj.Cells(i, 14).Value   ' Date PEC
                wsSR.Cells(j, 8).Value = wsProj.Cells(i, 11).Value   ' Etape
                wsSR.Cells(j, 9).Value = wsProj.Cells(i, 17).Value   ' Parcours lance
                wsSR.Cells(j, 10).Value = wsProj.Cells(i, 19).Value  ' Structure Referente 2 (col S)
                If avecExtra Then
                    wsSR.Cells(j, 13).Value = wsProj.Cells(i, 20).Value  ' Emplois crees (col T)
                    For n = 1 To nbMem
                        If memDossier(n) = CStr(wsProj.Cells(i, 2).Value) Then
                            wsSR.Cells(j, 11).Value = memRDV(n)      ' Nb RDV
                            wsSR.Cells(j, 12).Value = memHeures(n)   ' Heures en RDV
                            wsSR.Cells(j, 14).Value = memFin(n)      ' Financement obtenu
                            Exit For
                        End If
                    Next n
                End If
                j = j + 1
                nbLignes = nbLignes + 1
            End If
        Next i
        If j > hdrRow + 1 Then nbFiches = nbFiches + 1

Reproteger:
        If etaitProtegee Then
            wsSR.Protect Password:=MDP, DrawingObjects:=True, _
                         Contents:=True, Scenarios:=True
        End If

Suivant:
    Next k

    ' --- Projets dont la structure n'a aucun onglet correspondant ---
    For i = 4 To lastRowProj
        structL = Trim(CStr(wsProj.Cells(i, 12).Value))
        If structL <> "" Then
            connu = False
            For k = 0 To 18
                If MemeStructure(structL, tabStructure(k)) Then
                    For Each ws In ThisWorkbook.Worksheets
                        If ws.Name = tabOnglet(k) Then connu = True: Exit For
                    Next ws
                    Exit For
                End If
            Next k
            If Not connu Then
                If InStr(1, orphelins, structL, vbTextCompare) = 0 Then
                    orphelins = orphelins & vbLf & "   - " & structL
                End If
            End If
        End If
    Next i

    Application.Calculation = xlCalculationAutomatic
    Application.ScreenUpdating = True

    msg = "Synchronisation terminee !" & vbLf & _
          nbFiches & " fiche(s) SR mise(s) a jour, " & _
          nbLignes & " projet(s) dispatche(s)."
    If feuillesBloquees <> "" Then
        msg = msg & vbLf & vbLf & _
              "Feuilles protegees NON mises a jour (mot de passe different) :" & _
              feuillesBloquees
    End If
    If orphelins <> "" Then
        msg = msg & vbLf & vbLf & _
              "Structures sans onglet dedie (projets NON dispatches) :" & orphelins
    End If
    MsgBox msg, vbInformation, "Suivi LFDE"

End Sub


' --- Compare deux noms de structure en ignorant apostrophes, tirets,
'     espaces multiples et la casse ---
Private Function MemeStructure(ByVal a As String, ByVal b As String) As Boolean
    MemeStructure = (StrComp(Normaliser(a), Normaliser(b), vbTextCompare) = 0)
End Function

Private Function Normaliser(ByVal s As String) As String
    s = Trim(s)
    s = Replace(s, Chr(8217), "'")   ' apostrophe courbe -> droite
    s = Replace(s, Chr(180), "'")    ' accent aigu isole -> apostrophe droite
    s = Replace(s, Chr(96), "'")     ' accent grave isole -> apostrophe droite
    s = Replace(s, Chr(8211), "-")   ' tiret demi-cadratin -> trait d'union
    s = Replace(s, Chr(8212), "-")   ' tiret cadratin -> trait d'union
    s = Replace(s, Chr(160), " ")    ' espace insecable -> espace
    Do While InStr(s, "  ") > 0
        s = Replace(s, "  ", " ")
    Loop
    Normaliser = Trim(s)
End Function
