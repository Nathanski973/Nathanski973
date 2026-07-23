# Tableau de bord — Suivi des projets LFDE / Structures Référentes

Corrections apportées au classeur `Tableau de board suivi projets LFDE.xlsm`
(macro de synchronisation, verrouillage des feuilles, harmonisation des colonnes).

> ⚠️ **Le classeur `.xlsm` n'est volontairement pas versionné ici** : il contient
> des données personnelles (noms, e-mails, téléphones des porteurs de projets).
> Ce dépôt de profil étant **public**, seul le code VBA et la documentation y sont
> stockés. Le fichier corrigé est remis directement à son propriétaire.

## Contenu

| Fichier | Description |
|---|---|
| `Module1.bas` | Macro `SynchroniserFichesSR` corrigée, à importer/coller dans l'éditeur VBA. |

## Les 3 problèmes corrigés

### 1. La macro de synchronisation ne fonctionnait pas

Quatre causes cumulées ont été corrigées :

1. **Erreur de compilation** dans le module embarqué : la boucle `For Each ws …`
   qui recherche l'onglet PROJETS avait disparu — la macro ne pouvait pas
   s'exécuter du tout.
2. **Feuilles protégées non déverrouillées** : l'ancienne version écrivait
   directement dans les fiches SR alors qu'elles sont protégées, provoquant une
   erreur d'exécution 1004 dès la première fiche. La nouvelle macro **déprotège
   puis reprotège** chaque fiche automatiquement (mot de passe `gdi2024`).
3. **Format particulier de l'onglet GDI** (en-têtes en ligne 12, indicateurs en
   lignes 1–7) : l'ancienne version écrasait ces zones. La macro détecte
   désormais dynamiquement la ligne d'en-tête de chaque fiche.
4. **Correspondance des noms fragile** : les noms de structures utilisent tantôt
   des apostrophes droites `'` / typographiques `'` et des tirets `-` / `–`. La
   macro compare désormais les noms de façon **normalisée** (insensible aux
   apostrophes, tirets, espaces multiples et à la casse) — plus aucun projet
   n'est « perdu ».

La macro conserve les saisies manuelles de la fiche GDI (Nb RDV, Heures en RDV,
Financement obtenu) et signale à la fin les structures qui n'ont pas d'onglet
dédié.

### 2. Toutes les feuilles sauf les deux premières étaient verrouillées

Les 18 fiches de structures référentes (GDI → GCV) étaient protégées, empêchant
toute correction manuelle. Elles ont été **déverrouillées** ; elles restent
librement modifiables même après une synchronisation.

### 3. Colonnes non synchronisées

- **« Emplois créés »** : présente dans la fiche GDI mais absente de PROJETS.
  Une colonne « Emplois créés » a été ajoutée à PROJETS ; la macro l'alimente
  vers la fiche GDL.
- **« Structure Référente 2 »** : la colonne S de PROJETS
  (anciennement « Structure Acc. 2 / Notes ») est renommée « Structure
  Référente 2 » et affichée sur chaque fiche SR (colonne J).

## Mapping des colonnes PROJETS → fiche SR

| PROJETS | → | Fiche SR |
|---|---|---|
| B — N° Dossier | → | A |
| C — Statut | → | B |
| D — Projet | → | C |
| G — Porteur | → | D |
| E — Secteur | → | E |
| J — Date demande SR | → | F |
| N — Date PEC SR | → | G |
| K — Étape en cours | → | H |
| Q — Parcours lancé | → | I |
| S — Structure Référente 2 | → | J |
| T — Emplois créés | → | M *(GDI uniquement)* |

## Installation de la macro (une seule fois)

1. Ouvrir le classeur, activer les macros.
2. `Alt` + `F11` pour ouvrir l'éditeur VBA.
3. Menu **Fichier → Importer un fichier…** puis choisir `Module1.bas`
   (ou : double-clic sur `Module1`, `Ctrl`+`A`, coller le code à la place).
4. Fermer l'éditeur. Onglet **Développeur → Macros → `SynchroniserFichesSR` →
   Exécuter**.
