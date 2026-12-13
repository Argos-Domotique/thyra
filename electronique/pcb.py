"""Écrit les circuits imprimés KiCad (``.kicad_pcb``) et leur projet depuis
``commandee.py`` (cartes montées par le fabricant) et ``nue.py`` (à souder).

Les empreintes viennent de ``empreintes.pretty`` ; les pistes de puissance, de
la source du circuit ; les autres, de ``<dossier>/<nom>.pistes.json``, que le routeur
a écrites une fois (``router.py``) et que cette génération relit. Les plans de
cuivre ne sont pas remplis dans le fichier : KiCad les remplit avant chaque
contrôle et chaque export (``fabrication.py``). Dans KiCad, touche B.

Deux générations donnent le même fichier, octet pour octet.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from commandee import Circuit, Piece, Piste, Traversee
from kicad import Feuillet, Sym, _uuid, ecrire

ICI = Path(__file__).resolve().parent
EMPREINTES = ICI / "empreintes.pretty"
def dossier(circuit: Circuit) -> Path:
    return ICI / circuit.dossier


VERSION = 20260206  # format des circuits de KiCad 10
X0, Y0 = 50.0, 50.0  # le coin haut gauche de la carte sur la feuille de KiCad
EPAISSEUR = 1.6

# Ce que le fabricant sait faire en deux couches sans supplément, avec de la marge.
ISOLEMENT = 0.2
PISTE_FINE = 0.25
PISTE_MIN = 0.2
TRAVERSEE = (0.6, 0.3)
BORD = 0.3

# Largeur des pistes que trace le routeur, par réseau (mm) ; PISTE_FINE sinon.
# Celles qui portent du courant sont tracées dans commandee.py.
LARGEURS = {
    "principale": {"GND": 0.4, "+5V": 0.6, "+3V3": 0.4, "+3V3_PERIPH": 0.4},
    # Le courant de purge d’une cellule, ≈ 0,65 A.
    "reserve": {r: 0.6 for r in ("V_RESERVE", "GND", *(f"RESERVE_{k}" for k in range(1, 6)),
                                 *(f"DRAIN_{k}" for k in range(1, 7)))},
    # Le circuit nu : toutes ses pistes viennent du routeur, celles de puissance aussi.
    "nue-principale": {"+12V_BORNIER": 2.2, "+12V_FUSIBLE": 2.2, "+12V": 2.2, "0V_BORNIER": 2.2,
                       "V_CHARGE": 1.0, "V_RESERVE": 1.2, "V_MOTEUR": 1.0, "GND": 0.8, "+5V": 0.6,
                       "+3V3": 0.4, "+3V3_PERIPH": 0.4},
    "nue-reserve": {},
}


# --- Lecture des empreintes ---------------------------------------------------------

_JETON = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')


def lire(texte: str) -> list:
    """Une S-expression en listes imbriquées ; un mot nu est un ``Sym``."""
    pile: list[list] = [[]]
    for chaine, parenthese, mot in _JETON.findall(texte):
        if parenthese == "(":
            pile.append([])
        elif parenthese == ")":
            fini = pile.pop()
            pile[-1].append(fini)
        elif mot:
            pile[-1].append(Sym(mot))
        else:
            pile[-1].append(chaine.replace('\\"', '"').replace("\\\\", "\\"))
    return pile[0][0]


@lru_cache(maxsize=None)
def _texte_empreinte(nom: str) -> str:
    return (EMPREINTES / f"{nom}.kicad_mod").read_text("utf-8")


def empreinte(nom: str) -> list:
    return lire(_texte_empreinte(nom))


def enfant(expr: list, cle: str) -> list | None:
    return next((e for e in expr if isinstance(e, list) and e[0] == cle), None)


def pastilles(nom: str) -> list[tuple[str, float, float, float, float, float | None]]:
    """(numéro, x, y, largeur, hauteur, perçage), repère de l’empreinte, y vers le haut."""
    sortie = []
    for e in empreinte(nom):
        if isinstance(e, list) and e[0] == "pad":
            ou, taille, percage = enfant(e, "at"), enfant(e, "size"), enfant(e, "drill")
            sortie.append((str(e[1]), float(ou[1]), -float(ou[2]), float(taille[1]), float(taille[2]),
                           float(percage[-1]) if percage else None))
    return sortie


def _tourner(x: float, y: float, degres: float) -> tuple[float, float]:
    a = math.radians(degres)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def place(p: Piece, x: float, y: float) -> tuple[float, float]:
    """Un point de l’empreinte (y vers le haut), dans le repère de la carte."""
    dx, dy = _tourner(x, -y if p.dessous else y, p.angle)
    return round(p.x + dx, 4), round(p.y + dy, 4)


@dataclass(frozen=True)
class Pastille:
    """Une pastille de cuivre à sa place sur la carte : centre et demi-côtés."""
    reference: str
    numero: str
    reseau: str | None
    x: float
    y: float
    dx: float
    dy: float
    faces: frozenset

    @property
    def cle(self) -> tuple[str, str]:
        return self.reference, self.numero


@lru_cache(maxsize=None)
def pastilles_posees(circuit: Circuit) -> tuple[Pastille, ...]:
    sortie = []
    for p in circuit.sur_carte:
        for e in empreinte(p.empreinte):
            if not isinstance(e, list) or e[0] != "pad":
                continue
            couches = [str(c) for c in enfant(e, "layers")[1:]]
            traverse = any(c in ("*.Cu", "F&B.Cu") for c in couches)
            faces = {"F.Cu", "B.Cu"} if traverse else {c for c in couches if c in _FACES_CUIVRE}
            if not faces:
                continue
            if p.dessous:
                faces = {_autre_face(c) for c in faces}
            ou, taille = enfant(e, "at"), enfant(e, "size")
            a = math.radians((float(ou[3]) if len(ou) > 3 else 0) + p.angle)
            l, h = float(taille[1]) / 2, float(taille[2]) / 2
            x, y = place(p, float(ou[1]), -float(ou[2]))
            sortie.append(Pastille(p.reference, str(e[1]), p.reseau(str(e[1])), x, y,
                                   round(abs(l * math.cos(a)) + abs(h * math.sin(a)), 6),
                                   round(abs(l * math.sin(a)) + abs(h * math.cos(a)), 6), frozenset(faces)))
    return tuple(sortie)


def emprise(p: Piece) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) : la place réservée à la pièce (« courtyard »)."""
    points = []
    for e in empreinte(p.empreinte):
        couche = enfant(e, "layer") if isinstance(e, list) else None
        if couche is None or not str(couche[1]).endswith(".CrtYd"):
            continue
        if e[0] == "fp_circle":
            c, b = enfant(e, "center"), enfant(e, "end")
            cx, cy = float(c[1]), float(c[2])
            rayon = math.dist((cx, cy), (float(b[1]), float(b[2])))
            points += [(cx - rayon, cy - rayon), (cx + rayon, cy + rayon)]
            continue
        bouts = enfant(e, "pts")[1:] if e[0] == "fp_poly" else [enfant(e, n) for n in ("start", "mid", "end")]
        points += [(float(b[1]), float(b[2])) for b in bouts if b]
    ou = [place(p, x, -y) for x, y in points]
    xs, ys = [x for x, _ in ou], [y for _, y in ou]
    return min(xs), max(xs), min(ys), max(ys)


