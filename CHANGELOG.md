# Changelog — VoxNote

Toutes les versions notables sont documentées ici.
Format : [SemVer](https://semver.org/lang/fr/).

## [0.4.5] — 27 décembre 2026

### Corrigé
- Thème sombre : la case « Réduire dans la zone de notification »
  devenait illisible au survol de la souris (fond actif clair hérité
  du thème clam). Le survol utilise désormais la palette du thème.

## [0.4.4] — 27 décembre 2026

### Modifié
- Onglet « À propos » : nouveau bandeau d'en-tête — logo 128 px à
  gauche, titre/version/statut de mise à jour à droite. Les mentions
  du bas (locale, « fabriqué avec amour ») sont de nouveau visibles
  sans agrandir la fenêtre.

## [0.4.3] — 27 décembre 2026

### Modifié
- L'emplacement des modèles IA (dossier de téléchargement) déménage
  de l'onglet « Administration générale » vers l'onglet « Modèles
  IA », qui devient autonome : emplacement, installation, mises à
  jour.

## [0.4.2] — 27 décembre 2026

### Modifié
- Les modèles IA ont leur propre onglet « Modèles IA » (listes
  d'installation, vérification des mises à jour), l'onglet
  Administration générale conserve les réglages (micro, programme
  cible, raccourcis, dossier des modèles). Structure prête pour
  accueillir de futurs modèles.

## [0.4.1] — 27 décembre 2026

### Modifié
- Le bouton thème et l'option systray passent dans un **bandeau en
  bas** de la fenêtre (plus de hauteur perdue pour les onglets : le
  statut « Vérifier les mises à jour » n'est plus tronqué).
- Le systray est désormais **activable/désactivable** (case à cocher
  « Réduire dans la zone de notification à la fermeture », mémorisée) :
  décochée, la croix quitte normalement.

## [0.4.0] — 27 décembre 2026

### Ajouté
- **Thème clair / sombre** : bouton lune 🌙 / soleil ☀️ en haut à
  droite, palette sombre douce (gris ardoise, pas de noir profond),
  choix mémorisé dans config.json.
- **Réduction vers le systray** : la croix de la fenêtre ne quit plus,
  VoxNote se réduit près de l'horloge et continue de fonctionner
  (raccourci global actif). Menu du tray : Ouvrir / Dicter / Quitter.
  Nécessite pystray + pillow (requirements.txt mis à jour).

## [0.3.5] — 26 décembre 2026

### Modifié
- Bouton « Mettre à jour tous les modèles » renommé « Vérifier les
  mises à jour » (plus fidèle : il vérifie, et met à jour si besoin).
- Le message d'état des modèles s'enroule désormais sur plusieurs
  lignes au lieu d'être tronqué au bord de la fenêtre.

## [0.3.4] — 26 décembre 2026

### Corrigé
- exe : « Mettre à jour tous les modèles » plantait avec « 'NoneType'
  object has no attribute 'write' » — dans l'exe --noconsole,
  sys.stdout/stderr valent None et la barre de progression de
  huggingface_hub ne peut pas écrire. Les flux manquants sont
  désormais redirigés vers voxnote.log.

## [0.3.3] — 26 décembre 2026

### Corrigé
- La version affichée dans « À propos » était figée en 0.3.0 : elle
  est désormais lue depuis le fichier VERSION (source unique de
  vérité), embarqué dans l'exe PyInstaller.

## [0.3.2] — 26 décembre 2026

### Ajouté
- Onglet « À propos » : le logo s'affiche en grand au sommet.

## [0.3.1] — 26 décembre 2026

### Ajouté
- Logo VoxNote (variante « bulle de dictée ») : logo.svg vectoriel,
  make_icon.py qui génère logo_48.png, logo_256.png et logo.ico
  (multi-tailles) via Pillow ; icône de la fenêtre Tkinter et de
  l'exécutable PyInstaller (--icon dans build.bat).

## [0.3.0] — 26 décembre 2026

### Ajouté
- Onglet « À propos » : version, lien GitHub, licences, vérification
  automatique de mise à jour au démarrage (comparaison avec la dernière
  release GitHub, proposition d'ouvrir la page de téléchargement).
- Traduction : le sens choisi est mémorisé dans config.json.

### Modifié
- Traduction : FR→EN par défaut au premier lancement.
- Périphériques : la liste des micros détecte désormais les
  périphériques branchés après le lancement (réinitialisation PortAudio
  avant chaque scan — PortAudio n'énumère qu'au démarrage du
  processus, d'où les rafraichissements sans effet).

## [0.2.15] — 25 décembre 2026

### Corrigé
- `use_kernels=False` au chargement des modèles : coupe à la racine la
  recherche de noyaux Hub (GPU uniquement), source des avertissements
  « No kernel mapping found » répétés sur chaque couche en CPU.

## [0.2.14] — 25 décembre 2026

### Modifié
- Supprime l'avertissement répété « No kernel mapping found for layer
  RMSNorm/GeLU... » : couches sans noyau Hub = implémentation PyTorch
  normale, comportement voulu, console désormais propre.

## [0.2.13] — 24 décembre 2026

### Corrigé
- Exe : les valeurs des enums du stub `kernels` sont désormais des
  instances de leur classe (le setter `kernels_mode` de transformers
  valide `isinstance(value, Mode)`). Le modèle se chargeait déjà —
  dernier maillon : `model.eval()`.

## [0.2.12] — 24 décembre 2026

### Corrigé
- Exe : le stub `kernels` génère des enums complets à la volée
  (Device, KernelizeFallback, LayerRepository, Mode...), avec objets
  constants par attribut pour des comparaisons fiables — couvre tous
  les symboles listés dans transformers/integrations/hub_kernels.py.

## [0.2.11] — 24 décembre 2026

### Corrigé
- Exe : le stub `kernels` fournit un enum `Mode` minimaliste
  (TRAINING/INFERENCE) exigé par `modeling_utils.set_use_kernels`.

## [0.2.10] — 24 décembre 2026

### Corrigé
- Exe : neutralise la table des noyaux Hub de transformers
  (`_build_kernel_mapping` exigeait la vraie API `kernels`, enum Mode,
  etc.) — VoxNote n'utilise aucun noyau Hub, table vide et fonctions
  no-op, patchées dès l'import de transformers dans `load_stt` et
  `load_mt`.

## [0.2.9] — 24 décembre 2026

### Corrigé
- Exe : le stub `kernels` renvoie désormais un décorateur transparent
  (au lieu de lever une exception). `transformers` l'utilise comme
  décorateur sur ses activations
  (`@use_kernel_forward_from_hub("GeluTanh")`).

## [0.2.8] — 24 décembre 2026

### Corrigé
- Exe : le stub `kernels` reçoit une `__spec__` valide
  (importlib.util.find_spec exige sinon « kernels.__spec__ is None »).
  torch se charge désormais jusqu'au bout dans l'exe.

## [0.2.7] — 24 décembre 2026

### Corrigé
- Exe : étend le blindage `inspect` à `getmodule`, `getabsfile` et
  `getsourcefile` — torch.library les appelle aussi pour ses
  diagnostics et faisait planter l'import
  (« _path_normpath ... not function »).

## [0.2.6] — 24 décembre 2026

### Corrigé
- Exe : blinde `inspect.getframeinfo` avant l'import de torch. Son
  initialisation (`register_fake`) appelait getframeinfo pour un simple
  diagnostic et plantait dans l'exe PyInstaller
  (« _path_normpath: path should be string ... not function »).

## [0.2.5] — 24 décembre 2026

### Corrigé
- Contourne définitivement le bug PyInstaller `kernels._rust` (DLL load
  failed) : si le module Rust optionnel `kernels` (noyaux du Hub, non
  utilisés par VoxNote) ne peut pas être importé, un stub le remplace.
  L'exe n'a plus besoin de le charger du tout.

## [0.2.4] — 24 décembre 2026

### Corrigé
- `build.bat` : embarque `python3.dll` (API stable) que PyInstaller
  n'inclut pas par défaut ; les extensions Rust/PyO3 comme
  `kernels._rust` se lient à elle, d'où le « DLL load failed »
  persistant dans l'exe malgré `--collect-all kernels`.

## [0.2.3] — 24 décembre 2026

### Corrigé
- `build.bat` : embarque `kernels` (le binaire Rust `_rust.pyd` manquait
  dans l'exe → « DLL load failed » à la dictée) et tous les sous-modules
  `transformers` (modèles chargés dynamiquement : Cohere ASR, Marian).

## [0.2.2] — 24 décembre 2026

### Ajouté
- README : section « Antivirus » (faux positifs micro/clavier, règle
  Kaspersky sur le chemin, pas le PID) et « Créer l'exécutable ».
- `build.bat` : construction de `dist/VoxNote.exe` en un double-clic
  (PyInstaller onefile, sans console).

## [0.2.1] — 24 décembre 2026

### Corrigé
- Traduction : force `use_safetensors=True` pour Opus-MT. Les dépôts
  Helsinki-NLP proposent un model.safetensors moderne ; l'ancien
  pytorch_model.bin (pickle) est refusé par PyTorch ≥ 2.6
  (`weights_only=True`).

## [0.2.0] — 24 décembre 2026

### Ajouté
- Bouton **« → Traduire »** dans l'onglet Dictée : envoie le texte dicté
  dans l'onglet Traduction et lance la traduction immédiatement.
- **Raccourci clavier global** configurable dans l'onglet Administration
  (par défaut Ctrl+Alt+D) : bascule enregistrement/transcription même si
  VoxNote n'est pas la fenêtre active (bibliothèque `keyboard`).
- Dépendance `keyboard` ajoutée aux requirements.

## [0.1.6] — 24 décembre 2026

### Corrigé
- Ajoute `sentencepiece` aux dépendances : sans lui, AutoTokenizer ne
  reconnaît pas la classe Marian des modèles Opus-MT et la traduction
  échoue (« Unrecognized configuration class MarianConfig »).

## [0.1.5] — 24 décembre 2026

### Modifié
- Supprime `max_new_tokens` redondant (le generation_config du modèle
  fixe déjà max_length=512) : console propre, plus d'avertissement.

## [0.1.4] — 24 décembre 2026

### Corrigé
- `RuntimeError: Input type (float) and bias type (BFloat16)` : le modèle
  Cohere est maintenant chargé en float32 sur CPU et les entrées sont
  alignées sur le device/dtype du modèle. La transcription fonctionne.

## [0.1.3] — 24 décembre 2026

### Corrigé
- Diagnostic de la dictée : journal `voxnote.log` (durée audio, niveau
  sonore, texte transcrit, erreurs complètes) et messages d'état
  explicites (trop court / aucun texte / erreur).

## [0.1.2] — 24 décembre 2026

### Corrigé
- Utilise le vrai argument Cohere `transcript_mode="clean"/"verbatim"`
  (l'ancien `clean=` était ignoré par transformers 5.27) : les
  hésitations sont désormais réellement retirées quand l'option est active.

## [0.1.1] — 24 décembre 2026

### Corrigé
- Silence l'avertissement de symlinks de huggingface_hub sur les disques
  Windows non compatibles (HF_HUB_DISABLE_SYMLINKS_WARNING=1 par défaut).

## [Non publié]

### Prévu
- Raccourcis clavier globaux (à configurer dans l'onglet Administration)
- Envoi direct du texte dicté dans la fenêtre active (SendInput)

## [0.1.0] — 24 décembre 2026

### Ajouté
- Onglet **Dictée** : push-to-talk (maintenir le bouton, parler, relâcher),
  transcription locale via Cohere Transcribe 2 Nano, français, mode
  « clean » retirant hésitations et répétitions, zone de texte interne,
  copie presse-papiers, envoi vers programme externe.
- Onglet **Traduction** : EN→FR et FR→EN via Opus-MT (Helsinki-NLP),
  bouton d'inversion du sens, traduction en tâche de fond.
- Onglet **Administration générale** : choix du périphérique audio
  d'entrée, programme de destination (interne / Bloc-notes / exe au choix),
  emplacement des modèles sur le disque de votre choix, téléchargement et
  mise à jour des modèles (individuels + bouton global via comparaison
  des sha Hugging Face).
- Configuration persistée dans `config.json` (exclu du dépôt).
- Fichier unique `voxnote.py`, licence code MIT.
