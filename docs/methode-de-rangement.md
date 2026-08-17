# Une méthode pour que ça reste rangé

Ranger une fois est facile. Le problème, c'est le mois suivant. Un dossier
`Téléchargements` se remplit de nouveau en quelques semaines, et on se
retrouve au point de départ.

Ce document propose une organisation simple à tenir. Elle est volontairement
pauvre en règles : une méthode qu'on oublie d'appliquer ne vaut rien.

---

## Le principe de base : trois zones, trois rôles

L'erreur la plus courante est de traiter tous les dossiers de la même façon.
Donnez-leur plutôt un rôle distinct.

| Dossier | Rôle | Durée de vie |
|---|---|---|
| **Bureau** | Ce sur quoi vous travaillez *cette semaine* | Quelques jours |
| **Téléchargements** | Sas d'entrée. Rien n'y reste. | Quelques semaines |
| **Documents** | Archive. Ce qui est classé et qu'on garde. | Des années |

La règle tient en une phrase : **rien ne reste durablement dans le Bureau ni
dans Téléchargements**. Un fichier y arrive, puis il part — soit vers
Documents s'il compte, soit à la corbeille.

Un Bureau couvert d'icônes n'est pas un problème d'esthétique : c'est le
signe que rien n'a de place attribuée.

---

## Une structure pour Documents

Peu de dossiers au premier niveau. Sept, c'est bien ; vingt, c'est déjà trop
pour retrouver quoi que ce soit.

```
Documents/
  Administratif/       impôts, banque, assurances, logement, santé
  Travail/             par employeur ou par client
  Etudes/              par école ou par année
  Projets/             un dossier par projet en cours
  Personnel/           famille, loisirs, voyages
  Ressources/          modèles, documentation, références
  Archives/            terminé mais conservé
```

Deux points comptent plus que les noms exacts :

**Adaptez-la à votre vie.** Si vous n'avez pas d'activité professionnelle
indépendante, `Travail/` par client n'a aucun sens. La bonne structure est
celle qui reflète *vos* usages.

**Ne dépassez pas trois niveaux.** `Documents/Administratif/Impôts/2025/`
suffit. Au-delà, on ne trouve plus rien et on ne range plus.

### Le cas des dossiers par année

Utile pour ce qui est intrinsèquement lié à une date : impôts, factures,
relevés. Inutile, voire nuisible, pour un projet qui s'étale sur deux ans.

Le script `2-ranger.ps1 -ParAnnee` applique ce découpage automatiquement,
d'après la date de dernière modification.

---

## Nommer les fichiers

Une seule convention à retenir, pour tout ce qui est daté :

```
AAAA-MM-JJ_sujet.ext
```

Par exemple `2026-03-14_facture-edf.pdf`.

L'année en premier, ce n'est pas un caprice : c'est le seul format où le tri
alphabétique est aussi le tri chronologique. `14-03-2026` mélange les années
dès qu'il y en a plusieurs.

Le reste tient en trois habitudes :

- **Un nom qui se comprend seul**, dans six mois, hors contexte.
  `contrat-location-appartement.pdf`, pas `doc2.pdf` ni `Nouveau document (3).pdf`.
- **Pas d'accents ni de caractères spéciaux** dans les noms de fichiers
  destinés à être partagés, envoyés par mail ou synchronisés. `é`, `ç`, `#`,
  `&` posent régulièrement problème.
- **Des tirets plutôt que des espaces** — plus lisible dans une URL, plus
  simple en ligne de commande.

### Les versions

`rapport-v1.docx`, `rapport-v2-final.docx`, `rapport-v2-final-VRAIMENT.docx` :
tout le monde connaît. La sortie est simple — datez au lieu de numéroter :

```
2026-01-10_rapport.docx
2026-01-15_rapport.docx
2026-02-02_rapport.docx
```

La plus récente est évidente, et l'historique est conservé sans ambiguïté.

---

## L'entretien

Le rangement n'est pas un projet, c'est une routine. Trois rendez-vous
suffisent.

**Chaque semaine, cinq minutes.** Videz le Bureau. Chaque fichier part vers
Documents ou à la corbeille. Aucun ne reste.

**Chaque mois, un quart d'heure.**

```powershell
.\2-ranger.ps1 -AgeMinimumJours 30
```

Le script montre ce qu'il rangerait dans Téléchargements, en laissant le mois
écoulé tranquille. Si le plan vous convient, relancez avec `-Executer`.

**Chaque trimestre, une heure.**

```powershell
.\1-audit.ps1
.\3-nettoyer.ps1
.\4-doublons.ps1
```

Diagnostic, nettoyage des caches, chasse aux doublons. Et surtout : vérifiez
que votre sauvegarde fonctionne toujours.

---

## La sauvegarde, qui compte plus que le rangement

Un disque bien organisé qui tombe en panne reste un disque perdu. La règle
classique, dite 3-2-1 :

- **3** copies de ce qui compte vraiment,
- sur **2** supports différents,
- dont **1** ailleurs que chez vous.

En pratique, pour un particulier : vos fichiers sur le PC, une copie sur un
disque externe, et un service de synchronisation dans le cloud (OneDrive,
Google Drive, Dropbox) pour les documents importants.

Deux pièges méritent d'être connus :

**La synchronisation n'est pas une sauvegarde.** Si vous supprimez un fichier
par erreur, OneDrive le supprime partout. Ce sont deux choses différentes.

**Une sauvegarde jamais testée n'existe pas.** Une fois par trimestre,
restaurez un fichier au hasard. C'est le seul moyen de savoir.

---

## Ce qui se supprime sans hésiter

- Les installateurs (`.exe`, `.msi`) de logiciels déjà installés — retéléchargeables.
- Les archives (`.zip`, `.rar`) déjà décompressées, quand vous avez gardé le contenu.
- Les images disque (`.iso`) de systèmes déjà installés.
- Les doublons confirmés par `4-doublons.ps1` — un exemplaire est toujours gardé.
- Les caches et fichiers temporaires — c'est le travail de `3-nettoyer.ps1`.

## Ce qui demande réflexion

- Les photos et vidéos : volumineuses, souvent irremplaçables. Sauvegardez
  plutôt que supprimez.
- Les documents administratifs : certains ont des durées légales de
  conservation. En cas de doute, gardez.
- Tout ce que vous ne reconnaissez pas dans `AppData` ou `Program Files` :
  n'y touchez pas. Passez par *Paramètres > Applications* pour désinstaller
  proprement.

---

## En cas de doute

Ne supprimez pas : déplacez dans un dossier `À trier` daté.

```
Documents/A-trier-2026-08/
```

Si six mois plus tard vous n'avez rien été y chercher, vous avez votre
réponse — et vous supprimez le dossier entier en une fois, l'esprit
tranquille.
