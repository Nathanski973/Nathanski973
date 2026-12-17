---
name: revue-trading
description: Relecture du journal de trading du tableau de bord (dossier bourse/) - statistiques frais compris, respect des règles de risque, analyse par configuration, et un point de progrès pour le mois suivant. À utiliser quand l'utilisateur demande de faire le bilan de ses trades, d'analyser son journal ou de savoir si sa méthode fonctionne.
---

# Revue du journal de trading

Le journal est le seul juge honnête d'une méthode. Cette revue dit ce que
les chiffres montrent, sans complaisance et sans dramatiser.

## 1. Les chiffres

Depuis le dossier `bourse/` :

- Windows : `.venv\Scripts\python.exe rapport.py journal`
- ailleurs, ou sans `.venv` : `python rapport.py journal`
- un seul compte : ajoute `--compte Papier` ou `--compte Réel`.

Le journal est lu dans `data/journal.csv` (ou dans le dossier indiqué par
la variable `BOURSE_DONNEES`), et les règles de risque dans
`data/parametres.json`. Si le journal est vide ou absent, explique comment
le remplir (page *Journal de trading*) et arrête-toi là.

Pour les détails (commentaires, motifs de sortie), lis `data/journal.csv`
directement : séparateur virgule, dates ISO.

## 2. L'analyse

1. **Échantillon** : moins de 20 trades clôturés, on ne conclut rien sur la
   méthode. On peut juger la discipline.
2. **Espérance frais compris**, en euros et en R : est-elle positive ? Les
   frais pèsent-ils plus de 0,2 R par trade ? Si oui, la taille des
   positions est trop petite pour les frais fixes : le dire.
3. **Règles** : reprends le tableau « Respect des règles » et cite les
   numéros de trades. Un trade gagnant hors règles reste une erreur.
4. **Configurations** : laquelle fonctionne, laquelle coûte ? Avec peu de
   trades, parle de piste, pas de conclusion.
5. **Psychologie** : relis les commentaires et les notes de discipline des
   pertes. Cherche les pièges du chapitre 10 du guide (revanche, peur de
   rater, gains coupés trop tôt).
6. **Référence** : rappelle de comparer avec un ETF monde sur la même
   période.

## 3. Le format

En français, court :

- **Verdict** en une phrase ;
- **Ce qui va bien** : deux ou trois points, avec les chiffres ;
- **Ce qui coûte** : deux ou trois points, avec les numéros de trades ;
- **La règle du mois prochain** : une seule, concrète et vérifiable.

## Confidentialité

Le journal est personnel. Ne le copie dans aucun service externe, et ne
propose jamais de l'ajouter à Git : `bourse/data/` est exclu exprès, et le
dépôt est public.