def centre(p: Piece) -> tuple[float, float]:
    """Le milieu des pastilles : c’est lui que la machine de pose vise."""
    ou = [place(p, x, y) for numero, x, y, *_ in pastilles(p.empreinte) if numero]
    xs, ys = [x for x, _ in ou], [y for _, y in ou]
    return round((min(xs) + max(xs)) / 2, 4), round((min(ys) + max(ys)) / 2, 4)


def broche_en(circuit: Circuit, reference: str, numero: str) -> tuple[float, float]:
    """Où est la première pastille de ce numéro, dans le repère de la carte."""
    p = circuit.piece(reference)
    return next(place(p, x, y) for n, x, y, *_ in pastilles(p.empreinte) if n == numero)


# --- Le schéma de chaque circuit --------------------------------------------------------

def feuillet(circuit: Circuit) -> Feuillet:
    return Feuillet(circuit.nom, circuit.titre, tuple(p.composant for p in circuit.pieces), circuit.blocs,
                    ("Notes", *circuit.notes, *(f"{p.reference} ({p.composant.valeur}) : {p.composant.note}."
                                                for p in circuit.sur_carte if p.composant.note)),
                    {p.reference: p.empreinte for p in circuit.sur_carte},
                    (f"Généré par electronique/generer.py depuis electronique/{circuit.dossier}.py : ne pas éditer à la main.",
                     "Carte jamais commandée ni essayée (version essai-porte)."),
                    cle=circuit.nom)


