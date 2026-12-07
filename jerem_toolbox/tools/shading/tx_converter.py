# -----------------------------------------------------------------------------
# Jerem Toolbox | TX Converter
# Categorie : shading    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : BMS TX Converter v1.0 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#tx-converter
# -----------------------------------------------------------------------------
"""
=============================================================================
TX Converter   v1.0   (Maya 2022 / MtoA)
=============================================================================

Convertit toutes les textures d'un dossier en .tx pour Arnold, a cote des
sources, avec le nom et la conversion de couleur qu'Arnold attend pour les
reprendre automatiquement ("Use Existing .tx Textures").

Les file nodes de la scene restent sur les .jpg / .png : Arnold charge le
.tx au rendu. Rien n'est modifie dans la scene, sauf si tu coches
"Activer Use Existing .tx" (reglage de rendu Arnold).

TROIS MOTEURS DE NOMMAGE, CHOISIS AUTOMATIQUEMENT
  ARNOLD     Arnold 7.2+ (MtoA 5.3+), session active. Le nom du .tx et les
             options de maketx sont demandes a Arnold lui-meme
             (AiTextureGetTxFileName, AiTextureAutoTxFlags) : resultat
             identique a l'Auto-TX. Un .tx a jour est reconnu par
             AiTextureTxFileNeedsUpdate.
  MOTIF      Arnold 7.2+ sans acces a l'API. Nom selon la convention
             documentee :  texture_<espace>_<rendu>.jpg.tx
                           texture_raw.jpg.tx      (donnees)
  CLASSIQUE  Arnold plus ancien : texture.tx, sans conversion de couleur.

  Le moteur retenu est affiche dans la fenetre. La conversion elle-meme
  passe toujours par le maketx livre avec MtoA, plusieurs a la fois.

COLORSPACE DE CHAQUE TEXTURE
  1. celui des file / aiImage de la scene qui l'utilisent (une texture
     utilisee avec deux espaces donne deux .tx)
  2. sinon deduit du nom : color / basecolor / albedo / diffuse /
     emissive -> sRGB texture, tout le reste -> Raw
  Le bouton de chaque ligne bascule sRGB <-> Raw. Les noms reels sont lus
  dans la config OCIO active, comme dans le shader builder 1.5.

CODE COULEUR
  vert  = pas de .tx            jaune = .tx perime
  bleu  = .tx a jour (decoche)  rouge = echec a la derniere conversion

USAGE
  Script Editor > onglet Python > coller > executer. Choisir le dossier.
  Annuler pendant la conversion arrete les jobs et supprime les .tx
  incomplets.
=============================================================================
"""

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from functools import partial

import maya.cmds as cmds

VERSION = "1.0"

# =========================================================================
# OPTIONS
# =========================================================================

# Chemin de maketx. "" = recherche automatique dans l'installation MtoA
MAKETX_PATH = ""

# Descendre dans les sous-dossiers
RECURSIVE = True

# Extensions converties
TEXTURE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".exr",
                      ".tga", ".hdr", ".bmp", ".psd")

# Moteur : "AUTO", "ARNOLD", "MOTIF" ou "CLASSIQUE"
ENGINE = "AUTO"

# Conversions simultanees. 0 = automatique (la moitie des coeurs, max 8)
JOBS = 0

# Options maketx des moteurs MOTIF et CLASSIQUE
BASE_FLAGS = ["-u", "--unpremult", "--oiio"]
# Texture convertie en couleur : sortie en half pour eviter le banding
CONVERTED_FLAGS = ["-d", "half"]

# Reprendre le colorspace des file nodes de la scene quand il existe
USE_SCENE_COLORSPACE = True

# Types lus sur le dernier token du nom, traites en sRGB texture
SRGB_TOKENS = ("color", "colour", "basecolor", "basecolour", "albedo",
               "diffuse", "diff", "base", "emission", "emissive", "emit")

# Tokens de fin ignores avant lecture du type
STRIP_TOKENS = ("1k", "2k", "4k", "8k", "16k", "udim")

# Colorspaces. "" = detection dans la config OCIO active
COLORSPACE_SRGB = ""
COLORSPACE_RAW = ""
SRGB_PREFERRED = ("sRGB - Texture", "Utility - sRGB - Texture",
                  "Input - Generic - sRGB - Texture", "srgb_tx",
                  "sRGB Texture", "sRGB")
RAW_PREFERRED = ("Raw", "Utility - Raw", "raw", "Non-Color", "Data")
SRGB_EXCLUDE = ("linear", "lin_", "scene", "acescg", "aces2065", "ap0",
                "ap1", "p3", "2020", "xyz", "display", "log", "gamma")

# Activer "Use Existing .tx Textures" dans les reglages Arnold
ENABLE_USE_EXISTING_TX = True

SHOW_EMPTY_FOLDERS = False
OPTION_VAR_DIR = "bmsTxConverterDir"
WINDOW = "BMS_TX_CONVERTER"

COLOR_NEW = (0.24, 0.40, 0.26)
COLOR_STALE = (0.46, 0.42, 0.20)
COLOR_FRESH = (0.22, 0.32, 0.46)
COLOR_FAIL = (0.50, 0.26, 0.24)
COLOR_BAR = (0.22, 0.22, 0.22)
COLOR_GO = (0.28, 0.50, 0.31)

# =========================================================================

STATE = {
    "dir": "",
    "rows": [],        # dicts
    "controls": {},    # id -> controles
    "ui": {},
    "failed": {},      # tx -> message
    "engine": None,
}

SEP_RE = re.compile(r"[\s\-\.]+")
UDIM_RE = re.compile(r"^1\d{3}$")
UDIM_TOKEN_RE = re.compile(r"<udim>|<uvtile>|u<u>_v<v>|<f>|#+", re.I)


def log(msg):
    print("  " + msg)


