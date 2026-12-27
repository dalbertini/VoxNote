# -*- coding: utf-8 -*-
"""
VoxNote — dictée & traduction locales (Windows, Tkinter)
=====================================================================

Onglets :
  1. Dictée            : push-to-talk (maintenir le bouton pour parler),
                         transcription via Cohere Transcribe 2 Nano,
                         sortie vers zone de texte interne, presse-papiers
                         ou programme externe (Bloc-notes, Notepad++...).
  2. Traduction        : EN<->FR via Opus-MT (Helsinki-NLP), local.
  3. Administration    : choix du périphérique audio d'entrée,
                         programme de destination, raccourcis clavier.
  4. Modèles IA        : emplacement des modèles, téléchargement et
                         mise à jour (individuels ou bouton global).
  5. À propos         : version, licences, lien GitHub, vérification
                         automatique de mise à jour au démarrage.

Thème clair/sombre (bouton lune/soleil en haut à droite), réduction
vers la zone de notification Windows (systray) au lieu de quitter
lorsqu'on ferme la fenêtre (nécessite pystray + pillow).

Installation (une seule fois) :
    pip install torch transformers huggingface_hub sounddevice numpy

Puis simplement :
    python voxnote.py

Les modèles (~1,5 Go au total) se téléchargent depuis l'onglet
Administration au premier lancement. Tout tourne en local, aucune
donnée ne quitte la machine.

Licence du code : MIT. Modèles : Apache 2.0 (Cohere nano) et CC BY 4.0
(Opus-MT, vérifier la version).
"""

import json
import os

# Cache HF sans symlinks (disques non NTFS / mode développeur désactivé) :
# désactive l'avertissement inutile de huggingface_hub.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def _install_kernels_stub():
    """Contourne un bug PyInstaller : l'extension Rust `kernels._rust`
    ne se charge pas dans l'exe (DLL introuvable). Ce module ne sert
    qu'aux noyaux téléchargés depuis le Hub, inutile pour VoxNote : on
    le remplace par un stub si l'import échoue (typiquement dans l'exe).
    Sous Python normal, le vrai module est utilisé sans changement."""
    import sys
    import types
    if "kernels" in sys.modules:
        return
    try:
        import kernels  # noqa: F401  (dispo ? on ne touche à rien)
        return
    except Exception:
        pass

    # Symboles « classe/enum » utilisés par transformers (hub_kernels.py) :
    # Device, Mode, KernelizeFallback, etc. Chaque attribut accédé renvoie
    # toujours le même objet (comparaisons fiables).
    _ENUM_NAMES = {
        "CUDAProperties", "Device", "KernelizeFallback",
        "LayerRepository", "LocalLayerRepository", "Mode",
        "ROCMProperties", "KernelMode", "DeviceMode",
    }
    _CONST_CACHE = {}

    def _get_const(enum_name, attr):
        key = (enum_name, attr)
        if key not in _CONST_CACHE:
            class _Const:
                def __call__(self, *args, **kwargs):
                    def _passthrough(obj):
                        return obj
                    return _passthrough
                def __repr__(self):
                    return f"<stub {enum_name}.{attr}>"
            _CONST_CACHE[key] = _Const()
        return _CONST_CACHE[key]

    class _EnumMeta(type):
        def __getattr__(cls, attr):
            if attr.startswith("__"):
                raise AttributeError(attr)
            key = (cls.__name__, attr)
            # instances de la classe : isinstance(value, Mode) doit marcher
            if key not in _CONST_CACHE or not isinstance(_CONST_CACHE[key], cls):
                _CONST_CACHE[key] = cls()
            return _CONST_CACHE[key]

    def _make_enum_stub(name):
        body = {"__repr__": lambda self: f"<stub {name}>"}
        return _EnumMeta(name, (), body)

    class _KernelsStub(types.ModuleType):
        def __getattr__(self, name):
            if name == "__version__":
                return "0.0.0"
            if name == "__path__":
                raise AttributeError(name)
            if name in _ENUM_NAMES:
                return _make_enum_stub(name)

            def _stub_func(*args, **kwargs):
                # Decorateur/comme appel : rend l'objet decore inchangé.
                def _passthrough(obj):
                    return obj
                return _passthrough
            return _stub_func

    sys.modules["kernels"] = _KernelsStub("kernels")
    # transformers appelle importlib.util.find_spec("kernels") :
    # un module sans __spec__ valide lève « kernels.__spec__ is None ».
    import importlib.machinery
    stub = sys.modules["kernels"]
    spec = importlib.machinery.ModuleSpec("kernels", loader=None)
    stub.__spec__ = spec
    spec.loader_state = None


_install_kernels_stub()


def _patch_inspect_for_torch():
    """Dans l'exe PyInstaller, torch.library._register_fake appelle
    inspect.getframeinfo (pour un simple message de diagnostic) et ce
    appel échoue (« _path_normpath: path should be string ... not
    function ») à cause du hook inspect de PyInstaller. On blinde
    getframeinfo : en cas d'échec, on renvoie un frame vide au lieu de
    faire planter l'import de torch."""
    import inspect

    _orig_getframeinfo = inspect.getframeinfo

    class _FrameFallback:
        filename = "<indisponible>"
        lineno = 0
        function = ""
        code_context = ()
        index = None

    def _safe_getframeinfo(*args, **kwargs):
        try:
            return _orig_getframeinfo(*args, **kwargs)
        except Exception:
            return _FrameFallback()

    inspect.getframeinfo = _safe_getframeinfo

    # torch/library.py appelle aussi inspect.getmodule(frame) pour un
    # diagnostic ; même blindage pour toute la famille inspect.
    _orig_getmodule = inspect.getmodule

    def _safe_getmodule(*args, **kwargs):
        try:
            return _orig_getmodule(*args, **kwargs)
        except Exception:
            return None

    inspect.getmodule = _safe_getmodule

    _orig_getabsfile = inspect.getabsfile

    def _safe_getabsfile(*args, **kwargs):
        try:
            return _orig_getabsfile(*args, **kwargs)
        except Exception:
            return "<indisponible>"

    inspect.getabsfile = _safe_getabsfile

    _orig_getsourcefile = inspect.getsourcefile

    def _safe_getsourcefile(*args, **kwargs):
        try:
            return _orig_getsourcefile(*args, **kwargs)
        except Exception:
            return None

    inspect.getsourcefile = _safe_getsourcefile


_patch_inspect_for_torch()


