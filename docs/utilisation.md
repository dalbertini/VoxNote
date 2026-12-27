# VoxNote — guide d'utilisation

![Logo VoxNote](captures/logo.png)

**VoxNote** est un logiciel de dictée vocale et de traduction pour
Windows, **100 % local** : le texte, l'audio et les modèles restent
sur votre machine. Aucune donnée ne quitte votre ordinateur — ni
texte, ni son, ni compte à créer.

Le code est open source (MIT) : <https://github.com/dalbertini/VoxNote>

---

## 1. Installation

### Sans installation (recommandé)

Téléchargez **VoxNote.exe** depuis la page
[Releases](https://github.com/dalbertini/VoxNote/releases) et
lancez-le : aucune installation Python n'est nécessaire.

> **Antivirus** : VoxNote utilise le microphone et un raccourci
> clavier global. Un antivirus peut afficher un faux positif au
> premier lancement : choisissez « Autoriser » et « Mémoriser le
> choix ». Le code est entièrement open source et vérifiable.

### Avec Python

```bash
pip install -r requirements.txt
python voxnote.py
```

## 2. Premier lancement : les modèles

Au premier lancement, ouvrez l'onglet **Modèles IA** et
téléchargez les trois modèles (≈ 1,5 Go au total) :

- **Cohere Transcribe 2 Nano** : la dictée (Apache 2.0)
- **Opus-MT EN→FR** et **FR→EN** : la traduction (CC BY 4.0)

![Onglet Modèles IA, thème clair](captures/4clair.png)

Le **dossier** de téléchargement se règle en haut de l'onglet
(ex. `E:\VoxNote Models`) ; laissez vide pour le cache par défaut de
Windows. Le bouton **« Vérifier les mises à jour »** compare ensuite
les versions locales et distantes, modèle par modèle.

## 3. La dictée

L'onglet **Dictée** est le cœur du logiciel :

1. Choisissez votre **micro** en haut (le bouton ↻ reliste les
   périphériques, y compris ceux branchés après le lancement)
2. **Maintenez** le gros bouton vert et parlez
3. **Relâchez** : la transcription s'ajoute à la zone de texte

![Onglet Dictée](captures/1.png)

Les boutons sous le texte permettent de **Copier** le résultat, de
**l'Envoyer vers le programme** configuré (Bloc-notes, Notepad++...),
de le **Traduire** directement, ou d'**Effacer**.

### Dicter sans la souris : le raccourci global

Dans l'onglet **Administration générale**, le raccourci
`ctrl+alt+d` (modifiable) **bascule** la dictée : une pression
démarre l'enregistrement, la suivante le transcrit. Il fonctionne
**même si VoxNote n'est pas la fenêtre active** — parfait pour
dicter dans un autre logiciel.

![Onglet Administration générale](captures/3.png)

## 4. La traduction

L'onglet **Traduction** traduit dans les deux sens via Opus-MT,
localement. Le bouton **⇄** échange source et traduction et inverse
le sens. Le sens choisi (par défaut **Français → Anglais**) est
mémorisé.

![Onglet Traduction](captures/2.png)

Le bouton **→ Traduire** de l'onglet Dictée envoie directement le
texte dicté vers ce module.

## 5. Thème clair / sombre et zone de notification

En bas de la fenêtre, le bouton **🌙 / ☀️** bascule entre thème
clair et un thème sombre **doux** (gris ardoise, pas de noir
profond). Le choix est mémorisé.

![Onglet Modèles IA, thème sombre](captures/4sombre.png)

La case **« Réduire dans la zone de notification à la fermeture »**
change le comportement de la croix : cochée, fermer la fenêtre
réduit VoxNote **près de l'horloge** et il continue de fonctionner
(raccourci global actif). Un **clic gauche** sur l'icône rouvre la
fenêtre, le **clic droit** ouvre le menu (Ouvrir / Dicter /
Quitter). Décochée, la croix quitte normalement.

## 6. À propos et mises à jour

L'onglet **À propos** affiche la version, les licences, le lien
GitHub — et vérifie **automatiquement** au démarrage si une nouvelle
version est disponible sur GitHub, en proposant d'ouvrir la page de
téléchargement.

![Onglet À propos](captures/5.png)

Un journal de diagnostic `voxnote.log` est écrit à côté du
programme en cas de besoin.

---

## Résumé en un coup d'œil

| | |
|---|---|
| Dictée | Maintenir le bouton (ou `ctrl+alt+d`) et parler |
| Traduction | FR↔EN locale, sens mémorisé |
| Confidentialité | Tout est local : texte, audio, modèles |
| Licence | Code MIT · Modèles Apache 2.0 et CC BY 4.0 |
| Plateforme | Windows, CPU (aucun GPU requis) |

*Fabriqué avec amour par David Albertini et Vibe (Mistral).*