# --- Le circuit imprimé --------------------------------------------------------------------

def _xy(circuit: Circuit, x: float, y: float) -> tuple[float, float]:
    return round(X0 + x, 4), round(Y0 + circuit.hauteur - y, 4)


def _nom_reseau(reseau: str) -> str:
    """Une étiquette de la feuille racine : KiCad la préfixe de « / »."""
    return f"/{reseau}"


def _reseau_pastille(p: Piece, numero: str) -> str | None:
    broche = next((b for b in p.composant.broches if b.numero == numero), None)
    if broche is None:
        return None
    if broche.reseau is None:
        return f"unconnected-({p.reference}-{broche.nom}-Pad{numero})"
    return _nom_reseau(broche.reseau)


_FACES = {"F.": "B.", "B.": "F."}
_FACES_CUIVRE = ("F.Cu", "B.Cu")


def _autre_face(couche: str) -> str:
    return _FACES.get(couche[:2], couche[:2]) + couche[2:]


def _retourner(expr: list) -> list:
    """Un élément d’empreinte passé sous la carte : couches échangées, y opposé."""
    tete = expr[0]
    if tete in ("layer", "layers"):
        return [tete, *(_autre_face(str(c)) if not isinstance(c, Sym) else c for c in expr[1:])]
    if tete in ("start", "mid", "end", "center", "xy"):
        return [tete, expr[1], Sym(_oppose(expr[2]))]
    if tete == "at":
        return [tete, expr[1], Sym(_oppose(expr[2])), *(Sym(_oppose(a)) for a in expr[3:])]
    if tete == "effects":
        return [*expr, [Sym("justify"), Sym("mirror")]]
    if tete == "model":
        return expr
    return [_retourner(e) if isinstance(e, list) else e for e in expr]


def _oppose(nombre) -> str:
    x = -float(nombre)
    return f"{x + 0:g}" if x else "0"


def _angle(expr: list, angle: float) -> list:
    """L’angle d’une pastille ou d’un texte s’écrit dans le repère de la carte."""
    sortie = []
    for e in expr:
        if isinstance(e, list) and e[0] == "at":
            total = (float(e[3]) if len(e) > 3 else 0) + angle
            e = [e[0], e[1], e[2], total % 360]
        sortie.append(e)
    return sortie


