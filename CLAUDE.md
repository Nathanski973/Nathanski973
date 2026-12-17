# CLAUDE.md

Ce dépôt contient deux outils indépendants, écrits pour un utilisateur
francophone sous Windows :

| Dossier | Outil | Langage |
|---|---|---|
| racine (`scripts/`, `tests/`, `LANCER.bat`) | Rangement et nettoyage du PC | PowerShell 5.1 |
| `bourse/` | Tableau de bord boursier (suivi des marchés, swing trading, plan d'investissement) | Python 3.10+, Streamlit |

## Conventions communes

- **Tout en français** : interface, messages, commentaires, noms de fonctions
  et de variables, documentation.
- `.gitattributes` impose CRLF pour `*.ps1`, `*.bat`, `*.cmd` et LF ailleurs.
- Les `.ps1` sont en **UTF-8 avec BOM** (sinon Windows PowerShell 5.1 lit mal
  les accents) et restent compatibles 5.1 : pas de `??`, `?.`, `&&`, `||`,
  ni d'opérateur ternaire.
- Les `.bat` restent en ASCII : pas d'accents dans les `echo`.
- **Le dépôt est public** : aucune donnée personnelle ou financière dans Git.
  Les données de l'utilisateur vivent dans `bourse/data/`, exclu par
  `bourse/.gitignore`.

## bourse/

- `noyau/` : calculs purs, **jamais d'import de Streamlit**. Tout s'y teste
  sans interface.
- `vues/` : une page Streamlit par fichier, avec une fonction `afficher()`.
  `vues/commun.py` porte la palette, la mise en forme et l'accès aux cours.
- `app.py` : navigation. `rapport.py` : rapports Markdown en ligne de
  commande (utilisés par les compétences ci-dessous).
- Tests : `cd bourse && python -m pytest`. Les pages se testent avec
  `streamlit.testing.v1.AppTest`, en mode démonstration (`BOURSE_DEMO=1`)
  et avec `BOURSE_DONNEES` pointant vers un dossier temporaire.
- Yahoo Finance n'est pas toujours joignable (réseau, limites de Yahoo) :
  le mode démonstration produit des séries simulées reproductibles. Toute
  donnée simulée doit être signalée comme telle à l'écran et dans les titres
  des graphiques.
- Graphiques : palette catégorielle validée dans `vues/commun.py`, dans
  l'ordre et sans la recycler ; jamais de double axe vertical (sous-graphiques
  ou base 100) ; nombres au format français (`noyau/format.py`).

## Contenu financier

- `bourse/docs/guide.md` est la méthode de référence (règles de risque,
  priorités, fiscalité). Les taux et règles fiscales y sont datés et
  sourcés : à vérifier et mettre à jour chaque année (livrets au 1er février
  et au 1er août, loi de finances en janvier).
- Les signaux décrivent, ils ne prédisent pas. Ne jamais présenter un titre
  comme une recommandation d'achat, ni promettre un rendement.
- Règles du guide à respecter dans tout exemple : risque de 1 % du capital
  par trade au maximum, stop décidé avant l'entrée, gain visé d'au moins
  2 fois le risque net de frais, pas d'effet de levier.
