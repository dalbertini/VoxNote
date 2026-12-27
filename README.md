# VoxNote

Dictée vocale et traduction EN↔FR, **100 % locales**, pour Windows.

> 📖 **[Guide d'utilisation illustré](docs/utilisation.md)** —
> installation, dictée, traduction, thème sombre, zone de
> notification : tout est expliqué pas à pas, avec captures d'écran.

- **Dictée** : appuyez (maintenez) le bouton, parlez, relâchez — le texte
  s'écrit via [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano)
  (450 M param., Apache 2.0), en français, avec retrait automatique des
  hésitations.
- **Traduction** : EN→FR et FR→EN via [Opus-MT](https://huggingface.co/Helsinki-NLP)
  (Helsinki-NLP), ~300 Mo par direction.
- **Administration** : choix du micro, du programme de destination
  (Bloc-notes, Notepad++...), emplacement des modèles sur le disque de
  votre choix, téléchargement et mise à jour individuels ou globaux.

Aucune donnée ne quitte votre machine.

## Installation

> 💡 Le plus simple : téléchargez **VoxNote.exe** depuis la page
> [Releases](https://github.com/dalbertini/VoxNote/releases) — aucune
> installation Python nécessaire. Le détail est dans le
> [guide d'utilisation](docs/utilisation.md).

```bash
pip install -r requirements.txt
python voxnote.py
```

Au premier lancement, ouvrez l'onglet **Administration générale** pour
télécharger les modèles (~1,5 Go au total) et, si vous le souhaitez,
choisir leur emplacement sur disque.

## Antivirus (Kaspersky, Windows Defender...)

VoxNote utilise légitimement deux fonctions surveillées de près par les
antivirus : le **microphone** (dictée) et un **hook clavier global**
(raccourci de dictée, même fenêtre inactive). Un script Python qui ouvre
le micro et écoute le clavier ressemble à un logiciel espion pour un
antivirus ; c'est un faux positif normal.

- **Au premier lancement**, l'antivirus peut afficher une demande
  d'autorisation d'accès au micro : cochez *« Mémoriser le choix pour
  cette application »* avant d'autoriser.
- **Si la demande revient à chaque lancement** (le PID du processus
  change, c'est normal) : créez la règle sur le *chemin* de
  l'application, pas sur le processus. Dans Kaspersky :
  *Paramètres → Protection → Zone de confiance → Ajouter* l'application
  `voxnote.py` en cochant *« Ne pas hériter des restrictions de
  l'application parente »* et *« Ne pas activer le contrôle de
  l'enregistrement des données personnelles »*.
- **La solution définitive** est de lancer VoxNote via son exécutable
  (voir ci-dessous) : l'identité de l'application devient fixe et une
  seule règle antivirus suffit pour toujours.

VoxNote est 100 % local : rien ne quitte votre machine, aucun compte,
aucune télémétrie.

## Créer l'exécutable (optionnel)

```bash
pip install pyinstaller
build.bat
```

Le script `build.bat` appelle PyInstaller avec les options nécessaires
(`--collect-all kernels --collect-all transformers` + embarquement de
`python3.dll`), sans lesquelles l'exécutable plante au chargement des
modèles. L'exécutable `dist/VoxNote.exe` (~250 Mo) fonctionne sans
installation Python. Placez-le dans le dossier de votre choix ; la
configuration (`config.json`) se crée à côté de lui.

## Licences

- Code : MIT
- Cohere Transcribe 2 Nano : Apache 2.0
- Opus-MT : CC BY 4.0