def _poser(circuit: Circuit, p: Piece, f: Feuillet) -> list:
    """L’empreinte d’une pièce, à sa place, ses pastilles sur leurs réseaux."""
    source = empreinte(p.empreinte)
    x, y = _xy(circuit, p.x, p.y)
    sortie = [Sym("footprint"), f"thyra:{p.empreinte}", [Sym("layer"), "B.Cu" if p.dessous else "F.Cu"],
              [Sym("uuid"), f.uuid("empreinte", p.reference)], [Sym("at"), x, y, p.angle % 360]]
    suite = []
    for e in source[2:]:
        if not isinstance(e, list) or e[0] in ("version", "generator", "generator_version", "layer"):
            continue
        e = [s for s in e if not (isinstance(s, list) and s[0] == "uuid")]
        if p.dessous:
            e = _retourner(e)
        if e[0] in ("pad", "fp_text", "property"):
            e = _angle(e, p.angle)
        if e[0] == "property" and e[1] in ("Reference", "Value"):
            e = [e[0], e[1], p.reference if e[1] == "Reference" else p.composant.valeur, *e[3:]]
            if e[1] == "Reference" and not p.nom_visible:
                e.insert(5, [Sym("hide"), Sym("yes")])
        if e[0] == "pad":
            nom = _reseau_pastille(p, str(e[1]))
            if nom:
                e = [*e, [Sym("net"), nom]]
        suite.append(e)
    if not any(e[0] == "property" and e[1] == "Description" for e in suite):
        suite.insert(0, [Sym("property"), "Description", "", [Sym("at"), 0, 0, p.angle % 360],
                         [Sym("layer"), "B.Fab" if p.dessous else "F.Fab"], [Sym("hide"), Sym("yes")],
                         [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]],
                          *([[Sym("justify"), Sym("mirror")]] if p.dessous else [])]])
    suite = [[e[0], e[1], p.composant.role, *e[3:]] if e[0] == "property" and e[1] == "Description" else e
             for e in suite]
    # KiCad veut le lien vers le symbole après les propriétés, avant les dessins.
    rang = next(i for i, e in enumerate(suite) if e[0] == "attr")
    lien = [[Sym("path"), f"/{f.uuid('symbole', p.reference)}"], [Sym("sheetname"), "/"],
            [Sym("sheetfile"), f"{circuit.nom}.kicad_sch"]]
    return sortie + suite[:rang] + lien + suite[rang:]


def _trou_de_vis(circuit: Circuit, i: int, x: float, y: float, f: Feuillet) -> list:
    source = empreinte("MountingHole_3.2mm_M3")
    kx, ky = _xy(circuit, x, y)
    sortie = [Sym("footprint"), "thyra:MountingHole_3.2mm_M3", [Sym("layer"), "F.Cu"],
              [Sym("uuid"), f.uuid("vis", str(i))], [Sym("at"), kx, ky]]
    for e in source[2:]:
        if e[0] in ("version", "generator", "generator_version", "layer"):
            continue
        if e[0] == "property" and e[1] == "Reference":
            e = [e[0], e[1], f"H{i}", *e[3:5], [Sym("hide"), Sym("yes")], *e[5:]]
        if e[0] == "attr":
            e = [*e, Sym("board_only")]
        sortie.append(e)
    return sortie


def _pistes(circuit: Circuit, f: Feuillet, pistes, traversees) -> list:
    sortie = []
    for i, p in enumerate(pistes):
        for j, (a, b) in enumerate(zip(p.points, p.points[1:])):
            sortie.append([Sym("segment"), [Sym("start"), *_xy(circuit, *a)], [Sym("end"), *_xy(circuit, *b)],
                           [Sym("width"), p.largeur], [Sym("layer"), p.couche], [Sym("net"), _nom_reseau(p.reseau)],
                           [Sym("uuid"), f.uuid("piste", str(i), str(j))]])
    for i, t in enumerate(traversees):
        sortie.append([Sym("via"), [Sym("at"), *_xy(circuit, t.x, t.y)], [Sym("size"), t.diametre],
                       [Sym("drill"), t.percage], [Sym("layers"), "F.Cu", "B.Cu"], [Sym("net"), _nom_reseau(t.reseau)],
                       [Sym("uuid"), f.uuid("traversee", str(i))]])
    return sortie