def _patch_transformers_kernel_mapping():
    """Neutralise la construction de la table des noyaux Hub par
    transformers (`set_use_kernels` → `_build_kernel_mapping`), qui
    exige la vraie API du paquet `kernels` (enum Mode, etc.). VoxNote
    n'utilise aucun noyau Hub : table vide, fonctions no-op."""
    try:
        import transformers.integrations.hub_kernels as _hk
    except Exception:
        return
    if getattr(_hk, "_voxnote_patched", False):
        return
    _hk._build_kernel_mapping = lambda: {}
    _hk.register_kernel_mapping_transformers = lambda: None
    _hk.get_kernel_mapping_transformers = lambda: {}
    _hk._voxnote_patched = True
    # Les couches sans noyau Hub affichent un avertissement verbeux
    # (« No kernel mapping found for layer ... Defaulting to original
    # forward implementation ») : c'est le comportement voulu, on le
    # supprime pour garder une console propre.
    import logging

    class _NoKernelMappingFilter(logging.Filter):
        def filter(self, record):
            return "No kernel mapping found" not in record.getMessage()

    _lg = logging.getLogger("transformers")
    if not any(isinstance(f, _NoKernelMappingFilter) for f in _lg.filters):
        _lg.addFilter(_NoKernelMappingFilter)


import sys
import threading
import subprocess
import tempfile
import queue


def _fix_noconsole_streams():
    """Dans l'exe PyInstaller --noconsole, sys.stdout/stderr valent
    None. Les bibliothèques qui écrivent dessus (barre de progression
    de huggingface_hub, avertissements, etc.) plantent alors avec
    « 'NoneType' object has no attribute 'write' ». On redirige les
    flux manquants vers voxnote.log, plus utile qu'un silence total."""
    import io
    missing = []
    if sys.stdout is None:
        missing.append(("stdout", "stdout"))
    if sys.stderr is None:
        missing.append(("stderr", "stderr"))
    if not missing:
        return
    try:
        log = open(os.path.join(APP_DIR, "voxnote.log"), "a",
                   encoding="utf-8", buffering=1)
    except Exception:
        log = io.StringIO()

    class _LogWriter:
        def __init__(self, tag, stream):
            self._tag, self._s = tag, stream

        def write(self, s):
            self._s.write(s)

        def flush(self):
            try:
                self._s.flush()
            except Exception:
                pass

        def isatty(self):
            return False

    for attr, tag in missing:
        setattr(sys, attr, _LogWriter(tag, log))


_fix_noconsole_streams()

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
GITHUB_URL = "https://github.com/dalbertini/VoxNote"
RELEASES_API = GITHUB_URL.replace("github.com", "api.github.com") + \
    "/repos/dalbertini/VoxNote/releases/latest"


def _resource(name):
    """Cherche une ressource : à côté du programme, puis dans l'exe
    PyInstaller (dossier temporaire _MEIPASS)."""
    p = os.path.join(APP_DIR, name)
    if os.path.exists(p):
        return p
    meip = getattr(sys, "_MEIPASS", None)
    if meip:
        p2 = os.path.join(meip, name)
        if os.path.exists(p2):
            return p2
    return None


def _app_version():
    """Version lue depuis le fichier VERSION (source unique de vérité,
    embarqué dans l'exe). Repli si le fichier est absent."""
    p = _resource("VERSION")
    if p:
        try:
            with open(p, "r", encoding="utf-8") as f:
                v = f.read().strip()
            if v:
                return v
        except Exception:
            pass
    return "0.3.2"


APP_VERSION = _app_version()

# Palettes : « clair » fidèle au look Windows habituel, « sombre » doux
# (gris ardoise, pas de noir profond) pour reposer les yeux.
THEMES = {
    "light": {
        "bg": "#f0f0f0", "fg": "#202020", "entry": "#ffffff",
        "muted": "#666666", "btn": "#e1e1e1", "btn_active": "#c9c9c9",
        "tab": "#e6e6e6", "tab_active": "#f0f0f0",
    },
    "dark": {
        "bg": "#3c4043", "fg": "#e8eaed", "entry": "#4a4f54",
        "muted": "#aab0b5", "btn": "#4a4f54", "btn_active": "#585d62",
        "tab": "#33373a", "tab_active": "#4a4f54",
    },
}

# --------------------------------------------------------------------------
# Définition des modèles gérés
# --------------------------------------------------------------------------

MODELS = {
    "cohere": {
        "label": "Cohere Transcribe 2 Nano (dictée)",
        "repo": "CohereLabs/cohere-transcribe-2.0-nano",
    },
    "opus_enfr": {
        "label": "Opus-MT EN→FR (traduction)",
        "repo": "Helsinki-NLP/opus-mt-en-fr",
    },
    "opus_fren": {
        "label": "Opus-MT FR→EN (traduction)",
        "repo": "Helsinki-NLP/opus-mt-fr-en",
    },
}

SAMPLE_RATE = 16000  # Cohere nano attend du 16 kHz


# --------------------------------------------------------------------------
# Configuration persistante
# --------------------------------------------------------------------------

def load_config():
    cfg = {
        "input_device": None,          # index sounddevice ou None (défaut)
        "target_program": "interne",   # "interne" | "notepad" | chemin exe
        "clean_transcript": True,      # retirer hésitations et répétitions
        "models_dir": None,            # dossier des modèles (ex: D:\modeles)
        "hotkey_dict": "ctrl+alt+d",   # raccourci global dictée (bascule)
        "theme": "light",              # "light" | "dark"
        "minimize_to_tray": True,      # croix = systray au lieu de quitter
    }
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Config non sauvegardée :", e)


LOG_PATH = os.path.join(APP_DIR, "voxnote.log")


def _log(msg):
    """Journal de diagnostic simple (voxnote.log à côté du programme)."""
    from datetime import datetime
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        print(line, end="")


# --------------------------------------------------------------------------
# Hub Hugging Face : téléchargement, version, mise à jour
# --------------------------------------------------------------------------

class ModelHub:
    """Gestion du cache local des modèles + suivi de version."""

    def __init__(self, models_dir=None):
        from huggingface_hub import HfApi, snapshot_download
        self.api = HfApi()
        self.snapshot_download = snapshot_download
        self.models_dir = models_dir  # None = cache par défaut de Windows

    def _download_kwargs(self):
        return {"cache_dir": self.models_dir} if self.models_dir else {}

    def local_version(self, repo):
        """Retourne le sha du commit actuellement en cache, ou None."""
        ver_file = os.path.join(APP_DIR, "models_versions.json")
        if os.path.exists(ver_file):
            try:
                with open(ver_file, "r", encoding="utf-8") as f:
                    return json.load(f).get(repo)
            except Exception:
                return None
        return None

    def remote_version(self, repo):
        return self.api.model_info(repo).sha

    def is_downloaded(self, repo):
        try:
            self.snapshot_download(repo, local_files_only=True,
                                    **self._download_kwargs())
            return True
        except Exception:
            return False

    def download(self, repo, progress_cb=None):
        """Télécharge (ou met à jour) le modèle. Retourne le sha."""
        path = self.snapshot_download(repo, **self._download_kwargs())
        sha = self.api.model_info(repo).sha
        ver_file = os.path.join(APP_DIR, "models_versions.json")
        versions = {}
        if os.path.exists(ver_file):
            try:
                with open(ver_file, "r", encoding="utf-8") as f:
                    versions = json.load(f)
            except Exception:
                versions = {}
        versions[repo] = sha
        with open(ver_file, "w", encoding="utf-8") as f:
            json.dump(versions, f, indent=2)
        return path


