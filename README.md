# VoxNote

Dictée vocale et traduction EN↔FR, **100 % locales**, pour Windows.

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

```bash
pip install -r requirements.txt
python voxnote.py
```

Au premier lancement, ouvrez l'onglet **Administration générale** pour
télécharger les modèles (~1,5 Go au total) et, si vous le souhaitez,
choisir leur emplacement sur disque.

## Licences

- Code : MIT
- Cohere Transcribe 2 Nano : Apache 2.0
- Opus-MT : CC BY 4.0