# =========================================================================
# COLORSPACES (config OCIO active)
# =========================================================================

def available_spaces():
    try:
        return list(cmds.colorManagementPrefs(query=True,
                                              inputSpaceNames=True) or [])
    except Exception:
        return []


def _pick(forced, preferred, spaces):
    for want in ([forced] if forced else []) + list(preferred):
        for s in spaces:
            if s.lower() == want.lower():
                return s
    return ""


def find_srgb(spaces):
    hit = _pick(COLORSPACE_SRGB, SRGB_PREFERRED, spaces)
    if hit:
        return hit
    for need_tex in (True, False):
        cands = [s for s in spaces if "srgb" in s.lower()
                 and not [b for b in SRGB_EXCLUDE if b in s.lower()]
                 and (not need_tex or "texture" in s.lower())]
        if cands:
            return sorted(cands, key=lambda s: (len(s), s))[0]
    return COLORSPACE_SRGB or ""


def find_raw(spaces):
    hit = _pick(COLORSPACE_RAW, RAW_PREFERRED, spaces)
    if hit:
        return hit
    cands = [s for s in spaces
             if re.search(r"(^|[^a-z])raw([^a-z]|$)", s.lower())]
    if cands:
        return sorted(cands, key=lambda s: (len(s), s))[0]
    return COLORSPACE_RAW or ""


def color_settings():
    """(active, config, espace de rendu, sRGB, Raw)."""
    def q(**kw):
        try:
            return cmds.colorManagementPrefs(query=True, **kw)
        except Exception:
            return None
    enabled = bool(q(cmEnabled=True))
    config = ""
    if q(configFileEnabled=True):
        config = expand_path(q(configFilePath=True) or "")
    render = q(renderingSpaceName=True) or ""
    spaces = available_spaces()
    return enabled, config, render, find_srgb(spaces), find_raw(spaces)


def expand_path(path):
    if not path:
        return ""
    if "<MAYA_RESOURCES>" in path:
        res = ""
        try:
            res = cmds.internalVar(mayaInstallDir=True) or ""
            res = os.path.join(res, "resources")
        except Exception:
            loc = os.environ.get("MAYA_LOCATION", "")
            res = os.path.join(loc, "resources") if loc else ""
        path = path.replace("<MAYA_RESOURCES>", res)
    return os.path.normpath(os.path.expandvars(path))


def is_raw_space(name, raw_name):
    low = (name or "").lower()
    return bool(name) and (name == raw_name or low in ("raw", "utility - raw")
                           or "non-color" in low)


# =========================================================================
# MAKETX ET ARNOLD
# =========================================================================

def find_maketx():
    exe = "maketx.exe" if os.name == "nt" else "maketx"
    cands = []
    if MAKETX_PATH:
        cands.append(MAKETX_PATH)
    try:
        plug = cmds.pluginInfo("mtoa", query=True, path=True) or ""
        if plug:
            root = os.path.dirname(os.path.dirname(plug))
            cands.append(os.path.join(root, "bin", exe))
    except Exception:
        pass
    for var in ("MTOA_PATH", "MAYA_MTOA_PATH", "ARNOLD_PATH"):
        if os.environ.get(var):
            cands.append(os.path.join(os.environ[var], "bin", exe))
    try:
        import mtoa
        root = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(mtoa.__file__))))
        cands.append(os.path.join(root, "bin", exe))
    except Exception:
        pass
    found = shutil.which(exe) if hasattr(shutil, "which") else None
    if found:
        cands.append(found)
    for c in cands:
        if c and os.path.isfile(c):
            return os.path.normpath(c)
    return ""


def arnold_version():
    try:
        import arnold
        parts = arnold.AiGetVersion()
        nums = []
        for p in parts[:3]:
            p = p.decode() if isinstance(p, bytes) else str(p)
            nums.append(int(re.sub(r"\D", "", p) or 0))
        return tuple(nums)
    except Exception:
        pass
    try:
        import arnold
        text = arnold.AiGetVersionString()
        text = text.decode() if isinstance(text, bytes) else str(text)
        return tuple(int(x) for x in re.findall(r"\d+", text)[:3])
    except Exception:
        return ()