# --------------------------------------------------------------------------
# Moteur de transcription (Cohere nano) et de traduction (Opus-MT)
# --------------------------------------------------------------------------

class Engines:
    """Charge les modèles une seule fois, en RAM, à la demande."""

    def __init__(self, cfg=None):
        self._cfg = cfg or {}
        self._st = {}     # (processor, model) transcription
        self._mt = {}     # (tokenizer, model) traduction
        self._lock = threading.Lock()

    def _hf(self):
        """Kwargs de chargement (dossier modèles personnalisé).
        use_kernels=False : pas de noyaux Hub (GPU) → évite les
        avertissements « No kernel mapping found » sur CPU."""
        d = self._cfg.get("models_dir")
        k = {"use_kernels": False}
        if d:
            k["cache_dir"] = d
        return k

    # ---- transcription -------------------------------------------------
    def load_stt(self):
        key = "cohere"
        with self._lock:
            if key in self._st:
                return self._st[key]
            import torch
            from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq
            _patch_transformers_kernel_mapping()
            repo = MODELS["cohere"]["repo"]
            processor = AutoProcessor.from_pretrained(repo, **self._hf())
            # float32 : les poids BFloat16 par défaut font échouer la
            # convolution sur CPU (type d'entrée != type des biais).
            model = AutoModelForSpeechSeq2Seq.from_pretrained(
                repo, dtype=torch.float32, **self._hf())
            model.eval()
            self._st[key] = (processor, model)
            return self._st[key]

    def transcribe(self, audio_16k, language="fr", clean=True):
        """audio_16k : liste/numpy mono 16 kHz. Retourne le texte."""
        import torch
        import numpy as np
        processor, model = self.load_stt()
        audio = np.asarray(audio_16k, dtype=np.float32)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)

        # API dédiée des modèles Cohere Transcribe (transformers >= 5.27)
        if hasattr(processor, "apply_transcription_request"):
            inputs = processor.apply_transcription_request(
                audio, language=language,
                transcript_mode="clean" if clean else "verbatim",
            )
        else:  # repli générique type Whisper
            inputs = processor(audio, sampling_rate=SAMPLE_RATE,
                               return_tensors="pt")

        # aligne device et dtype (comme dans la doc Cohere/transformers)
        if hasattr(inputs, "to"):
            inputs = inputs.to(device=model.device,
                               dtype=next(model.parameters()).dtype)

        with torch.no_grad():
            generated = model.generate(
                **inputs,
                num_beams=1,
                do_sample=False,
            )
        text = processor.batch_decode(
            generated, skip_special_tokens=True)[0].strip()
        return text

    # ---- traduction -----------------------------------------------------
    def load_mt(self, direction):
        """direction : 'en-fr' ou 'fr-en'."""
        with self._lock:
            if direction in self._mt:
                return self._mt[direction]
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            _patch_transformers_kernel_mapping()
            repo = MODELS["opus_enfr" if direction == "en-fr" else "opus_fren"]["repo"]
            tok = AutoTokenizer.from_pretrained(repo, **self._hf())
            # use_safetensors=True : évite l'ancien pytorch_model.bin
            # (format pickle refusé par PyTorch >= 2.6 avec weights_only)
            model = AutoModelForSeq2SeqLM.from_pretrained(
                repo, use_safetensors=True, **self._hf())
            model.eval()
            self._mt[direction] = (tok, model)
            return self._mt[direction]

    def translate(self, text, direction):
        import torch
        tok, model = self.load_mt(direction)
        batch = tok([text], return_tensors="pt", truncation=True,
                    max_length=512)
        with torch.no_grad():
            gen = model.generate(**batch, max_new_tokens=512,
                                 num_beams=4)
        return tok.decode(gen[0], skip_special_tokens=True).strip()


# --------------------------------------------------------------------------
# Enregistreur push-to-talk
# --------------------------------------------------------------------------

class Recorder:
    """Enregistre depuis le micro choisi dans un thread, 16 kHz mono."""

    def __init__(self, device_index=None):
        self.device_index = device_index
        self._q = queue.Queue()
        self._stream = None

    def start(self):
        import sounddevice as sd
        self._q = queue.Queue()

        def callback(indata, frames, time_info, status):
            self._q.put(indata.copy())

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            device=self.device_index, callback=callback,
        )
        self._stream.start()

    def stop(self):
        """Arrête et retourne le numpy array mono 16 kHz."""
        import numpy as np
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        chunks = []
        while not self._q.empty():
            chunks.append(self._q.get())
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks, axis=0).flatten()


