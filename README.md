# Rangement et nettoyage du PC

Boîte à outils PowerShell pour auditer, ranger et nettoyer un ordinateur
Windows. Écrite pour être utilisée sans connaissance de la ligne de commande.

> Ce dépôt contient aussi un **tableau de bord boursier** (suivi des marchés,
> swing trading, plan d'investissement, journal de trading) dans le dossier
> [`bourse/`](bourse/README.md). Il est indépendant de la boîte à outils.

---

## Pourquoi ce dépôt existe

Claude Code sur le web (`claude.ai/code`) tourne dans un conteneur isolé dans
le cloud. Il n'a **aucun accès aux fichiers de votre ordinateur** : il ne voit
que le contenu de ce dépôt Git.

Il y a donc deux façons de faire ranger votre PC par Claude :

| | Ce que c'est | Accès à vos fichiers |
|---|---|---|
| **Ces scripts** | Des outils autonomes que vous téléchargez et lancez | Oui, une fois sur votre PC |
| **Claude Code en local** | Claude installé sur votre machine | Oui, directement et de façon interactive |

Les deux se complètent. Les scripts font le gros du travail répétitif ;
Claude Code en local gère les décisions au cas par cas (« ce dossier, je le
garde ou pas ? »). Voir [docs/installer-claude-code.md](docs/installer-claude-code.md).

---

## Démarrage rapide

1. Téléchargez ce dépôt (bouton **Code > Download ZIP** sur GitHub).
2. Décompressez le dossier où vous voulez.
3. Double-cliquez sur **`LANCER.bat`**.
4. Choisissez **1** pour commencer par l'audit.

Pour un nettoyage complet (fichiers temporaires de Windows), faites un clic
droit sur `LANCER.bat` > *Exécuter en tant qu'administrateur*.

> Si Windows affiche un avertissement SmartScreen, c'est normal pour un
> fichier téléchargé depuis Internet : *Informations complémentaires* >
> *Exécuter quand même*. Vous pouvez lire l'intégralité du code avant, il est
> volontairement commenté en français.

---

## Les quatre scripts

| Script | Ce qu'il fait | Modifie quelque chose ? |
|---|---|---|
| `1-audit.ps1` | Diagnostic : espace disque, type de disque, où part la place, gros fichiers, programmes au démarrage | **Jamais**, lecture seule |
| `2-ranger.ps1` | Trie les fichiers en vrac de Téléchargements et du Bureau par catégorie | Seulement avec `-Executer`, et c'est réversible |
| `3-nettoyer.ps1` | Vide caches, temporaires, corbeille | Seulement avec `-Executer` |
| `4-doublons.ps1` | Repère les fichiers au contenu identique | Seulement avec `-SupprimerDoublons -Executer` |

**Commencez toujours par `1-audit.ps1`.** Il vous dira si le manque de place
est réellement en cause dans vos ralentissements — souvent, il ne l'est pas.

### En ligne de commande

```powershell
cd chemin\vers\le\dossier\scripts

.\1-audit.ps1                          # diagnostic complet
.\2-ranger.ps1                         # simulation : montre ce qu'il ferait
.\2-ranger.ps1 -Executer -ParAnnee     # range réellement, avec dossier par année
.\3-nettoyer.ps1                       # simulation
.\3-nettoyer.ps1 -Executer             # nettoie réellement
.\4-doublons.ps1                       # rapport de doublons
```

Chaque script documente ses options :

```powershell
Get-Help .\2-ranger.ps1 -Detailed
```

---

## Les garanties

Ces scripts sont écrits pour qu'une erreur de manipulation ne coûte rien.

- **Simulation par défaut.** `2-ranger.ps1`, `3-nettoyer.ps1` et la
  suppression de doublons ne font rien tant que vous n'ajoutez pas
  `-Executer`. Ils affichent ce qu'ils feraient, et s'arrêtent là.
- **Confirmation obligatoire.** Même avec `-Executer`, une question est posée
  avant la moindre modification.
- **Aucun écrasement.** Si un nom est déjà pris, le fichier devient
  `nom (1).ext`. Aucun fichier n'en remplace jamais un autre.
- **Rangement réversible.** Chaque rangement réel produit un fichier
  d'annulation. `.\2-ranger.ps1 -Annuler "<fichier.csv>"` remet tout en place.
- **Doublons vers la corbeille.** Les copies supprimées sont récupérables, et
  un exemplaire de chaque fichier est toujours conservé.
- **Périmètre fermé.** Le nettoyage ne touche que les emplacements listés dans
  `Get-EmplacementsNettoyage` (fichier `scripts/lib/Commun.ps1`) — que des
  dossiers de cache. Jamais vos documents, jamais vos téléchargements, jamais
  vos mots de passe, favoris, historiques ou cookies de navigateur.
- **Traçabilité.** Chaque exécution laisse un rapport horodaté dans
  `Documents\Rangement-PC\`.

Une exception assumée : les caches sont supprimés **définitivement** et non
mis à la corbeille. Les y envoyer ne libérerait aucune place, puisque la
corbeille occupe le même disque. L'option `-VersCorbeille` permet de forcer le
comportement prudent.

---

## Sur les performances

Une idée reçue tenace mérite d'être corrigée : **des fichiers inutiles qui
dorment sur un disque ne ralentissent pas un ordinateur.** Un fichier jamais
lu ne coûte aucune performance, quelle que soit sa taille.

Le stockage ne devient un problème de vitesse que lorsque le disque système
passe sous ~10-15 % d'espace libre : Windows n'a alors plus de marge pour le
fichier d'échange et les mises à jour.

Les vraies causes de lenteur, dans l'ordre :

1. **Un disque dur mécanique au lieu d'un SSD.** De loin le facteur numéro un.
2. **Trop peu de mémoire vive** (moins de 8 Go aujourd'hui).
3. **Trop de programmes au démarrage**, qui consomment de la mémoire en permanence.
4. Le disque système saturé, seulement à partir du seuil ci-dessus.

`1-audit.ps1` mesure ces quatre points et vous dit lequel vous concerne.
Ranger reste utile pour s'y retrouver — c'est simplement un autre bénéfice
que la vitesse.

---

## Organisation du dépôt

```
LANCER.bat                  Menu, pour éviter la ligne de commande
scripts/
  1-audit.ps1               Diagnostic (lecture seule)
  2-ranger.ps1              Tri par catégorie, avec annulation
  3-nettoyer.ps1            Caches, temporaires, corbeille
  4-doublons.ps1            Détection par empreinte SHA-256
  menu.ps1                  Menu interactif
  lib/Commun.ps1            Fonctions partagées et catalogue des caches
tests/
  test-commun.ps1           Tests unitaires de la bibliothèque
  test-e2e.ps1              Tests de bout en bout sur arborescence factice
docs/
  installer-claude-code.md  Installer Claude Code sur votre PC
  methode-de-rangement.md   Une méthode pour que ça reste rangé
bourse/                     Tableau de bord boursier (voir bourse/README.md)
.claude/skills/             Compétences Claude : point de marché, revue de trading
CLAUDE.md                   Conventions du dépôt, pour Claude Code
```

---

## Prérequis

Windows PowerShell 5.1, installé d'origine sur Windows 10 et 11. Rien à
installer. Compatible également avec PowerShell 7.

---

## Tests

```powershell
pwsh -File tests\test-commun.ps1     # fonctions de la bibliothèque
pwsh -File tests\test-e2e.ps1        # rangement, annulation, doublons
```

Le test de bout en bout construit une arborescence factice dans un dossier
temporaire, y fait tourner les scripts et vérifie le résultat : rangement,
non-écrasement, filtre d'âge, annulation, détection de doublons. Il ne touche
à aucun fichier personnel.