def _text(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    for attr in ("c_str", "value"):
        fn = getattr(value, attr, None)
        if callable(fn):
            try:
                return _text(fn())
            except Exception:
                pass
    return str(value)


class Engine(object):
    """Nom du .tx, options maketx et test de fraicheur."""

    def __init__(self):
        self.mode = "CLASSIQUE"
        self.reason = ""
        self.ai = None
        self.universe = None
        self.cm_enabled, self.config, self.render, self.srgb, self.raw = \
            color_settings()
        self.version = arnold_version()
        self.open()

    # -- ouverture ---------------------------------------------------------
    def open(self):
        want = ENGINE.upper()
        recent = bool(self.version) and self.version >= (7, 2, 0)
        if want in ("AUTO", "ARNOLD"):
            if self._open_api():
                self.mode = "ARNOLD"
                return
            if want == "ARNOLD":
                print("ATTENTION : moteur ARNOLD indisponible (%s)"
                      % self.reason)
        if want == "MOTIF" or (want in ("AUTO", "ARNOLD") and recent):
            self.mode = "MOTIF"
            return
        self.mode = "CLASSIQUE"
        if want == "AUTO" and not self.version:
            self.reason = self.reason or "version d'Arnold inconnue"

    def _open_api(self):
        if not self.cm_enabled or not self.config:
            self.reason = "gestion des couleurs OCIO inactive"
            return False
        try:
            import arnold as ai
        except Exception:
            self.reason = "module arnold introuvable (MtoA charge ?)"
            return False
        needed = ("AiTextureGetTxFileName", "AiTextureAutoTxFlags",
                  "AiUniverse", "AiUniverseDestroy", "AiNode",
                  "AiNodeSetStr", "AiNodeSetPtr", "AiUniverseGetOptions")
        missing = [n for n in needed if not hasattr(ai, n)]
        if missing:
            self.reason = "API absente : " + ", ".join(missing[:3])
            return False
        active = getattr(ai, "AiArnoldIsActive", None)
        try:
            if active is None or not active():
                # on ne demarre jamais Arnold nous-memes : MtoA le gere
                self.reason = "session Arnold inactive"
                return False
        except Exception:
            self.reason = "session Arnold illisible"
            return False
        try:
            self.ai = ai
            self.mode = "ARNOLD"
            probe = os.path.join(tempfile.gettempdir(), "bms_probe.jpg")
            name = self.tx_name(probe, self.srgb)
            if not name.lower().endswith(".tx"):
                raise RuntimeError("nom inattendu : %r" % name)
            return True
        except Exception as err:
            self.reason = "API Arnold : %s" % err
            self.close()
            self.ai = None
            self.mode = "CLASSIQUE"
            return False
        finally:
            self.close()

    def _ensure(self):
        """Univers Arnold ouvert a la demande, avec la config de Maya."""
        if self.universe is not None:
            return True
        if self.ai is None:
            return False
        ai = self.ai
        self.universe = ai.AiUniverse()
        cm = ai.AiNode(self.universe, "color_manager_ocio",
                       "bmsTxColorManager")
        ai.AiNodeSetStr(cm, "config", self.config)
        ai.AiNodeSetStr(cm, "color_space_linear", self.render)
        ai.AiNodeSetPtr(ai.AiUniverseGetOptions(self.universe),
                        "color_manager", cm)
        return True

    def close(self):
        """Ferme l'univers (le moteur reste utilisable, il le rouvrira)."""
        if self.ai is not None and self.universe is not None:
            try:
                self.ai.AiUniverseDestroy(self.universe)
            except Exception:
                pass
        self.universe = None

    # -- noms et options ---------------------------------------------------
    def label(self):
        txt = self.mode
        if self.version:
            txt += "  (Arnold %s)" % ".".join(str(v) for v in self.version)
        if self.reason and self.mode != "ARNOLD":
            txt += "  - " + self.reason
        if self.mode == "MOTIF" and not self.config:
            txt += "  - config OCIO non lue : aucune conversion de couleur"
        return txt

    def converts(self, space):
        return bool(self.cm_enabled and self.config and space and self.render
                    and not is_raw_space(space, self.raw)
                    and space != self.render)

    def tx_name(self, src, space):
        folder, base = os.path.split(src)
        stem, ext = os.path.splitext(base)
        if self.mode == "ARNOLD" and self._ensure():
            name = _text(self.ai.AiTextureGetTxFileName(
                src, space or "", self.render, self.universe))
            if name and not os.path.isabs(name):
                name = os.path.join(folder, name)
            return os.path.normpath(name) if name else ""
        if self.mode == "MOTIF":
            if not self.cm_enabled or is_raw_space(space, self.raw) \
                    or not space:
                tag = "_raw"
            else:
                tag = "_%s_%s" % (space, self.render)
            return os.path.join(folder, stem + tag + ext + ".tx")
        return os.path.join(folder, stem + ".tx")

    def flags_text(self, src, space):
        """Options maketx, sous forme de texte (telles qu'Arnold les donne)."""
        if self.mode == "ARNOLD" and self._ensure():
            return _text(self.ai.AiTextureAutoTxFlags(src, space or "",
                                                      self.universe))
        if self.mode == "MOTIF" and self.converts(space):
            out = list(BASE_FLAGS) + list(CONVERTED_FLAGS)
            out += ["--colorconfig", self.config]
            return join_flags(out + ["--colorconvert", space, self.render])
        return join_flags(BASE_FLAGS)

    def needs_update(self, src, tx, flags_text):
        if not os.path.isfile(tx):
            return True
        fn = getattr(self.ai, "AiTextureTxFileNeedsUpdate", None) \
            if self.mode == "ARNOLD" else None
        if fn is not None:
            try:
                return bool(fn(src, tx, flags_text))
            except Exception:
                pass
        try:
            return os.path.getmtime(tx) < os.path.getmtime(src)
        except Exception:
            return True


def split_flags(text):
    """Decoupe une ligne d'options en gardant les chemins entre guillemets."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        parts = shlex.split(text, posix=False)
    except ValueError:
        parts = text.split()
    out = []
    for p in parts:
        if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'":
            p = p[1:-1]
        out.append(p)
    return out


def strip_output(args):
    """Retire un eventuel -o <fichier> : la sortie est imposee par nous."""
    out = []
    skip = False
    for a in args:
        if skip:
            skip = False
            continue
        if a in ("-o", "--output"):
            skip = True
            continue
        out.append(a)
    return out


def join_flags(args):
    return " ".join('"%s"' % a if " " in a else a for a in args)


# =========================================================================
# SCAN
# =========================================================================

def tokens_of(name):
    return [t for t in SEP_RE.sub("_", name).split("_") if t]


def guess_token(path):
    """'srgb' ou 'raw' d'apres le nom du fichier."""
    stem = os.path.splitext(os.path.basename(path))[0]
    toks = [t.lower() for t in tokens_of(stem)]
    while len(toks) > 1 and (toks[-1] in STRIP_TOKENS
                             or UDIM_RE.match(toks[-1])):
        toks.pop()
    for t in reversed(toks[-3:]):
        if t in SRGB_TOKENS:
            return "srgb"
        if re.match(r"^(\d{1,4}|v\d{1,3}|[a-z])$", t):
            continue
        break
    return "raw"


def norm(path):
    return os.path.normcase(os.path.normpath(path))


def scene_spaces():
    """{chemin normalise ou motif: {colorspace}} depuis file et aiImage."""
    exact = {}
    patterns = []
    for ntype, attr in (("file", "fileTextureName"), ("aiImage", "filename")):
        try:
            nodes = cmds.ls(type=ntype) or []
        except Exception:
            nodes = []
        for n in nodes:
            try:
                path = cmds.getAttr(n + "." + attr) or ""
                space = cmds.getAttr(n + ".colorSpace") or ""
            except Exception:
                continue
            if not path or not space:
                continue
            path = expand_path(path)
            if UDIM_TOKEN_RE.search(path):
                rx = re.escape(norm(path))
                rx = re.sub(r"(?i)<udim>|<uvtile>|<f>", r"\\d+", rx)
                rx = rx.replace(re.escape("#"), r"\d")
                patterns.append((re.compile("^" + rx + "$"), space))
            else:
                exact.setdefault(norm(path), set()).add(space)
    return exact, patterns


def spaces_for(path, exact, patterns):
    key = norm(path)
    found = set(exact.get(key, set()))
    for rx, space in patterns:
        if rx.match(key):
            found.add(space)
    return sorted(found)


def collect_files(root):
    out = []
    if RECURSIVE:
        for cur, dirs, names in os.walk(root):
            dirs.sort()
            for n in sorted(names):
                if n.lower().endswith(TEXTURE_EXTENSIONS):
                    out.append(os.path.join(cur, n))
    else:
        for n in sorted(os.listdir(root)):
            p = os.path.join(root, n)
            if os.path.isfile(p) and n.lower().endswith(TEXTURE_EXTENSIONS):
                out.append(p)
    return out


def describe(row, engine):
    row["tx"] = engine.tx_name(row["src"], row["space"])
    row["flags_text"] = engine.flags_text(row["src"], row["space"])
    row["flags"] = strip_output(split_flags(row["flags_text"]))
    row["exists"] = bool(row["tx"]) and os.path.isfile(row["tx"])
    if not row["tx"]:
        row["state"] = "fail"
        row["note"] = "nom de .tx introuvable"
    elif STATE["failed"].get(norm(row["tx"])):
        row["state"] = "fail"
        row["note"] = STATE["failed"][norm(row["tx"])]
    elif not row["exists"]:
        row["state"] = "new"
        row["note"] = ""
    elif engine.needs_update(row["src"], row["tx"], row["flags_text"]):
        row["state"] = "stale"
        row["note"] = "perime"
    else:
        row["state"] = "fresh"
        row["note"] = ""
    return row


def scan(root, engine, keep=None):
    """Lignes (source, colorspace). keep = choix precedents a conserver."""
    keep = keep or {}
    exact, patterns = scene_spaces() if USE_SCENE_COLORSPACE else ({}, [])
    rows = []
    for path in collect_files(root):
        used = spaces_for(path, exact, patterns)
        if used:
            pairs = [(s, "scene") for s in used]
        else:
            prev = keep.get(norm(path))
            token = prev or guess_token(path)
            space = engine.srgb if token == "srgb" else engine.raw
            pairs = [(space, "manuel" if prev else "nom")]
        for space, origin in pairs:
            row = {
                "id": "%s|%s" % (norm(path), space),
                "src": path,
                "rel": os.path.relpath(path, root),
                "space": space,
                "origin": origin,
            }
            rows.append(describe(row, engine))
    return rows


# =========================================================================
# CONVERSION
# =========================================================================

def job_count():
    if JOBS > 0:
        return JOBS
    cpu = os.cpu_count() or 4
    return max(1, min(8, cpu // 2))


def popen_kwargs(maketx):
    kw = {"cwd": os.path.dirname(maketx) or None}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
    return kw


def build_command(maketx, row, threads, engine):
    cmd = [maketx] + list(row["flags"])
    if "--threads" not in cmd and "-t" not in cmd:
        cmd += ["--threads", str(threads)]
    cmd += ["-o", row["tx"], row["src"]]
    return cmd


def convert(rows, engine, maketx):
    """Convertit les lignes. Retourne (ok, echecs, annule)."""
    if not rows:
        return 0, 0, False
    jobs = job_count()
    threads = max(1, (os.cpu_count() or 4) // jobs)
    env = dict(os.environ)
    if engine.config:
        env["OCIO"] = engine.config

    print("\n" + "=" * 70)
    print("CONVERSION TX  -  %d fichier(s), %d a la fois, moteur %s"
          % (len(rows), jobs, engine.mode))
    print("maketx : " + maketx)
    print("=" * 70)

    queue = list(rows)
    running = []    # (proc, row, logfile, start)
    ok = fail = done = 0
    cancelled = False
    cmds.progressWindow(title="Conversion TX", progress=0, max=len(rows),
                        status="Demarrage...", isInterruptable=True)
    try:
        while queue or running:
            if cmds.progressWindow(query=True, isCancelled=True):
                cancelled = True
                break
            while queue and len(running) < jobs:
                row = queue.pop(0)
                out_dir = os.path.dirname(row["tx"])
                if out_dir and not os.path.isdir(out_dir):
                    os.makedirs(out_dir)
                handle = tempfile.TemporaryFile()
                cmd = build_command(maketx, row, threads, engine)
                try:
                    proc = subprocess.Popen(cmd, stdout=handle,
                                            stderr=subprocess.STDOUT,
                                            env=env, **popen_kwargs(maketx))
                except Exception as err:
                    handle.close()
                    fail += 1
                    done += 1
                    STATE["failed"][norm(row["tx"])] = str(err)
                    print("ECHEC %s -> %s" % (row["rel"], err))
                    continue
                running.append((proc, row, handle, time.time()))

            still = []
            for proc, row, handle, start in running:
                code = proc.poll()
                if code is None:
                    still.append((proc, row, handle, start))
                    continue
                done += 1
                handle.seek(0)
                output = handle.read().decode("utf-8", "replace").strip()
                handle.close()
                if code == 0 and os.path.isfile(row["tx"]):
                    ok += 1
                    STATE["failed"].pop(norm(row["tx"]), None)
                    print("OK    %-50s %5.1fs  %s" % (
                        row["rel"][:50], time.time() - start,
                        os.path.basename(row["tx"])))
                else:
                    fail += 1
                    last = output.splitlines()[-1] if output else \
                        "code %s" % code
                    STATE["failed"][norm(row["tx"])] = last
                    print("ECHEC %s -> %s" % (row["rel"], last))
            running = still
            cmds.progressWindow(edit=True, progress=done,
                                status="%d / %d   (%d en cours)"
                                % (done, len(rows), len(running)))
            time.sleep(0.05)
    finally:
        if cancelled:
            for proc, row, handle, start in running:
                try:
                    proc.kill()
                    proc.wait()
                except Exception:
                    pass
                handle.close()
                try:
                    if os.path.isfile(row["tx"]):
                        os.remove(row["tx"])
                except Exception:
                    pass
            print(">>> Annule : %d job(s) interrompu(s), .tx incomplets "
                  "supprimes." % len(running))
        cmds.progressWindow(endProgress=True)

    print("-" * 70)
    print("%d converti(s), %d echec(s)%s"
          % (ok, fail, ", annule" if cancelled else ""))
    print("=" * 70)
    return ok, fail, cancelled


def enable_use_existing_tx():
    node = "defaultArnoldRenderOptions"
    if not cmds.objExists(node):
        print("defaultArnoldRenderOptions absent : ouvre une fois les "
              "Render Settings Arnold, puis relance.")
        return False
    try:
        if cmds.attributeQuery("use_existing_tiled_textures", node=node,
                               exists=True):
            cmds.setAttr(node + ".use_existing_tiled_textures", 1)
            print("Arnold : Use Existing .tx Textures active.")
            return True
    except Exception as err:
        print("Use Existing .tx : %s" % err)
    return False


# =========================================================================
# DOSSIER
# =========================================================================

def remembered_dir():
    try:
        if cmds.optionVar(exists=OPTION_VAR_DIR):
            path = cmds.optionVar(query=OPTION_VAR_DIR)
            if path and os.path.isdir(path):
                return path
    except Exception:
        pass
    return ""


def ask_dir():
    kwargs = {"fileMode": 3, "dialogStyle": 2, "okCaption": "Choisir",
              "caption": "Dossier de textures a convertir en .tx"}
    start = remembered_dir()
    if start:
        kwargs["startingDirectory"] = start
    res = cmds.fileDialog2(**kwargs)
    if not res:
        return ""
    path = os.path.normpath(res[0])
    try:
        cmds.optionVar(stringValue=(OPTION_VAR_DIR, path))
    except Exception:
        pass
    return path


# =========================================================================
# INTERFACE
# =========================================================================

def state_color(state):
    return {"new": COLOR_NEW, "stale": COLOR_STALE, "fresh": COLOR_FRESH,
            "fail": COLOR_FAIL}.get(state, COLOR_BAR)


def state_word(state):
    return {"new": "a creer", "stale": "perime", "fresh": "a jour",
            "fail": "echec"}.get(state, "?")


def is_checked(row):
    c = STATE["controls"].get(row["id"])
    if c and cmds.checkBox(c["go"], query=True, exists=True):
        return bool(cmds.checkBox(c["go"], query=True, value=True))
    return row["state"] != "fresh"


def space_short(row, engine):
    if is_raw_space(row["space"], engine.raw):
        return "Raw"
    return row["space"] or "?"


def ui_status(*_):
    rows = STATE["rows"]
    counts = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    checked = len([r for r in rows if is_checked(r) and r.get("visible", 1)])
    txt = ("%d fichier(s) : %d a creer, %d perime(s), %d a jour, %d echec(s)"
           "   |   %d coche(s)" % (len(rows), counts.get("new", 0),
                                   counts.get("stale", 0),
                                   counts.get("fresh", 0),
                                   counts.get("fail", 0), checked))
    label = STATE["ui"].get("status")
    if label:
        cmds.text(label, edit=True, label=txt)
    btn = STATE["ui"].get("go")
    if btn:
        cmds.button(btn, edit=True, enable=bool(checked),
                    label="CONVERTIR %d FICHIER(S)" % checked)


def ui_filter(*_):
    txt = (cmds.textField(STATE["ui"]["filter"], query=True, text=True)
           or "").strip().lower().split()
    todo = cmds.checkBox(STATE["ui"]["todo"], query=True, value=True)
    for r in STATE["rows"]:
        c = STATE["controls"].get(r["id"])
        if not c:
            continue
        vis = not (todo and r["state"] == "fresh")
        hay = (r["rel"] + " " + r["space"] + " " + r["state"]).lower()
        if vis and txt:
            vis = all(t in hay for t in txt)
        r["visible"] = vis
        cmds.control(c["row"], edit=True, visible=vis)
    ui_status()


def ui_set(mode, *_):
    for r in STATE["rows"]:
        c = STATE["controls"].get(r["id"])
        if not c or not r.get("visible", True):
            continue
        cur = cmds.checkBox(c["go"], query=True, value=True)
        val = {"all": True, "none": False,
               "todo": r["state"] != "fresh"}.get(mode, not cur)
        cmds.checkBox(c["go"], edit=True, value=val)
    ui_status()


def ui_toggle_space(row_id, *_):
    engine = STATE["engine"]
    row = next((r for r in STATE["rows"] if r["id"] == row_id), None)
    c = STATE["controls"].get(row_id)
    if not row or not c:
        return
    to_raw = not is_raw_space(row["space"], engine.raw)
    row["space"] = engine.raw if to_raw else engine.srgb
    row["origin"] = "manuel"
    try:
        describe(row, engine)
    finally:
        engine.close()
    cmds.button(c["space"], edit=True, label=space_short(row, engine))
    cmds.text(c["info"], edit=True, label=row_info(row))
    for ctl in (c["name"], c["info"]):
        cmds.text(ctl, edit=True, backgroundColor=state_color(row["state"]))
    cmds.checkBox(c["go"], edit=True, value=True)
    ui_status()


def row_info(row):
    bits = [state_word(row["state"]), "(%s)" % row["origin"],
            os.path.basename(row["tx"]) if row["tx"] else "-"]
    if row.get("note") and row["state"] == "fail":
        bits.append("! " + row["note"][:60])
    return "   ".join(bits)


def ui_run(*_):
    engine = STATE["engine"]
    maketx = STATE.get("maketx")
    if not maketx:
        cmds.confirmDialog(title="maketx introuvable",
                           message="maketx n'a pas ete trouve dans "
                                   "l'installation MtoA.\nRenseigne "
                                   "MAKETX_PATH en haut du script.",
                           button=["OK"])
        return
    todo = [r for r in STATE["rows"]
            if r.get("visible", True) and is_checked(r)]
    if not todo:
        return
    convert(todo, engine, maketx)
    if cmds.checkBox(STATE["ui"]["use_tx"], query=True, value=True):
        enable_use_existing_tx()
    refresh()


def refresh(*_):
    keep = {}
    for r in STATE["rows"]:
        if r["origin"] == "manuel":
            keep[norm(r["src"])] = ("raw" if is_raw_space(
                r["space"], STATE["engine"].raw) else "srgb")
    build_window(STATE["dir"], keep)


def ui_change_dir(*_):
    path = ask_dir()
    if path:
        STATE["dir"] = path
        STATE["failed"] = {}
        build_window(path)


def ui_close(*_):
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    if STATE.get("engine"):
        STATE["engine"].close()


def build_window(root, keep=None):
    if STATE.get("engine"):
        STATE["engine"].close()
    engine = Engine()
    STATE["engine"] = engine
    STATE["maketx"] = find_maketx()
    try:
        rows = scan(root, engine, keep) if root and os.path.isdir(root) \
            else []
    finally:
        engine.close()
    STATE["rows"] = rows
    STATE["controls"] = {}

    print("Dossier  : %s" % root)
    print("Moteur   : %s" % engine.label())
    print("Rendu    : %s   |   sRGB : %s   |   Raw : %s" % (
        engine.render or "-", engine.srgb or "INTROUVABLE",
        engine.raw or "INTROUVABLE"))
    print("maketx   : %s" % (STATE["maketx"] or "INTROUVABLE"))
    print("%d fichier(s) a traiter" % len(rows))

    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title="TX Converter %s" % VERSION,
                widthHeight=(980, 660), sizeable=True)
    form = cmds.formLayout()

    head = cmds.columnLayout(adjustableColumn=True, rowSpacing=3,
                             backgroundColor=COLOR_BAR)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnWidth2=(800, 150),
                   columnAttach2=("left", "both"), columnOffset2=(6, 4))
    cmds.text(label="Dossier : " + (root or "-"), align="left",
              font="boldLabelFont")
    cmds.button(label="Changer de dossier", command=ui_change_dir)
    cmds.setParent("..")
    cmds.text(label="  Moteur : " + engine.label(), align="left",
              backgroundColor=(COLOR_FRESH if engine.mode == "ARNOLD"
                               else COLOR_STALE))
    cmds.text(label="  Rendu : %s     sRGB : %s     Raw : %s     maketx : %s"
              % (engine.render or "-", engine.srgb or "INTROUVABLE",
                 engine.raw or "INTROUVABLE",
                 STATE["maketx"] or "INTROUVABLE"), align="left")
    cmds.setParent("..")

    bar = cmds.rowLayout(numberOfColumns=4, adjustableColumn=4,
                         columnWidth4=(60, 280, 150, 300),
                         columnAttach4=("both",) * 4,
                         columnOffset4=(0, 4, 10, 10))
    cmds.text(label="Filtre :")
    STATE["ui"]["filter"] = cmds.textField(textChangedCommand=ui_filter)
    STATE["ui"]["todo"] = cmds.checkBox(label="a faire seuls", value=True,
                                        changeCommand=ui_filter)
    STATE["ui"]["status"] = cmds.text(label="", align="left")
    cmds.setParent("..")

    scroll = cmds.scrollLayout(childResizable=True)
    col = cmds.columnLayout(adjustableColumn=True, rowSpacing=1)
    if not rows:
        cmds.text(label="   Aucune texture dans ce dossier.", align="left",
                  height=30)
    for r in rows:
        r["visible"] = True
        row = cmds.rowLayout(numberOfColumns=4, adjustableColumn=4,
                             columnWidth4=(26, 380, 150, 380), height=22,
                             columnAttach4=("both", "both", "both", "both"),
                             columnOffset4=(0, 2, 2, 2), parent=col)
        go = cmds.checkBox(label="", value=r["state"] != "fresh",
                           changeCommand=ui_status)
        name = cmds.text(label=" " + r["rel"], align="left",
                         backgroundColor=state_color(r["state"]),
                         annotation=r["src"])
        space = cmds.button(label=space_short(r, engine), height=20,
                            annotation="Colorspace (%s). Clic : bascule "
                                       "sRGB / Raw" % r["space"],
                            command=partial(ui_toggle_space, r["id"]))
        info = cmds.text(label=row_info(r), align="left",
                         backgroundColor=state_color(r["state"]),
                         annotation=(r["tx"] or "") + "\n" +
                         r["flags_text"])
        cmds.setParent(col)
        STATE["controls"][r["id"]] = {"go": go, "row": row, "name": name,
                                      "space": space, "info": info}
    cmds.setParent(form)

    foot = cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
    cmds.rowLayout(numberOfColumns=5,
                   columnWidth5=(100, 100, 110, 100, 300),
                   columnAttach5=("both",) * 5, columnOffset5=(0, 4, 4, 4, 12))
    cmds.button(label="Tout", command=partial(ui_set, "all"))
    cmds.button(label="Rien", command=partial(ui_set, "none"))
    cmds.button(label="A faire", command=partial(ui_set, "todo"))
    cmds.button(label="Inverser", command=partial(ui_set, "invert"))
    STATE["ui"]["use_tx"] = cmds.checkBox(
        label="Activer 'Use Existing .tx' dans Arnold",
        value=ENABLE_USE_EXISTING_TX)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=3, adjustableColumn=1,
                   columnWidth3=(600, 150, 150),
                   columnAttach3=("both", "both", "both"),
                   columnOffset3=(0, 6, 6))
    STATE["ui"]["go"] = cmds.button(label="CONVERTIR", height=34,
                                    backgroundColor=COLOR_GO,
                                    command=ui_run)
    cmds.button(label="Rafraichir", height=34, command=refresh)
    cmds.button(label="Fermer", height=34, command=ui_close)
    cmds.setParent("..")
    cmds.text(label="vert = a creer   |   jaune = perime   |   bleu = a jour"
                    "   |   rouge = echec (detail au survol et dans le "
                    "Script Editor)", align="left")
    cmds.setParent("..")

    cmds.formLayout(
        form, edit=True,
        attachForm=[(head, "top", 6), (head, "left", 6), (head, "right", 6),
                    (bar, "left", 6), (bar, "right", 6),
                    (scroll, "left", 6), (scroll, "right", 6),
                    (foot, "left", 6), (foot, "right", 6),
                    (foot, "bottom", 6)],
        attachControl=[(bar, "top", 6, head), (scroll, "top", 4, bar),
                       (scroll, "bottom", 6, foot)])
    ui_filter()
    cmds.showWindow(WINDOW)


# =========================================================================
# POINT D'ENTREE
# =========================================================================

def main():
    print("\n" + "=" * 70)
    print("TX Converter %s" % VERSION)
    print("=" * 70)
    root = ask_dir()
    if not root:
        print("Annule : aucun dossier.")
        return
    STATE["dir"] = root
    STATE["failed"] = {}
    build_window(root)


def launch_cmds():
    """Ancienne fenêtre Maya (avant v0.16)."""
    return main()


def scene_textures_dir():
    """Pas de dossier retenu : propose le sourceimages du projet Maya (s'il existe), au lieu d'une liste vide."""
    try:
        root = cmds.workspace(query=True, rootDirectory=True) or ""
        sub = cmds.workspace(fileRuleEntry="sourceImages") or "sourceimages"
        path = os.path.normpath(os.path.join(root, sub))
        return path if os.path.isdir(path) else ""
    except Exception:
        return ""


def counts_text(rows, checked):
    """Résumé des lignes (pur, testé hors Maya)."""
    c = {}
    for r in rows:
        c[r["state"]] = c.get(r["state"], 0) + 1
    return (u"%d fichier(s) : %d à créer · %d périmé(s) · %d à jour · %d échec(s)   |   %d coché(s)"
            % (len(rows), c.get("new", 0), c.get("stale", 0), c.get("fresh", 0), c.get("fail", 0), checked))


def launch():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16), même moteur (scan / convert).
    L'ancienne fenêtre reste : launch_cmds()."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    STATE_TXT = {"new": u"à créer", "stale": u"périmé", "fresh": u"à jour", "fail": u"échec"}
    STATE_COL = {"new": "#7FD08A", "stale": "#E3C25A", "fresh": "#8FB8E8", "fail": "#EB8A92"}

    class TxConverter(ToolDialog):
        TOOL_ID = "tx_converter"
        DEFAULT_SIZE = (900, 640)

        def build(self, lay):
            self.dir_label = label(u"", "h2", wrap=False)
            lay.addLayout(row(self.dir_label, None,
                              button(u"Choisir le dossier...", self._change_dir, kind="primary")))
            self.engine_label = label(u"", "faint")
            lay.addWidget(self.engine_label)
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer (nom, colorspace, état)...")
            self.filter.textChanged.connect(lambda *_: self._apply_filter())
            self.todo_only = QtWidgets.QCheckBox(u"À faire seulement")
            self.todo_only.setChecked(True)
            self.todo_only.toggled.connect(lambda *_: self._apply_filter())
            lay.addLayout(row(self.filter, self.todo_only))
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderLabels([u"Texture", u"Colorspace", u"État", u".tx"])
            self.tree.setRootIsDecorated(False)
            self.tree.setUniformRowHeights(True)
            self.tree.header().setStretchLastSection(True)
            self.tree.setColumnWidth(0, 360)
            self.tree.setColumnWidth(1, 120)
            self.tree.setColumnWidth(2, 80)
            self.tree.itemChanged.connect(lambda *_: self._status())
            self.tree.itemDoubleClicked.connect(self._toggle_space)
            lay.addWidget(self.tree, 1)
            self.summary = label(u"", "faint")
            lay.addLayout(row(button(u"Tout", lambda: self._set("all"), kind="flat"),
                              button(u"Rien", lambda: self._set("none"), kind="flat"),
                              button(u"À faire", lambda: self._set("todo"), kind="flat"),
                              None, self.summary))
            lay.addWidget(label(u"Double-clic sur une ligne : bascule sRGB / Raw.  Vert = à créer · jaune = périmé "
                                u"· bleu = à jour · rouge = échec (détail au survol).", "faint"))
            self.go = big_button(u"CONVERTIR", self._run, tip=u"Lance maketx sur les lignes cochées et visibles "
                                                              u"(plusieurs à la fois). Annulable.")
            lay.addWidget(self.go)
            self.use_tx = self.add_option(u"Activer « Use Existing .tx » dans Arnold après conversion",
                                          ENABLE_USE_EXISTING_TX)
            self.add_more(u"Rafraîchir", self._refresh, separator=True)
            self.items = {}
            STATE["dir"] = remembered_dir() or scene_textures_dir()
            STATE["failed"] = {}
            self._build(STATE["dir"])

        # -- données ---------------------------------------------------------------
        def _build(self, root, keep=None):
            if STATE.get("engine"):
                STATE["engine"].close()
            engine = Engine()
            STATE["engine"] = engine
            STATE["maketx"] = find_maketx()
            self.loading(0, 1, u"Lecture du dossier...")
            try:
                rows = scan(root, engine, keep) if root and os.path.isdir(root) else []
            finally:
                engine.close()
                self.loading(1, 1)
            STATE["rows"] = rows
            self.dir_label.setText(root or u"Aucun dossier choisi")
            self.engine_label.setText(u"Moteur : %s   ·   sRGB : %s   ·   Raw : %s   ·   maketx : %s" % (
                engine.label(), engine.srgb or u"INTROUVABLE", engine.raw or u"INTROUVABLE",
                u"trouvé" if STATE["maketx"] else u"INTROUVABLE"))
            self.tree.blockSignals(True)
            self.tree.clear()
            self.items = {}
            for r in rows:
                it = QtWidgets.QTreeWidgetItem()
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(0, QtCore.Qt.Checked if r["state"] != "fresh" else QtCore.Qt.Unchecked)
                it.setData(0, QtCore.Qt.UserRole, r["id"])
                self._paint(it, r)
                self.tree.addTopLevelItem(it)
                self.items[r["id"]] = it
            self.tree.blockSignals(False)
            self._apply_filter()

        def _paint(self, it, r):
            engine = STATE["engine"]
            it.setText(0, r["rel"])
            it.setToolTip(0, r["src"])
            it.setText(1, space_short(r, engine))
            it.setToolTip(1, u"%s (%s). Double-clic : bascule sRGB / Raw." % (r["space"], r["origin"]))
            it.setText(2, STATE_TXT.get(r["state"], "?"))
            it.setForeground(2, QtGui.QBrush(QtGui.QColor(STATE_COL.get(r["state"], "#BDBDBD"))))
            it.setText(3, os.path.basename(r["tx"]) if r["tx"] else u"-")
            it.setToolTip(3, (r["tx"] or "") + "\n" + r.get("flags_text", "") +
                          ("\n! " + r["note"] if r.get("note") else ""))

        def _rows_visible_checked(self):
            out = []
            for r in STATE["rows"]:
                it = self.items.get(r["id"])
                if it is not None and not it.isHidden() and it.checkState(0) == QtCore.Qt.Checked:
                    out.append(r)
            return out

        def _status(self):
            n = len(self._rows_visible_checked())
            self.summary.setText(counts_text(STATE["rows"], n))
            self.go.setText(u"CONVERTIR %d FICHIER(S)" % n if n else u"CONVERTIR")
            self.go.setEnabled(bool(n))

        def _apply_filter(self):
            words = self.filter.text().strip().lower().split()
            for r in STATE["rows"]:
                it = self.items.get(r["id"])
                vis = not (self.todo_only.isChecked() and r["state"] == "fresh")
                hay = (r["rel"] + " " + r["space"] + " " + STATE_TXT.get(r["state"], "")).lower()
                if vis and words:
                    vis = all(w in hay for w in words)
                it.setHidden(not vis)
            self._status()

        def _set(self, mode):
            self.tree.blockSignals(True)
            for r in STATE["rows"]:
                it = self.items[r["id"]]
                if it.isHidden():
                    continue
                val = {"all": True, "none": False}.get(mode, r["state"] != "fresh")
                it.setCheckState(0, QtCore.Qt.Checked if val else QtCore.Qt.Unchecked)
            self.tree.blockSignals(False)
            self._status()

        def _toggle_space(self, it, _col=0):
            engine = STATE["engine"]
            rid = it.data(0, QtCore.Qt.UserRole)
            r = next((x for x in STATE["rows"] if x["id"] == rid), None)
            if r is None:
                return
            r["space"] = engine.srgb if is_raw_space(r["space"], engine.raw) else engine.raw
            r["origin"] = "manuel"
            try:
                describe(r, engine)
            finally:
                engine.close()
            self.tree.blockSignals(True)
            self._paint(it, r)
            it.setCheckState(0, QtCore.Qt.Checked)
            self.tree.blockSignals(False)
            self._status()

        # -- actions -----------------------------------------------------------------
        def _change_dir(self):
            path = ask_dir()
            if path:
                STATE["dir"] = path
                STATE["failed"] = {}
                self._build(path)

        def _refresh(self):
            keep = {}
            for r in STATE["rows"]:
                if r["origin"] == "manuel":
                    keep[norm(r["src"])] = "raw" if is_raw_space(r["space"], STATE["engine"].raw) else "srgb"
            self._build(STATE["dir"], keep)

        def _run(self):
            if not STATE.get("maketx"):
                self.status(u"maketx introuvable dans l'installation MtoA : renseigne MAKETX_PATH (voir ?).",
                            "error")
                return
            todo = self._rows_visible_checked()
            if not todo:
                return
            ok, fail, cancelled = convert(todo, STATE["engine"], STATE["maketx"])
            if self.use_tx.isChecked() and ok:
                enable_use_existing_tx()
            self._refresh()
            self.status(u"%d converti(s), %d échec(s)%s." % (ok, fail, u", annulé" if cancelled else u""),
                        "error" if fail else "ok")

        def closeEvent(self, e):
            if STATE.get("engine"):
                STATE["engine"].close()
            super(TxConverter, self).closeEvent(e)

    return TxConverter.launch()