# --------------------------------------------------------------------------
# Interface Tkinter
# --------------------------------------------------------------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("VoxNote — dictée & traduction locales")
        self.geometry("880x640")
        self.minsize(720, 520)
        try:
            ico = _resource("logo.ico")
            if ico:
                self.iconbitmap(ico)
        except Exception:
            pass

        self.cfg = load_config()
        self._muted_labels = []   # étiquettes grisées, recolorées au thème
        self.engines = Engines(self.cfg)
        try:
            self.hub = ModelHub(self.cfg.get("models_dir"))
        except Exception:
            self.hub = None

        self._build_notebook()
        self._build_dictation_tab()
        self._build_translation_tab()
        self._build_admin_tab()
        self._build_models_tab()
        self._build_about_tab()
        self._apply_theme(self.cfg.get("theme", "light"))
        self._thread(self._check_update)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------------------------------------------------------- thème
    def _save_tray_pref(self):
        """Mémorise la préférence « réduire vers le systray »."""
        self.cfg["minimize_to_tray"] = bool(self.var_tray.get())
        save_config(self.cfg)
        if not self.cfg["minimize_to_tray"]:
            # option désactivée : on arrête l'icône du tray si présente
            ic = getattr(self, "_tray_icon", None)
            if ic is not None:
                try:
                    ic.stop()
                except Exception:
                    pass
                self._tray_icon = None
                if not self.winfo_viewable():
                    self.deiconify()

    def _toggle_theme(self):
        cur = self.cfg.get("theme", "light")
        new = "dark" if cur == "light" else "light"
        self.cfg["theme"] = new
        save_config(self.cfg)
        self._apply_theme(new)

    def _apply_theme(self, name):
        """Applique la palette claire ou sombre à toute l'interface."""
        if name not in THEMES:
            name = "light"
        p = THEMES[name]
        self._palette = p
        self.configure(bg=p["bg"])
        style = ttk.Style(self)
        style.configure(".", background=p["bg"], foreground=p["fg"])
        style.configure("TFrame", background=p["bg"])
        style.configure("TLabel", background=p["bg"], foreground=p["fg"])
        style.configure("TLabelframe", background=p["bg"],
                         foreground=p["fg"])
        style.configure("TLabelframe.Label", background=p["bg"],
                         foreground=p["fg"])
        style.configure("TNotebook", background=p["bg"],
                         borderwidth=0)
        style.configure("TNotebook.Tab", background=p["tab"],
                         foreground=p["fg"], padding=(10, 5))
        style.map("TNotebook.Tab",
                  background=[("selected", p["tab_active"])])
        style.configure("TButton", background=p["btn"],
                         foreground=p["fg"], padding=(6, 3))
        style.map("TButton",
                  background=[("active", p["btn_active"])],
                  foreground=[("active", p["fg"])])
        # cases à cocher : sans ce map, le survol garde le fond clair
        # par défaut de clam et le texte du mode sombre devient illisible
        style.configure("TCheckbutton", background=p["bg"],
                        foreground=p["fg"])
        style.map("TCheckbutton",
                  background=[("active", p["bg"])],
                  foreground=[("active", p["fg"])])
        style.configure("TCombobox", fieldbackground=p["entry"],
                        background=p["bg"], foreground=p["fg"],
                        arrowcolor=p["fg"])
        # menu déroulant des combobox
        self.option_add("*TCombobox*Listbox.background", p["entry"])
        self.option_add("*TCombobox*Listbox.foreground", p["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground",
                        p["btn_active"])
        # zones de texte
        for w in (getattr(self, "txt_dict", None),
                  getattr(self, "txt_src", None),
                  getattr(self, "txt_dst", None)):
            if w is not None:
                w.config(bg=p["entry"], fg=p["fg"],
                         insertbackground=p["fg"],
                         selectbackground=p["btn_active"])
        # étiquettes grisées
        for w in self._muted_labels:
            try:
                w.config(foreground=p["muted"])
            except Exception:
                pass
        # bouton lune/soleil
        if hasattr(self, "btn_theme"):
            self.btn_theme.config(text="☀️" if name == "dark" else "🌙")
        # les statuts de modèles gardent leurs couleurs dynamiques ;
        # on les rafraîchit pour éviter un contraste hérité.
        if hasattr(self, "model_rows") and self.model_rows:
            self._thread(self._check_all_models)

    # ---------------------------------------------------------------- utils
    def _thread(self, fn):
        t = threading.Thread(target=fn, daemon=True)
        t.start()

    def _ui(self, fn):
        """Exécute fn dans le thread Tk (thread-safe)."""
        self.after(0, fn)

    # ------------------------------------------------------------ notebook
    def _build_notebook(self):
        style = ttk.Style(self)
        # clam : thème ttk dont les couleurs sont réellement modifiables
        # (contrairement à vista, figé par Windows).
        try:
            style.theme_use("clam")
        except Exception:
            pass
        # Bandeau bas : bouton lune/soleil + option systray. En bas pour
        # ne pas consommer la hauteur utile des onglets.
        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        self.btn_theme = ttk.Button(bottom, text="🌙", width=4,
                                     command=self._toggle_theme,
                                     cursor="hand2")
        self.btn_theme.pack(side="right")
        self.var_tray = tk.BooleanVar(
            value=bool(self.cfg.get("minimize_to_tray", True)))
        ttk.Checkbutton(
            bottom, text="Réduire dans la zone de notification "
                         "à la fermeture",
            variable=self.var_tray,
            command=self._save_tray_pref,
        ).pack(side="right", padx=(0, 14))
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(side="top", fill="both", expand=True,
                           padx=8, pady=8)

        self.tab_dict = ttk.Frame(self.notebook, padding=10)
        self.tab_trad = ttk.Frame(self.notebook, padding=10)
        self.tab_admin = ttk.Frame(self.notebook, padding=10)
        self.tab_models = ttk.Frame(self.notebook, padding=10)
        self.tab_about = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_dict, text="  Dictée  ")
        self.notebook.add(self.tab_trad, text="  Traduction  ")
        self.notebook.add(self.tab_admin, text="  Administration générale  ")
        self.notebook.add(self.tab_models, text="  Modèles IA  ")
        self.notebook.add(self.tab_about, text="  À propos  ")

    # ================================================================ DICTÉE
    def _build_dictation_tab(self):
        f = self.tab_dict

        # Ligne périphérique
        row = ttk.Frame(f)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Micro :").pack(side="left")
        self.cb_device = ttk.Combobox(row, state="readonly", width=48)
        self.cb_device.pack(side="left", padx=6)
        ttk.Button(row, text="↻", width=3,
                   command=self.refresh_devices).pack(side="left")

        # Bouton push-to-talk
        self.btn_ptt = tk.Button(
            f, text="🎤 MAINTENIR pour parler", font=("Segoe UI", 13, "bold"),
            bg="#2d6a4f", fg="white", activebackground="#40916c",
            activeforeground="white", relief="flat", padx=20, pady=16,
            cursor="arrow",
        )
        self.btn_ptt.pack(fill="x", pady=10)
        self.btn_ptt.bind("<ButtonPress-1>", self._ptt_press)
        self.btn_ptt.bind("<ButtonRelease-1>", self._ptt_release)

        self.lbl_status = ttk.Label(f, text="Prêt. Maintenez le bouton "
                                            "enfoncé et parlez.")
        self.lbl_status.pack(fill="x")

        # Zone de texte (notepad interne v1)
        lbl = ttk.Label(f, text="Texte dicté :")
        lbl.pack(fill="x", pady=(10, 2))
        self.txt_dict = tk.Text(f, wrap="word", font=("Consolas", 11),
                                undo=True, height=12)
        self.txt_dict.pack(fill="both", expand=True)

        # Actions
        row = ttk.Frame(f)
        row.pack(fill="x", pady=6)
        ttk.Button(row, text="Copier",
                   command=self._copy_dict).pack(side="left", padx=3)
        ttk.Button(row, text="Envoyer vers le programme",
                   command=self._send_to_program).pack(side="left", padx=3)
        ttk.Button(row, text="→ Traduire",
                   command=self._dict_to_translate).pack(side="left",
                                                         padx=3)
        ttk.Button(row, text="Effacer",
                   command=lambda: self.txt_dict.delete("1.0", "end")
                   ).pack(side="left", padx=3)
        self.refresh_devices()

    def refresh_devices(self):
        """Liste les micros disponibles et restaure la sélection.
        PortAudio n'énumère les périphériques qu'à l'initialisation du
        processus : sans réinitialisation, un micro branché après le
        lancement de VoxNote n'apparaît jamais. On force donc un cycle
        terminate/initialize avant chaque scan."""
        try:
            import sounddevice as sd
            try:
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
            devices = sd.query_devices()
            inputs = [(i, d["name"]) for i, d in enumerate(devices)
                      if d.get("max_input_channels", 0) > 0]
        except Exception as e:
            inputs = []
            self.lbl_status.config(text=f"Erreur audio : {e}")
        names = ["(Par défaut du système)"] + [n for _, n in inputs]
        self._device_map = [None] + [i for i, _ in inputs]
        self.cb_device["values"] = names
        # restaure la config
        sel = self.cfg.get("input_device")
        for k, idx in enumerate(self._device_map):
            if idx == sel:
                self.cb_device.current(k)
                break
        else:
            self.cb_device.current(0)
        # met aussi à jour la liste de l'onglet admin si elle existe
        if hasattr(self, "cb_admin_device"):
            self.cb_admin_device["values"] = names

    def _selected_device(self):
        k = self.cb_device.current()
        if k < 0 or not hasattr(self, "_device_map"):
            return None
        return self._device_map[k]

    def _dict_to_translate(self):
        """Envoie le texte dicté vers l'onglet Traduction et traduit."""
        txt = self.txt_dict.get("1.0", "end").strip()
        if not txt:
            self.lbl_status.config(text="Rien à traduire : dictez d'abord.")
            return
        self.txt_src.delete("1.0", "end")
        self.txt_src.insert("1.0", txt)
        self.notebook.select(self.tab_trad)
        self._do_translate()

    # --- push-to-talk -----------------------------------------------------
    def _ptt_toggle(self):
        """Bascule dictée ON/OFF (utilisé par le raccourci global)."""
        if getattr(self, "recorder", None) is not None:
            self._ptt_release()
        else:
            self._ptt_press()

    def _ptt_press(self, _event=None):
        dev = self._selected_device()
        if dev != self.cfg.get("input_device"):
            self.cfg["input_device"] = dev
            save_config(self.cfg)
        if not self.hub or not self.hub.is_downloaded(MODELS["cohere"]["repo"]):
            messagebox.showwarning(
                "Modèle absent",
                "Le modèle Cohere nano n'est pas encore téléchargé.\n"
                "Ouvrez l'onglet « Modèles IA » et lancez "
                "le téléchargement.")
            return
        try:
            self.recorder = Recorder(dev)
            self.recorder.start()
            self.btn_ptt.config(text="🔴 J'écoute... (relâchez pour "
                                     "transcrire)", bg="#7f1d1d")
            self.lbl_status.config(text="Enregistrement en cours...")
        except Exception as e:
            self.lbl_status.config(text=f"Erreur micro : {e}")

    def _ptt_release(self, _event=None):
        if not hasattr(self, "recorder") or self.recorder is None:
            return
        audio = self.recorder.stop()
        self.recorder = None
        self.btn_ptt.config(text="⏳ Transcription...", bg="#b5651d")
        self.lbl_status.config(text="Transcription en cours...")

        def work():
            import traceback
            dur = len(audio) / SAMPLE_RATE
            peak = float(abs(audio).max()) if len(audio) else 0.0
            _log(f"PTT: durée={dur:.2f}s, niveau_pic={peak:.3f}")
            text = None
            err = None
            try:
                if dur < 0.3:
                    text = ""
                else:
                    text = self.engines.transcribe(
                        audio, language="fr",
                        clean=self.cfg.get("clean_transcript", True))
                _log(f"PTT: transcription={text!r}")
            except Exception as e:
                err = e
                _log(f"PTT: ERREUR {e!r}\n{traceback.format_exc()}")
            def done():
                self.btn_ptt.config(text="🎤 MAINTENIR pour parler",
                                   bg="#2d6a4f")
                if text:
                    if self.txt_dict.index("end-1c") != "1.0":
                        self.txt_dict.insert("end", " ")
                    self.txt_dict.insert("end", text + "\n")
                    self.txt_dict.see("end")
                    self.lbl_status.config(text="Prêt.")
                elif err is not None:
                    self.lbl_status.config(
                        text=f"Erreur transcription : {err} (voir "
                             f"voxnote.log)")
                elif dur < 0.3:
                    self.lbl_status.config(
                        text="Trop court — maintenez le bouton plus longtemps.")
                else:
                    self.lbl_status.config(
                        text=f"Aucun texte détecté ({dur:.1f}s, niveau "
                             f"{peak:.2f} — micro muet ou trop loin ?)")
            self._ui(done)
        self._thread(work)

    def _copy_dict(self):
        txt = self.txt_dict.get("1.0", "end").strip()
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.lbl_status.config(text="Texte copié dans le presse-papiers.")

    def _send_to_program(self):
        """Écrit le texte dans un .txt temporaire et l'ouvre dans le
        programme configuré (Bloc-notes, Notepad++, ...)."""
        txt = self.txt_dict.get("1.0", "end").strip()
        if not txt:
            self.lbl_status.config(text="Rien à envoyer.")
            return
        prog = self.cfg.get("target_program", "interne")
        try:
            path = os.path.join(tempfile.gettempdir(), "dictee.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(txt)
            if prog == "interne":
                self.lbl_status.config(
                    text="Le texte reste dans la zone interne "
                         "(configurez un programme dans l'onglet "
                         "Administration).")
                return
            if prog == "notepad":
                subprocess.Popen(["notepad.exe", path])
            else:
                subprocess.Popen([prog, path])
            self.lbl_status.config(text=f"Envoyé vers {os.path.basename(prog)}.")
        except Exception as e:
            self.lbl_status.config(text=f"Erreur envoi : {e}")

    # ============================================================ TRADUCTION
    def _build_translation_tab(self):
        f = self.tab_trad

        row = ttk.Frame(f)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Sens :").pack(side="left")
        self.cb_dir = ttk.Combobox(
            row, state="readonly", width=16,
            values=["Anglais → Français", "Français → Anglais"])
        # FR→EN par défaut (mémorisé dans config.json)
        self.cb_dir.current(self.cfg.get("trad_direction", 1))
        self.cb_dir.bind("<<ComboboxSelected>>", self._save_direction)
        self.cb_dir.pack(side="left", padx=6)
        ttk.Button(row, text="Traduire",
                   command=self._do_translate).pack(side="left", padx=6)
        ttk.Button(row, text="⇄", width=3,
                   command=self._swap_text).pack(side="left", padx=3)

        paned = ttk.PanedWindow(f, orient="vertical")
        paned.pack(fill="both", expand=True, pady=6)

        top = ttk.Labelframe(paned, text="Texte source")
        paned.add(top, weight=1)
        self.txt_src = tk.Text(top, wrap="word", font=("Consolas", 11),
                                height=6, undo=True)
        self.txt_src.pack(fill="both", expand=True)

        bot = ttk.Labelframe(paned, text="Traduction")
        paned.add(bot, weight=1)
        self.txt_dst = tk.Text(bot, wrap="word",
                               font=("Consolas", 11), height=6,
                               bg="#f6f8fa")
        self.txt_dst.pack(fill="both", expand=True)

        row = ttk.Frame(f)
        row.pack(fill="x")
        ttk.Button(row, text="Copier la traduction",
                   command=lambda: (self.clipboard_clear(),
                                    self.clipboard_append(
                                        self.txt_dst.get("1.0", "end")
                                        .strip()))
                   ).pack(side="left", padx=3)
        ttk.Button(row, text="Effacer tout",
                   command=lambda: (self.txt_src.delete("1.0", "end"),
                                    self.txt_dst.delete("1.0", "end"))
                   ).pack(side="left", padx=3)

    def _save_direction(self, _e=None):
        self.cfg["trad_direction"] = self.cb_dir.current()
        save_config(self.cfg)

    def _swap_text(self):
        src = self.txt_src.get("1.0", "end").strip()
        dst = self.txt_dst.get("1.0", "end").strip()
        self.txt_src.delete("1.0", "end")
        self.txt_src.insert("1.0", dst)
        self.txt_dst.delete("1.0", "end")
        self.txt_dst.insert("1.0", src)
        self.cb_dir.current(1 - self.cb_dir.current())

    def _do_translate(self):
        text = self.txt_src.get("1.0", "end").strip()
        if not text:
            return
        direction = "en-fr" if self.cb_dir.current() == 0 else "fr-en"
        repo = MODELS["opus_enfr" if direction == "en-fr"
                      else "opus_fren"]["repo"]
        if not self.hub or not self.hub.is_downloaded(repo):
            messagebox.showwarning(
                "Modèle absent",
                "Téléchargez d'abord Opus-MT dans l'onglet "
                "« Modèles IA ».")
            return
        self.btn_trad_state = ttk.Label(self.tab_trad, text="Traduction en "
                                                            "cours...")
        self.btn_trad_state.pack(fill="x")

        def work():
            try:
                out = self.engines.translate(text, direction)
            except Exception as e:
                out = f"Erreur : {e}"
            def done():
                self.btn_trad_state.destroy()
                self.txt_dst.delete("1.0", "end")
                self.txt_dst.insert("1.0", out)
            self._ui(done)
        self._thread(work)

    # =========================================================== ADMIN TAB
    def _build_admin_tab(self):
        f = self.tab_admin

        # --- Périphérique audio d'entrée ---
        box = ttk.Labelframe(f, text="Périphérique d'entrée (microphone)")
        box.pack(fill="x", pady=6)
        row = ttk.Frame(box)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Label(row, text="Micro :").pack(side="left")
        self.cb_admin_device = ttk.Combobox(row, state="readonly", width=55)
        self.cb_admin_device.pack(side="left", padx=6, fill="x",
                                  expand=True)
        self.cb_admin_device.bind("<<ComboboxSelected>>",
                                   self._save_admin_device)
        ttk.Button(box, text="Actualiser la liste",
                   command=self.refresh_devices).pack(anchor="w", padx=8,
                                                      pady=(0, 6))

        # --- Programme cible ---
        box2 = ttk.Labelframe(f, text="Programme de destination de la dictée")
        box2.pack(fill="x", pady=6)
        row = ttk.Frame(box2)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Label(row, text="Programme :").pack(side="left")
        self.cb_target = ttk.Combobox(
            row, state="readonly", width=32,
            values=["Zone interne (dans l'application)", "Bloc-notes (notepad.exe)"])
        self.cb_target.pack(side="left", padx=6)
        ttk.Button(row, text="Parcourir...", width=12,
                   command=self._browse_target).pack(side="left", padx=4)
        ttk.Label(box2, text="V1 : le texte dicté est écrit dans un fichier "
                             "temporaire puis ouvert dans le programme choisi."
                             ).pack(anchor="w", padx=8, pady=(0, 6))

        # --- Raccourcis clavier ---
        box25 = ttk.Labelframe(f, text="Raccourcis clavier (globaux)")
        box25.pack(fill="x", pady=6)
        row = ttk.Frame(box25)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Label(row, text="Dicter (bascule) :").pack(side="left")
        self.var_hotkey = tk.StringVar(
            value=self.cfg.get("hotkey_dict") or "ctrl+alt+d")
        ent_hk = ttk.Entry(row, textvariable=self.var_hotkey, width=22)
        ent_hk.bind("<Return>", lambda e: self._apply_hotkey())
        ent_hk.pack(side="left", padx=6)
        ttk.Button(row, text="Appliquer", width=10,
                   command=self._apply_hotkey).pack(side="left", padx=4)
        self.lbl_hotkey = ttk.Label(box25, text="")
        self._muted_labels.append(self.lbl_hotkey)
        self.lbl_hotkey.pack(anchor="w", padx=8, pady=(0, 6))

        # restaure la config programme cible
        t = self.cfg.get("target_program", "interne")
        if t == "notepad":
            self.cb_target.current(1)
        elif t == "interne":
            self.cb_target.current(0)
        else:
            self.cb_target["values"] = list(self.cb_target["values"]) + [t]
            self.cb_target.set(t)

        # raccourci global au démarrage
        self._register_hotkey(self.cfg.get("hotkey_dict"))

    # --- admin callbacks ---------------------------------------------------
    def _apply_hotkey(self):
        """Sauvegarde et (ré)enregistre le raccourci global de dictée."""
        combo = (self.var_hotkey.get() or "").strip().lower()
        if not combo:
            self.lbl_hotkey.config(
                text="Raccourci vide — aucune touche globale active.")
            self.cfg["hotkey_dict"] = None
            save_config(self.cfg)
            self._unregister_hotkey()
            return
        self.cfg["hotkey_dict"] = combo
        save_config(self.cfg)
        self._register_hotkey(combo)

    def _register_hotkey(self, combo):
        self._unregister_hotkey()
        try:
            import keyboard
        except ImportError:
            self.lbl_hotkey.config(
                text=f"{combo} : bibliothèque 'keyboard' manquante "
                     f"(pip install keyboard).")
            return
        try:
            self._hotkey_handle = keyboard.add_hotkey(
                combo, self._ptt_toggle, suppress=False)
            self.lbl_hotkey.config(
                text=f"✔ {combo} : démarre/arrête la dictée, même si "
                     f"VoxNote n'est pas la fenêtre active.")
        except Exception as e:
            self.lbl_hotkey.config(text=f"✖ raccourci invalide : {e}")

    def _unregister_hotkey(self):
        h = getattr(self, "_hotkey_handle", None)
        if h is not None:
            try:
                import keyboard
                keyboard.remove_hotkey(h)
            except Exception:
                pass
            self._hotkey_handle = None

    def _browse_models_dir(self):
        d = filedialog.askdirectory(
            title="Choisir le dossier des modèles")
        if d:
            self.var_models_dir.set(d)
            self._apply_models_dir(d)

    def _apply_models_dir(self, d):
        """Sauvegarde le dossier des modèles et recharge le hub."""
        d = d.strip() or None
        if self.cfg.get("models_dir") == d:
            return
        self.cfg["models_dir"] = d
        save_config(self.cfg)
        try:
            self.hub = ModelHub(d)
        except Exception:
            self.hub = None
        # les modèles déjà chargés en RAM restent valides ; les prochains
        # chargements utiliseront le nouveau dossier.
        self._thread(self._check_all_models)

    def _save_admin_device(self, _e=None):
        k = self.cb_admin_device.current()
        if hasattr(self, "_device_map") and 0 <= k < len(self._device_map):
            self.cfg["input_device"] = self._device_map[k]
            save_config(self.cfg)

    def _browse_target(self):
        p = filedialog.askopenfilename(
            title="Choisir le programme (exe)",
            filetypes=[("Programme", "*.exe"), ("Tous les fichiers", "*.*")])
        if p:
            self.cfg["target_program"] = p
            save_config(self.cfg)
            vals = list(self.cb_target["values"])
            if p not in vals:
                vals.append(p)
            self.cb_target["values"] = vals
            self.cb_target.set(p)

    def _check_all_models(self):
        for key, m in MODELS.items():
            def work(k=key):
                ok = self.hub and self.hub.is_downloaded(m_repo(k))
                def done():
                    st = self.model_rows[k]["state"]
                    st.config(text="✔ installé" if ok else "— non installé",
                              foreground="#2d6a4f" if ok else "#999")
                self._ui(done)
            if self.hub:
                self._thread(work)

    def _download_model(self, key):
        repo = MODELS[key]["repo"]
        row = self.model_rows[key]
        row["state"].config(text="téléchargement...", foreground="#b5651d")
        row["btn"].config(state="disabled")
        self.lbl_hub.config(text="")

        def work():
            err = None
            try:
                self.hub.download(repo)
            except Exception as e:
                err = e
            def done():
                row["btn"].config(state="normal")
                if err:
                    row["state"].config(text=f"✖ erreur",
                                        foreground="#b00020")
                    self.lbl_hub.config(text=str(err)[:120])
                else:
                    row["state"].config(text="✔ installé (à jour)",
                                        foreground="#2d6a4f")
            self._ui(done)
        self._thread(work)

    def _update_all(self):
        if not self.hub:
            return
        self.btn_update_all.config(state="disabled")
        self.lbl_hub.config(text="Vérification des mises à jour...")
        repos = [(k, m["repo"]) for k, m in MODELS.items()]

        def work():
            msgs = []
            for k, repo in repos:
                try:
                    local = self.hub.local_version(repo)
                    remote = self.hub.remote_version(repo)
                    if local != remote:
                        self.hub.download(repo)
                        msgs.append(f"{MODELS[k]['label']} : mis à jour")
                    else:
                        msgs.append(f"{MODELS[k]['label']} : à jour")
                except Exception as e:
                    msgs.append(f"{MODELS[k]['label']} : erreur {e}")
            def done():
                self.btn_update_all.config(state="normal")
                self.lbl_hub.config(text=" · ".join(msgs)[:300])
                self._check_all_models()
            self._ui(done)
        self._thread(work)

    # ============================================================ MODÈLES IA
    def _build_models_tab(self):
        f = self.tab_models

        ttk.Label(f, text="Modèles IA locaux — dictée et traduction "
                          "fonctionnent entièrement sur votre machine."
                  ).pack(anchor="w", pady=(0, 6))

        # --- Emplacement des modèles ---
        box0 = ttk.Labelframe(f, text="Emplacement des modèles IA")
        box0.pack(fill="x", pady=6)
        row = ttk.Frame(box0)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Label(row, text="Dossier :").pack(side="left")
        self.var_models_dir = tk.StringVar(
            value=self.cfg.get("models_dir") or "")
        ent = ttk.Entry(row, textvariable=self.var_models_dir)
        ent.bind("<Return>", lambda e: self._apply_models_dir(
            self.var_models_dir.get()))
        ent.bind("<FocusOut>", lambda e: self._apply_models_dir(
            self.var_models_dir.get()))
        ent.pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(row, text="Parcourir...", width=12,
                   command=self._browse_models_dir).pack(side="left",
                                                         padx=4)
        ttk.Label(box0, text="Ex. D:\\modeles — laissez vide pour le cache "
                             "par défaut de Windows. Les modèles (≈1,5 Go) "
                             "seront téléchargés et chargés depuis ce "
                             "dossier.").pack(anchor="w", padx=8,
                                               pady=(0, 6))

        box = ttk.Labelframe(f, text="Modèles installés")
        box.pack(fill="both", expand=True)

        self.model_rows = {}
        for key, m in MODELS.items():
            r = ttk.Frame(box)
            r.pack(fill="x", padx=8, pady=4)
            lbl = ttk.Label(r, text=m["label"], width=38, anchor="w")
            lbl.pack(side="left")
            state = ttk.Label(r, text="vérification...")
            self._muted_labels.append(state)
            state.pack(side="left", padx=10)
            btn = ttk.Button(r, text="Télécharger / Mettre à jour",
                             command=lambda k=key: self._download_model(k))
            btn.pack(side="right")
            self.model_rows[key] = {"state": state, "btn": btn}

        r = ttk.Frame(box)
        r.pack(fill="x", padx=8, pady=(10, 4))
        self.btn_update_all = ttk.Button(
            r, text="🔄 Vérifier les mises à jour",
            command=self._update_all)
        self.btn_update_all.pack(side="left")
        # wraplength : le message d'état s'enroule au lieu d'être
        # tronqué au bord droit de la fenêtre
        self.lbl_hub = ttk.Label(r, text="",
                                 wraplength=640, justify="left")
        self._muted_labels.append(self.lbl_hub)
        self.lbl_hub.pack(side="left", padx=10, fill="x", expand=True)

        self._thread(self._check_all_models)

    # ============================================================ À PROPOS
    def _build_about_tab(self):
        import tkinter.font as tkfont
        f = self.tab_about

        # En-tête : logo à gauche (128 px), identité à droite — économe
        # en hauteur, le logo ne pousse plus le reste hors écran.
        header = ttk.Frame(f)
        header.pack(fill="x", pady=(6, 2))
        png = _resource("logo_256.png")
        if png:
            try:
                self._logo_img = tk.PhotoImage(file=png)
                self._logo_img = self._logo_img.subsample(2, 2)  # 128 px
                ttk.Label(header, image=self._logo_img).pack(
                    side="left", padx=(0, 14))
            except Exception:
                pass

        right = ttk.Frame(header)
        right.pack(side="left", fill="both", expand=True, pady=6)
        big = tkfont.Font(family="Segoe UI", size=16, weight="bold")
        ttk.Label(right, text="VoxNote", font=big).pack(anchor="w")
        ttk.Label(right, text=f"Version {APP_VERSION}").pack(anchor="w")
        self.lbl_update = ttk.Label(
            right, text="Recherche de mise à jour...")
        self.lbl_update.pack(anchor="w", pady=2)
        ttk.Button(right, text="Ouvrir la page GitHub",
                   command=self._open_github).pack(anchor="w")

        box = ttk.Labelframe(f, text="Licences")
        box.pack(fill="x", pady=10)
        for line in (
            "Code : MIT",
            "Cohere Transcribe 2 Nano (dictée) : Apache 2.0",
            "Opus-MT en-fr / fr-en (Helsinki-NLP) : CC BY 4.0",
        ):
            ttk.Label(box, text=line).pack(anchor="w", padx=10, pady=2)

        lbl_local = ttk.Label(
            f, text="Dictée et traduction 100 % locales — aucune donnée "
                    "ne quitte votre machine.")
        self._muted_labels.append(lbl_local)
        lbl_local.pack(pady=6)
        lbl_love = ttk.Label(
            f, text="Fabriqué avec amour par David Albertini "
                    "et Vibe (Mistral) 🎄")
        self._muted_labels.append(lbl_love)
        lbl_love.pack(pady=(0, 4))

    def _open_github(self):
        import webbrowser
        webbrowser.open(GITHUB_URL)

    def _check_update(self):
        """Compare APP_VERSION à la dernière release GitHub (dans un
        thread, jamais bloquant). Propose la page de téléchargement."""
        import json as _json
        import urllib.request
        try:
            req = urllib.request.Request(
                RELEASES_API,
                headers={"User-Agent": f"VoxNote/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=5) as r:
                info = _json.loads(r.read().decode("utf-8"))
            latest = (info.get("tag_name") or "").lstrip("v")
            cur = APP_VERSION.lstrip("v")
            def newer(a, b):
                pa = [int(x) for x in a.split(".") if x.isdigit()]
                pb = [int(x) for x in b.split(".") if x.isdigit()]
                return pa > pb
            update = bool(latest) and newer(latest, cur)
        except Exception:
            update = None

        def done():
            if update is None:
                self.lbl_update.config(
                    text="Vérification de mise à jour indisponible (hors "
                         "ligne ?)", foreground="#999")
            elif update:
                self.lbl_update.config(
                    text=f"🆕 Version {latest} disponible !",
                    foreground="#b5651d")
                if messagebox.askyesno(
                        "Mise à jour",
                        f"Une nouvelle version de VoxNote est disponible "
                        f"(v{latest}).\n\nOuvrir la page de téléchargement ?"):
                    self._open_github()
            else:
                self.lbl_update.config(text="✔ VoxNote est à jour",
                                       foreground="#2d6a4f")
        self._ui(done)

    # ------------------------------------------------------------------ fin
    def _on_close(self):
        """La croix ne quit pas : VoxNote se réduit dans la zone de
        notification (systray), à côté de l'horloge, et continue de
        fonctionner (raccourci global actif). Quitter via le menu du
        systray. Si pystray/PIL sont absents : comportement normal."""
        save_config(self.cfg)
        if self.cfg.get("minimize_to_tray", True) and self._setup_tray():
            self.withdraw()
        else:
            self.destroy()

    def _setup_tray(self):
        """Crée l'icône de notification (une seule fois). Retourne True
        si le systray est disponible."""
        if getattr(self, "_tray_icon", None) is not None:
            return True
        try:
            import pystray
            from PIL import Image
        except ImportError:
            return False
        png = _resource("logo_256.png") or _resource("logo.ico")
        if not png:
            return False
        try:
            img = Image.open(png)
        except Exception:
            return False
        menu = pystray.Menu(
            pystray.MenuItem("Ouvrir VoxNote", self._tray_open,
                             default=True),
            pystray.MenuItem("Dicter (bascule)", self._tray_dictate),
            pystray.MenuItem("Quitter", self._tray_quit),
        )
        self._tray_icon = pystray.Icon(
            "VoxNote", img, "VoxNote — dictée & traduction", menu)
        # run_detached : boucle du tray dans son propre thread, sans
        # bloquer mainloop() de Tkinter.
        self._tray_icon.run_detached()
        return True

    # les callbacks pystray s'exécutent dans son thread : on repasse
    # par la file d'événements Tk.
    def _tray_open(self, _icon=None, _item=None):
        self._ui(self.deiconify)

    def _tray_dictate(self, _icon=None, _item=None):
        self._ui(self._ptt_toggle)

    def _tray_quit(self, _icon=None, _item=None):
        def quit_now():
            ic = getattr(self, "_tray_icon", None)
            if ic is not None:
                try:
                    ic.stop()
                except Exception:
                    pass
            self.destroy()
        self._ui(quit_now)

    def destroy(self):
        ic = getattr(self, "_tray_icon", None)
        if ic is not None:
            try:
                ic.stop()
            except Exception:
                pass
            self._tray_icon = None
        super().destroy()


def m_repo(key):
    return MODELS[key]["repo"]


if __name__ == "__main__":
    app = App()
    app.mainloop()
