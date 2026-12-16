---
name: point-marche
description: Point de marché hebdomadaire en français, à partir du tableau de bord du dossier bourse/ (climat de marché, indices, taux, devises, matières premières, liste de suivi swing, horaires des places) et de l'actualité de la semaine. À utiliser quand l'utilisateur demande un point de marché, un résumé de la semaine en bourse, ou ce qu'il faut surveiller avant de trader.
---

# Point de marché hebdomadaire

Produit un point de marché court, factuel et daté, qui suit la méthode de
`bourse/docs/guide.md`. Pas de recommandation d'achat ou de vente.

## 1. Les chiffres

Depuis le dossier `bourse/`, lance le rapport avec l'interpréteur du
projet :

- Windows : `.venv\Scripts\python.exe rapport.py marche`
- ailleurs, ou sans `.venv` : `python rapport.py marche`

Si les dépendances manquent, installe-les d'abord
(`pip install -r requirements.txt`, de préférence dans `.venv`).

Si Yahoo Finance ne répond pas, relance avec `--demo` **uniquement pour
montrer la forme du rapport**, et écris en tête que les chiffres sont
simulés. Ne commente jamais des données simulées comme si elles étaient
réelles.

## 2. Le contexte

Cherche l'actualité de la semaine écoulée et l'agenda de la semaine qui
vient. Avec le connecteur Bigdata.com s'il est disponible, sinon par une
recherche web :

- banques centrales (BCE, Fed) : décisions, discours, prochaines réunions ;
- chiffres macro (inflation, emploi, PMI) publiés et à venir ;
- résultats d'entreprises de la liste de suivi (`data/parametres.json`,
  clé `listes.swing`, ou la liste par défaut de `noyau/config.py`).

Cite chaque source avec sa date. Une information non datée ou non sourcée
ne figure pas dans le point.

## 3. Le format

En français, une page au maximum :

1. **Climat** : niveau (Favorable, Mitigé, Défavorable) et la raison
   principale, en une ou deux phrases.
2. **La semaine en chiffres** : les trois à cinq mouvements notables, avec
   leur variation.
3. **Ce qui a fait bouger les marchés** : deux à quatre faits, sourcés.
4. **Agenda de la semaine** : dates et heures, converties dans le fuseau
   de l'utilisateur (`fuseau_horaire` dans `data/parametres.json`).
5. **Liste de suivi** : les titres qui présentent une configuration du
   guide (repli en tendance, cassure 20 jours), avec un rappel : un trade
   n'existe que s'il a un plan écrit (entrée, stop, objectif, taille), et
   le climat filtre les achats.
6. **Pour le plan mensuel** : en général, rien ne change. Le plan
   d'investissement programmé continue, quel que soit le climat.

## Règles

- Sépare les faits (chiffres, annonces) de leur interprétation.
- Précise que les cours Yahoo sont différés.
- Aucune prédiction de cours, aucun « il faut acheter ».
