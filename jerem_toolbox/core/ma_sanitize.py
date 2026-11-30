# -*- coding: utf-8 -*-
"""
Nettoyage de fichiers Maya ASCII (.ma) de shaders - sans import Maya (testable).

Un .ma exporte depuis une scene de prod transporte bien plus que le shader :
    - des dizaines de "requires" vers des plugins d'autres studios (erreurs a l'ouverture)
    - des blocs "select -ne :defaultColorMgtGlobals / :defaultResolution /
      :defaultRenderGlobals / :initialShadingGroup..." qui, a l'IMPORT, ecrasent
      les reglages de la scene courante (OCIO, resolution, AOVs...)
    - des centaines de "dataStructure", des lightLinker, des noeuds internes
    - des namespaces de prod (env_01:entrepot_09:Glass_SH)
    - des chemins de textures absolus de studio

sanitize_ma() ne garde que les noeuds et leurs connexions. Option anonymize :
les chemins de textures sont reduits au nom de fichier (partage, depot public).
"""
import re

KEEP_PLUGINS = ("mtoa", "lookdevKit", "matrixNodes", "fbxmaya")
DROP_NODE_TYPES = ("lightLinker", "script", "nodeGraphEditorInfo",
                   "hyperShadePrimaryNodeEditorSavedTabsInfo", "renderLayerManager",
                   "renderLayer", "displayLayerManager", "displayLayer", "sequenceManager",
                   "shapeEditorManager", "poseInterpolatorManager", "objectSet")
PATH_ATTRS = (".ftn", ".fileTextureName", ".filename", ".fn", ".imageName")
DROP_FILEINFO = ("osv", "UUID", "license")
NS_RE = re.compile(r'"((?:[A-Za-z_]\w*:)+)([A-Za-z_]\w*)')


def _blocks(text):
    """Decoupe le .ma en blocs : une ligne de premier niveau + ses lignes indentees."""
    blocks, cur = [], []
    for line in text.splitlines():
        if line[:1] in ("\t", " ") and cur:
            cur.append(line)
        else:
            if cur:
                blocks.append(cur)
            cur = [line]
    if cur:
        blocks.append(cur)
    return blocks


def _strip_ns(line):
    """'"env_01:entrepot_09:Glass_SH.out"' -> '"Glass_SH.out"' (pas les ':defaultX')."""
    return NS_RE.sub(lambda m: '"' + m.group(2), line)


def _basename(path):
    return path.replace("\\", "/").rstrip("/").split("/")[-1]


def sanitize_ma(text, anonymize_paths=False, strip_namespaces=True):
    """Retourne (texte_propre, rapport_dict)."""
    rep = {"requires_removed": 0, "blocks_removed": 0, "datastructures": 0,
           "textures": [], "namespaces": set(), "nodes": 0}
    out = []
    dropped_nodes = set()
    for block in _blocks(text):
        head = block[0]
        stripped = head.strip()
        word = stripped.split(" ", 1)[0] if stripped else ""

        if word == "requires":
            whole = " ".join(block)
            if stripped.startswith('requires maya ') or any(
                    ('"%s"' % p) in whole for p in KEEP_PLUGINS):
                out.extend(block)
            else:
                rep["requires_removed"] += 1
            continue
        if word == "fileInfo":
            if any('"%s"' % k in head for k in DROP_FILEINFO):
                continue
            out.extend(block)
            continue
        if word == "dataStructure":
            rep["datastructures"] += 1
            continue
        if word == "select":                     # select -ne :defaultXxx + setAttr
            rep["blocks_removed"] += 1
            continue
        if word == "createNode":
            m = re.match(r'createNode\s+(\w+)(?:\s+-s)?\s+-n\s+"([^"]+)"', stripped)
            if m and m.group(1) in DROP_NODE_TYPES:
                dropped_nodes.add(m.group(2))
                rep["blocks_removed"] += 1
                continue
            rep["nodes"] += 1
            new_block = []
            for line in block:
                if re.search(r'setAttr -s \d+ "\.dsm"', line):
                    continue                      # membres d'un SG : pas exportes
                if anonymize_paths and any(('"%s"' % a) in line for a in PATH_ATTRS):
                    def repl(mm):
                        val = mm.group(1)
                        if "/" in val or "\\" in val:
                            rep["textures"].append(_basename(val))
                            return '-type "string" "%s"' % _basename(val)
                        return mm.group(0)
                    line = re.sub(r'-type "string" "([^"]*)"', repl, line)
                elif any(('"%s"' % a) in line for a in PATH_ATTRS):
                    for p in re.findall(r'-type "string" "([^"]*)"', line):
                        rep["textures"].append(_basename(p))
                new_block.append(line)
            block = new_block
        if word == "connectAttr":
            whole = " ".join(block)
            if '":internal_' in whole or any('"%s.' % n in whole for n in dropped_nodes):
                rep["blocks_removed"] += 1
                continue
        if word == "relationship":
            names = re.findall(r'"([^"]+)"', head)
            if len(names) >= 3 and names[2].startswith(":"):
                continue                          # liens des noeuds par defaut
        if strip_namespaces and word in ("createNode", "connectAttr", "relationship",
                                         "rename", "setAttr", "parent"):
            for m in NS_RE.finditer(" ".join(block)):
                rep["namespaces"].add(m.group(1).rstrip(":"))
            block = [_strip_ns(line) for line in block]
        out.extend(block)
    rep["namespaces"] = sorted(rep["namespaces"])
    rep["textures"] = sorted(set(rep["textures"]))
    text_out = "\n".join(out).rstrip("\n") + "\n"
    if "// End of" not in text_out[-200:]:
        text_out += "// End of file\n"
    return text_out, rep


def summarize(rep):
    return (u"%d noeud(s), %d requires de plugins étrangers retirés, %d blocs de scène "
            u"retirés (réglages globaux, lightLinker...), %d dataStructure retirées%s"
            % (rep["nodes"], rep["requires_removed"], rep["blocks_removed"],
               rep["datastructures"],
               (u", namespaces retirés : " + ", ".join(rep["namespaces"])) if rep["namespaces"] else ""))