def _zone(circuit: Circuit, f: Feuillet, contour, couches, cle: str, reseau: str = "", priorite: int = 0) -> list:
    z = [Sym("zone")]
    if reseau:
        z.append([Sym("net"), _nom_reseau(reseau)])
    z += [[Sym("layers"), *couches], [Sym("uuid"), f.uuid("plan", cle)], [Sym("hatch"), Sym("edge"), 0.5]]
    if priorite:
        z.append([Sym("priority"), priorite])
    if reseau:
        z += [[Sym("connect_pads"), [Sym("clearance"), ISOLEMENT + 0.05]], [Sym("min_thickness"), 0.25],
              [Sym("fill"), Sym("yes"), [Sym("thermal_gap"), 0.3], [Sym("thermal_bridge_width"), 0.5]]]
    else:
        z += [[Sym("connect_pads"), [Sym("clearance"), 0]], [Sym("min_thickness"), 0.25],
              [Sym("keepout"), [Sym("tracks"), Sym("not_allowed")], [Sym("vias"), Sym("not_allowed")],
               [Sym("pads"), Sym("allowed")], [Sym("copperpour"), Sym("not_allowed")],
               [Sym("footprints"), Sym("allowed")]],
              [Sym("fill"), [Sym("thermal_gap"), 0.3], [Sym("thermal_bridge_width"), 0.5]]]
    z.append([Sym("polygon"), [Sym("pts"), *([Sym("xy"), *_xy(circuit, *pt)] for pt in contour)]])
    return z


_COUCHES = ((0, "F.Cu", "signal", ""), (2, "B.Cu", "signal", ""), (9, "F.Adhes", "user", "F.Adhesive"),
            (11, "B.Adhes", "user", "B.Adhesive"), (13, "F.Paste", "user", ""), (15, "B.Paste", "user", ""),
            (5, "F.SilkS", "user", "F.Silkscreen"), (7, "B.SilkS", "user", "B.Silkscreen"),
            (1, "F.Mask", "user", ""), (3, "B.Mask", "user", ""), (17, "Dwgs.User", "user", "User.Drawings"),
            (19, "Cmts.User", "user", "User.Comments"), (21, "Eco1.User", "user", "User.Eco1"),
            (23, "Eco2.User", "user", "User.Eco2"), (25, "Edge.Cuts", "user", ""), (27, "Margin", "user", ""),
            (31, "F.CrtYd", "user", "F.Courtyard"), (29, "B.CrtYd", "user", "B.Courtyard"),
            (35, "F.Fab", "user", ""), (33, "B.Fab", "user", ""))


def fichier_pistes(circuit: Circuit) -> Path:
    return dossier(circuit) / f"{circuit.nom}.pistes.json"


def pistes_du_routeur(circuit: Circuit) -> tuple[list[Piste], list[Traversee]]:
    chemin = fichier_pistes(circuit)
    if not chemin.is_file():
        return [], []
    donnees = json.loads(chemin.read_text("utf-8"))
    return ([Piste(p["reseau"], p["couche"], p["largeur"], tuple(map(tuple, p["points"]))) for p in donnees["pistes"]],
            [Traversee(t["reseau"], t["x"], t["y"], t["diametre"], t["percage"]) for t in donnees["traversees"]])


