# Installer Claude Code sur votre PC

Les scripts de ce dépôt automatisent le travail répétitif. Mais pour tout ce
qui demande un jugement — « ce dossier de 2003, je le garde ? », « ces trois
versions du même rapport, laquelle est la bonne ? » — il faut quelqu'un qui
puisse réellement regarder vos fichiers et en discuter avec vous.

C'est ce que Claude Code fait une fois installé sur votre machine, et que la
version web ne peut pas faire : celle-ci tourne dans un conteneur isolé dans
le cloud, sans aucun accès à votre disque.

---

## Ce qu'il vous faut

- Windows 10 ou 11.
- Un abonnement Claude (Pro, Max, Team ou Enterprise), un compte
  [Claude Console](https://console.anthropic.com/), ou un accès via un
  fournisseur cloud pris en charge.

---

## Installation

Ouvrez **PowerShell** (touche Windows, tapez « PowerShell », Entrée) et
collez :

```powershell
irm https://claude.ai/install.ps1 | iex
```

Vous reconnaissez PowerShell au `PS C:\` en début de ligne. Si vous voyez
`C:\` sans le `PS`, vous êtes dans l'invite de commandes classique (CMD) ; la
commande y est différente :

```batch
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```

**Autre méthode**, si vous préférez le gestionnaire de paquets de Windows :

```powershell
winget install Anthropic.ClaudeCode
```

À noter : l'installation native se met à jour toute seule en arrière-plan.
L'installation par WinGet non — il faut lancer `winget upgrade Anthropic.ClaudeCode`
de temps en temps.

**Recommandé au passage :** installez aussi
[Git pour Windows](https://git-scm.com/downloads/win). Sans lui, Claude Code
fonctionne, mais avec moins de possibilités côté commandes système.

### Vérifier que ça a marché

```powershell
claude --version
```

La commande doit afficher un numéro de version suivi de `(Claude Code)`.

---

## Première utilisation

```powershell
claude
```

Au premier lancement, Claude Code vous demande de vous connecter et ouvre
votre navigateur. Une seule fois : ensuite vos identifiants sont conservés.
Pour changer de compte plus tard, tapez `/login` dans une session.

---

## L'utiliser pour ranger votre PC

Placez-vous dans le dossier à traiter, puis lancez Claude :

```powershell
cd $env:USERPROFILE\Downloads
claude
```

Claude travaille dans le dossier courant. Ensuite, parlez-lui normalement :

```
regarde ce dossier et dis-moi ce qu'il y a dedans, sans rien modifier
```

```
quels fichiers ici n'ont pas été ouverts depuis plus de deux ans ?
```

```
propose-moi un plan de rangement pour ce dossier, mais ne fais rien
avant que je valide
```

```
il y a plusieurs versions de mon CV ici, compare-les et dis-moi
laquelle est la plus récente et la plus complète
```

Cette dernière demande illustre bien la différence : un script peut détecter
que deux fichiers sont *identiques*, mais pas vous dire lequel de trois CV
*différents* est le bon. Ça, il faut ouvrir et lire.

---

## Quelques précautions

**Le mode plan.** Appuyez sur `Maj+Tab` pour passer en mode *plan* : Claude
analyse et propose, mais ne modifie rien tant que vous n'avez pas validé.
C'est le mode à privilégier pour une première exploration de vos dossiers
personnels.

**Les validations.** Par défaut, Claude Code demande votre accord avant
chaque modification de fichier. Lisez ce qui est proposé avant d'accepter,
surtout sur des dossiers personnels.

**Commencez petit.** Lancez-le d'abord sur un dossier sans enjeu pour prendre
la main, plutôt que directement sur `Documents`.

**Sauvegardez avant.** Avant toute grosse opération de rangement, une copie
de vos fichiers importants sur un disque externe ou dans le cloud. Ce conseil
vaut pour les scripts de ce dépôt comme pour Claude Code.

---

## Commandes utiles

| Commande | Effet |
|---|---|
| `claude` | Démarre une session dans le dossier courant |
| `claude -c` | Reprend la conversation précédente |
| `/help` | Liste les commandes disponibles |
| `/clear` | Repart d'une conversation vide |
| `/exit` | Quitte |
| `Maj+Tab` | Change de mode de permission (dont le mode plan) |

---

## Les autres façons d'utiliser Claude Code

En dehors du terminal, Claude Code existe aussi en application de bureau pour
Windows et macOS, dans VS Code et les IDE JetBrains, sur le web
([claude.ai/code](https://claude.ai/code), sans accès à vos fichiers locaux),
et dans Slack.

Documentation complète : <https://code.claude.com/docs>
