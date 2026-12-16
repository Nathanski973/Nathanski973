# Tableau de bord boursier

Une application qui tourne sur ton ordinateur, dans ton navigateur, pour :

- **suivre les marchés** : indices, taux, devises, matières premières, crypto,
  avec un « climat de marché » qui résume la tendance de fond ;
- **préparer des trades de swing** avec une gestion du risque stricte, frais
  de Trade Republic compris ;
- **planifier l'investissement mensuel** (100 à 200 € par mois) et voir l'effet
  du temps, des frais et de l'incertitude ;
- **tenir un journal de trading** qui dit, chiffres à l'appui, si ta méthode
  fonctionne ;
- **apprendre** avec un guide de méthode sourcé (priorités, enveloppes,
  règles, fiscalité, ressources).

Les cours viennent de Yahoo Finance. Rien d'autre ne quitte ton ordinateur :
ton journal, ton portefeuille et tes réglages restent dans le dossier `data/`.

> Outil d'aide à la décision et d'apprentissage, pas un conseil en
> investissement. Les signaux décrivent la situation d'un titre, ils ne
> prédisent rien.

---

## Démarrage rapide (Windows)

1. Télécharge le dépôt (bouton **Code > Download ZIP** sur GitHub) et
   décompresse-le.
2. Ouvre le dossier `bourse` et double-clique sur **`LANCER.bat`**.
3. Premier lancement : si Python manque, le lanceur propose de l'installer
   (il demande ton accord), puis il installe les composants dans `bourse\.venv`
   (2 à 5 minutes).
4. Le navigateur s'ouvre sur <http://localhost:8501>. Laisse la fenêtre noire
   ouverte pendant l'utilisation ; ferme-la pour arrêter.

Les fois suivantes, le démarrage prend quelques secondes.

> Si Windows affiche un avertissement SmartScreen, c'est normal pour un
> fichier téléchargé : *Informations complémentaires* > *Exécuter quand même*.
> Le code du lanceur est lisible dans `scripts\lancer.ps1`.

Astuce : clic droit sur `LANCER.bat` > *Envoyer vers* > *Bureau (créer un
raccourci)*.

Sans connexion, ou pour découvrir l'outil : `LANCER.bat -Demo`, ou
l'interrupteur « Mode démo » dans la barre latérale. Les données
sont alors simulées, et chaque graphique l'indique.

---

## Les pages

| Section | Page | À quoi elle sert |
|---|---|---|
| Suivre | **Marchés** | Climat de marché, horaires des places à ton heure, tableaux par catégorie, comparaison en base 100 |
| Suivre | **Analyse swing** | Tendance, RSI, ATR, signaux de ta liste de suivi ; graphique détaillé et exemple de plan de trade |
| Décider | **Calculateur de position** | Quantité à acheter selon ton risque, poids des frais, gain net, simulateur d'espérance |
| Décider | **Plan d'investissement** | Répartition du mois, projection, dispersion des résultats, effet du temps, poids des frais |
| Mesurer | **Journal de trading** | Trades papier et réels, statistiques, verdict sur la méthode, export Excel |
| Mesurer | **Portefeuille** | Lignes, valorisation, répartition cœur / satellite / précaution |
| Apprendre | **Guide** | La méthode complète, chapitre par chapitre |
| Apprendre | **Paramètres** | Budget, capital, risque, frais, fuseau horaire, listes de suivi |

---

## Tes données

| Fichier | Contenu |
|---|---|
| `data/parametres.json` | Tes réglages |
| `data/journal.csv` | Ton journal de trading |
| `data/portefeuille.csv` | Tes lignes |

- Le dossier `data/` est exclu de Git : il n'est jamais publié, même si le
  dépôt est public.
- **Sauvegarde-le** de temps en temps (simple copie du dossier).
- Pour le placer ailleurs (un dossier OneDrive, par exemple), définis la
  variable d'environnement `BOURSE_DONNEES` avec le chemin voulu.

---

## Les données de marché

- **Source** : Yahoo Finance, via la bibliothèque `yfinance`. Gratuit, mais
  non officiel : Yahoo peut limiter les requêtes ou changer son site. Le
  lanceur met donc `yfinance` à jour chaque semaine.
- **Délai** : les cours peuvent être différés de 15 minutes ou plus selon
  la place. Ils sont gardés en mémoire 15 minutes ; le bouton *Actualiser les
  cours* de la barre latérale force un nouveau téléchargement.
- **Symboles** : format Yahoo. `.PA` pour Paris, `.DE` pour Xetra, `.AS`
  pour Amsterdam, `^` pour les indices, `=X` pour les devises. Cherche un
  symbole sur finance.yahoo.com avant de l'ajouter à une liste.
- **Écart avec Trade Republic** : Trade Republic exécute sur LS Exchange,
  dont les prix diffèrent légèrement de ceux d'Euronext affichés ici.

---

## Limites connues

- Les horaires des places ne tiennent pas compte des jours fériés.
- Le calculateur ne traite que les positions acheteuses, sans levier : c'est
  voulu.
- La fiscalité est simplifiée (flat tax 31,4 %, PEA de plus de 5 ans à
  18,6 %) : elle sert à comparer, pas à remplir ta déclaration.
- Les projections supposent un rendement moyen : la réalité sera différente,
  d'où la page de dispersion des résultats.

---

## Lancer à la main (ou sur Mac et Linux)

Python 3.10 ou plus récent est nécessaire (3.13 conseillé).

```bash
cd bourse
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

---

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Les tests couvrent les calculs (indicateurs, risque, frais, simulations,
journal, portefeuille, horaires, lecture des données Yahoo) et chargent
chaque page de l'application en mode démonstration.

---

## Organisation du dossier

```
LANCER.bat              Lanceur Windows (double-clic)
app.py                  Point d'entrée : navigation entre les pages
noyau/                  Calculs, sans interface (testables seuls)
  config.py             Réglages par défaut, listes de suivi, sauvegarde
  donnees.py            Téléchargement Yahoo, mode démonstration
  indicateurs.py        Moyennes mobiles, RSI, ATR, signaux, climat
  risque.py             Taille de position, frais, espérance
  simulation.py         Projections, Monte-Carlo, fiscalité de sortie
  journal.py            Journal de trading et statistiques
  portefeuille.py       Valorisation du portefeuille
  horaires.py           Ouverture des places, à ton heure
  format.py             Nombres à la française
vues/                   Une page Streamlit par fichier
docs/guide.md           Le guide de méthode
scripts/lancer.ps1      Installation et démarrage sous Windows
tests/                  Tests automatiques (pytest)
data/                   Tes données (créé au premier usage, jamais publié)
```

---

## Avec Claude

Le fichier `CLAUDE.md` à la racine du dépôt décrit ce projet à Claude Code,
et deux compétences sont fournies dans `.claude/skills/` :

- **`/point-marche`** : un point de marché hebdomadaire, structuré comme la
  page Marchés ;
- **`/revue-trading`** : la relecture de ton journal de trading, avec les
  règles du guide.