def carte_imprimee(circuit: Circuit, avec_routeur: bool = True) -> str:
    """Le contenu du fichier ``<nom>.kicad_pcb``."""
    f = feuillet(circuit)
    pistes, traversees = pistes_du_routeur(circuit) if avec_routeur else ([], [])
    expr = [Sym("kicad_pcb"), [Sym("version"), VERSION], [Sym("generator"), "thyra-generer"],
            [Sym("generator_version"), "10.0"], [Sym("general"), [Sym("thickness"), EPAISSEUR],
                                                [Sym("legacy_teardrops"), Sym("no")]],
            [Sym("paper"), "A4"],
            [Sym("title_block"), [Sym("title"), circuit.titre], [Sym("rev"), "conception-porte"],
             [Sym("company"), "Argos-Domotique"]],
            [Sym("layers"), *([Sym(str(n)), nom, Sym(genre), *([alias] if alias else [])]
                              for n, nom, genre, alias in _COUCHES)],
            [Sym("setup"), [Sym("pad_to_mask_clearance"), 0], [Sym("allow_soldermask_bridges_in_footprints"), Sym("no")],
             [Sym("aux_axis_origin"), *_xy(circuit, 0, 0)]]]
    expr += [_poser(circuit, p, f) for p in circuit.sur_carte]
    expr += [_trou_de_vis(circuit, i, x, y, f) for i, (x, y) in enumerate(circuit.vis, start=1)]
    expr.append([Sym("gr_rect"), [Sym("start"), *_xy(circuit, 0, circuit.hauteur)], [Sym("end"), *_xy(circuit, circuit.largeur, 0)],
                 [Sym("stroke"), [Sym("width"), 0.1], [Sym("type"), Sym("solid")]], [Sym("fill"), Sym("no")],
                 [Sym("layer"), "Edge.Cuts"], [Sym("uuid"), f.uuid("contour")]])
    for couche, cle, textes in (("F.SilkS", "texte", circuit.textes), ("B.SilkS", "texte-dessous", circuit.textes_dessous)):
        for i, (texte, x, y, taille, angle) in enumerate(textes):
            expr.append([Sym("gr_text"), texte, [Sym("at"), *_xy(circuit, x, y), angle], [Sym("layer"), couche],
                         [Sym("uuid"), f.uuid(cle, str(i))],
                         [Sym("effects"), [Sym("font"), [Sym("size"), taille, taille], [Sym("thickness"), 0.15]],
                          *([[Sym("justify"), Sym("mirror")]] if couche == "B.SilkS" else [])]])
    expr += _pistes(circuit, f, [*circuit.pistes, *pistes], [*circuit.traversees, *traversees])
    for i, (x0, y0, x1, y1) in enumerate(circuit.sans_cuivre):
        expr.append(_zone(circuit, f, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), ("F.Cu", "B.Cu"), f"sans-cuivre/{i}"))
    for i, plan in enumerate(circuit.plans):
        expr += [_zone(circuit, f, plan.contour, (couche,), f"{i}/{couche}", plan.reseau, plan.priorite)
                 for couche in plan.couches]
    expr.append([Sym("embedded_fonts"), Sym("no")])
    return ecrire(expr) + "\n"


# --- Le projet : les règles que le DRC applique --------------------------------------------

def projet(circuit: Circuit) -> str:
    def classe(nom, largeur, priorite):
        return {"name": nom, "clearance": ISOLEMENT, "track_width": largeur, "via_diameter": TRAVERSEE[0],
                "via_drill": TRAVERSEE[1], "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25,
                "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0, "wire_width": 6, "bus_width": 12,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": priorite}
    par_reseau = LARGEURS[circuit.nom]
    largeurs = sorted(set(par_reseau.values()))
    return json.dumps({
        "board": {"design_settings": {
            "rules": {"min_clearance": ISOLEMENT, "min_track_width": PISTE_MIN, "min_copper_edge_clearance": BORD,
                      "min_via_diameter": TRAVERSEE[0], "min_through_hole_diameter": TRAVERSEE[1],
                      "min_via_annular_width": 0.13, "min_hole_to_hole": 0.25, "min_hole_clearance": 0.25, "min_resolved_spokes": 1,
                      "min_text_height": 0.8, "min_text_thickness": 0.12},
            "track_widths": [], "via_dimensions": []}},
        "meta": {"filename": f"{circuit.nom}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [classe("Default", PISTE_FINE, 2147483647),
                        *(classe(f"L{l:g}", l, i) for i, l in enumerate(largeurs))],
            "meta": {"version": 5},
            "netclass_patterns": [{"netclass": f"L{l:g}", "pattern": _nom_reseau(r)} for r, l in par_reseau.items()]},
    }, ensure_ascii=False, indent=2) + "\n"


def table_des_empreintes() -> str:
    return ('(fp_lib_table\n\t(version 7)\n\t(lib (name "thyra") (type "KiCad") '
            '(uri "${KIPRJMOD}/../empreintes.pretty") (options "") (descr "Empreintes des cartes Thyra"))\n)\n')
