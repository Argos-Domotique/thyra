"""Écrit les schémas KiCad (``.kicad_sch``) : celui des cartes à pastilles depuis
``carte.py``, ceux des circuits imprimés depuis ``commandee.py``.

Un seul feuillet A3 par schéma (``Feuillet``). Chaque composant est dessiné dans son bloc ; chaque broche
reçoit un bout de fil et une étiquette au nom de son réseau : KiCad relie les
étiquettes de même nom. Une broche sans réseau reçoit une croix (non
connectée). Les identifiants (UUID) sont tirés des références : deux
générations donnent le même fichier, octet pour octet.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field

from carte import COMPOSANTS, Composant, composant

ESPACE_NOMS = uuid.UUID("6f0a8a5e-3c1d-4f7a-9a51-7468797261aa")  # « thyra »
VERSION_FICHIER = 20250114  # format des schémas de KiCad 9, lu par KiCad 10
VERSION_BIBLIOTHEQUE = 20241209
PAS = 2.54
POLICE = 1.27
FIL = 2 * PAS  # longueur du bout de fil entre une broche et son étiquette

TITRE = "Thyra : carte de la porte"
SOCIETE = "Argos-Domotique"
REVISION = "conception-porte"
COMMENTAIRES = (
    "Généré par electronique/generer.py depuis electronique/carte.py : ne pas éditer à la main.",
    "Consommations et seuils annoncés par les vendeurs : à mesurer à l’essai.",
)


def _uuid(*cles: str) -> str:
    return str(uuid.uuid5(ESPACE_NOMS, "/".join(cles)))


# --- S-expressions -----------------------------------------------------------

class Sym(str):
    """Un atome écrit tel quel (mot-clé ou nombre)."""


def _atome(v) -> str:
    if isinstance(v, Sym):
        return str(v)
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (int, float)):
        return _nombre(v)
    texte = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{texte}"'


def _nombre(x: float) -> str:
    x = round(float(x), 4)
    if x == int(x):
        return str(int(x))
    return f"{x:.4f}".rstrip("0").rstrip(".")


def ecrire(expr, niveau: int = 0) -> str:
    """Écrit une liste imbriquée comme KiCad : une liste par ligne, tabulations."""
    tete, *reste = expr
    simples = all(not isinstance(e, list) for e in reste)
    if simples:
        return "\t" * niveau + "(" + " ".join([str(tete)] + [_atome(e) for e in reste]) + ")"
    lignes = ["\t" * niveau + "(" + str(tete) + "".join(
        " " + _atome(e) for e in reste if not isinstance(e, list))]
    for e in reste:
        if isinstance(e, list):
            lignes.append(ecrire(e, niveau + 1))
    lignes.append("\t" * niveau + ")")
    # Les atomes doivent précéder les sous-listes : c’est le cas de tout ce qui
    # est construit ici.
    return "\n".join(lignes)


def _xy(x, y):
    return [Sym("xy"), x, y]


def _effets(taille=POLICE, cache=False, justifier=None, gras=False):
    police = [Sym("font"), [Sym("size"), taille, taille]]
    if gras:
        police.append([Sym("bold"), Sym("yes")])
    e = [Sym("effects"), police]
    if justifier:
        e.append([Sym("justify"), *[Sym(j) for j in justifier]])
    if cache:
        e.append([Sym("hide"), Sym("yes")])
    return e


def _trait(largeur=0.254, genre="default"):
    return [Sym("stroke"), [Sym("width"), largeur], [Sym("type"), Sym(genre)]]


def _remplissage(genre="none"):
    return [Sym("fill"), [Sym("type"), Sym(genre)]]


def _propriete(nom, valeur, x, y, angle=0, cache=False, justifier=None):
    return [Sym("property"), nom, valeur, [Sym("at"), x, y, angle], _effets(cache=cache, justifier=justifier)]


# --- Symboles ----------------------------------------------------------------

@dataclass(frozen=True)
class Gabarit:
    """Un symbole de bibliothèque et où tombent ses broches."""

    nom: str
    expr: list
    broches: dict[str, tuple[float, float, str]]  # numéro → (x, y, côté) en repère symbole (y vers le haut)
    demi_hauteur: float
    demi_largeur: float


def _broche(numero, nom, x, y, angle, longueur=PAS, genre="passive"):
    return [Sym("pin"), Sym(genre), Sym("line"), [Sym("at"), x, y, angle], [Sym("length"), longueur],
            [Sym("name"), nom, _effets()], [Sym("number"), numero, _effets()]]


def _entete(nom, ref, montrer_noms):
    expr = [Sym("symbol"), nom]
    expr.append([Sym("pin_numbers"), [Sym("hide"), Sym("yes")]])
    noms = [Sym("pin_names"), [Sym("offset"), 0.508]]
    if not montrer_noms:
        noms.append([Sym("hide"), Sym("yes")])
    expr.append(noms)
    expr += [[Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes")], [Sym("on_board"), Sym("yes")]]
    expr += [_propriete("Reference", ref, 0, 0), _propriete("Value", "", 0, 0),
             _propriete("Footprint", "", 0, 0, cache=True), _propriete("Datasheet", "", 0, 0, cache=True),
             _propriete("Description", "", 0, 0, cache=True)]
    return expr


def _court(nom):
    return nom.split(":", 1)[1]


def nom_de_symbole(valeur: str) -> str:
    """« ESP32-S3 DevKitC-1 » → « ESP32-S3_DevKitC-1 » : un nom de symbole KiCad."""
    plat = unicodedata.normalize("NFKD", valeur).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9.-]+", "_", plat).strip("_")


def _gabarit_module(c: Composant) -> Gabarit:
    nom = f"thyra:{nom_de_symbole(c.valeur)}"
    gauche = [b for b in c.broches if b.cote == "gauche"]
    droite = [b for b in c.broches if b.cote == "droite"]
    n = max(len(gauche), len(droite))
    plus_long = max(len(b.nom) for b in c.broches)
    demi_l = max(3, round((plus_long * 1.0 + 2) / PAS + 0.49)) * PAS
    if gauche and droite:
        demi_l = max(demi_l, round((2 * plus_long * 1.0 + 3) / 2 / PAS + 0.49) * PAS)
    haut = (n - 1) * PAS / 2
    haut = round(haut / PAS + 0.49) * PAS if n % 2 == 0 else haut  # broches sur la grille
    demi_h = haut + PAS
    corps = [Sym("symbol"), f"{_court(nom)}_0_1",
             [Sym("rectangle"), [Sym("start"), -demi_l, demi_h], [Sym("end"), demi_l, -demi_h],
              _trait(), _remplissage("background")]]
    unite = [Sym("symbol"), f"{_court(nom)}_1_1"]
    positions = {}
    for cote, liste in (("gauche", gauche), ("droite", droite)):
        for i, b in enumerate(liste):
            y = haut - i * PAS
            if cote == "gauche":
                x, angle = -demi_l - PAS, 0
            else:
                x, angle = demi_l + PAS, 180
            unite.append(_broche(b.numero, b.nom, x, y, angle))
            positions[b.numero] = (x, y, cote)
    expr = _entete(nom, c.reference[0], True) + [corps, unite]
    return Gabarit(nom, expr, positions, demi_h, demi_l + PAS)


def _gabarit_dipole(forme: str) -> Gabarit:
    nom = f"thyra:{forme}"
    trait = _trait()
    dessins = {
        "R": [[Sym("rectangle"), [Sym("start"), -2.54, 1.016], [Sym("end"), 2.54, -1.016], trait, _remplissage()]],
        "F": [[Sym("rectangle"), [Sym("start"), -2.54, 0.762], [Sym("end"), 2.54, -0.762], trait, _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(-2.54, 0), _xy(2.54, 0)], _trait(0.1524), _remplissage()]],
        "C": [[Sym("polyline"), [Sym("pts"), _xy(-0.508, 1.524), _xy(-0.508, -1.524)], _trait(0.3048), _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(0.508, 1.524), _xy(0.508, -1.524)], _trait(0.3048), _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(-2.54, 0), _xy(-0.508, 0)], trait, _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(0.508, 0), _xy(2.54, 0)], trait, _remplissage()]],
        "CP": [[Sym("polyline"), [Sym("pts"), _xy(-0.508, 1.524), _xy(-0.508, -1.524)], _trait(0.3048), _remplissage()],
               [Sym("arc"), [Sym("start"), 1.016, 1.524], [Sym("mid"), 0.508, 0], [Sym("end"), 1.016, -1.524],
                _trait(0.3048), _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(-2.54, 0), _xy(-0.508, 0)], trait, _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(0.508, 0), _xy(2.54, 0)], trait, _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(-1.778, 1.778), _xy(-1.016, 1.778)], _trait(0.1524), _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(-1.397, 2.159), _xy(-1.397, 1.397)], _trait(0.1524), _remplissage()]],
        "D": [[Sym("polyline"), [Sym("pts"), _xy(-1.27, 1.27), _xy(-1.27, -1.27), _xy(1.27, 0), _xy(-1.27, 1.27)],
               trait, _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(1.27, 1.27), _xy(1.27, -1.27)], trait, _remplissage()],
              [Sym("polyline"), [Sym("pts"), _xy(-2.54, 0), _xy(2.54, 0)], trait, _remplissage()]],
        "L": [[Sym("rectangle"), [Sym("start"), -2.54, 1.016], [Sym("end"), 2.54, -1.016], trait,
               _remplissage("outline")]],
        "SW": [[Sym("circle"), [Sym("center"), -1.778, 0], [Sym("radius"), 0.508], trait, _remplissage()],
               [Sym("circle"), [Sym("center"), 1.778, 0], [Sym("radius"), 0.508], trait, _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(-1.27, 0.254), _xy(1.778, 1.524)], trait, _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(-2.54, 0), _xy(-2.286, 0)], trait, _remplissage()],
               [Sym("polyline"), [Sym("pts"), _xy(2.286, 0), _xy(2.54, 0)], trait, _remplissage()]],
    }
    dessins["REED"] = dessins["SW"] + [
        [Sym("rectangle"), [Sym("start"), -2.54, 2.286], [Sym("end"), 2.54, -1.016], _trait(0.1524, "dash"),
         _remplissage()]]
    # « DK » : la diode des empreintes, dont la broche 1 est la cathode (à droite).
    dessins["DK"] = dessins["D"]
    gauche, droite = ("2", "1") if forme == "DK" else ("1", "2")
    corps = [Sym("symbol"), f"{forme}_0_1", *dessins[forme]]
    unite = [Sym("symbol"), f"{forme}_1_1", _broche(gauche, "~", -3.81, 0, 0, 1.27),
             _broche(droite, "~", 3.81, 0, 180, 1.27)]
    lettre = {"R": "R", "F": "F", "C": "C", "CP": "C", "D": "D", "SW": "S", "REED": "S", "L": "L", "DK": "D"}[forme]
    expr = _entete(nom, lettre, False) + [corps, unite]
    return Gabarit(nom, expr, {gauche: (-3.81, 0, "gauche"), droite: (3.81, 0, "droite")}, 2.54, 3.81)


DIPOLES = ("R", "F", "C", "CP", "D", "SW", "REED", "L", "DK")


def gabarits(composants=COMPOSANTS) -> dict[str, Gabarit]:
    """Le gabarit de chaque composant, par référence."""
    communs = {f: _gabarit_dipole(f) for f in DIPOLES}
    return {c.reference: communs[c.forme] if c.forme in DIPOLES else _gabarit_module(c) for c in composants}


# --- Mise en page --------------------------------------------------------------

# Où se dessine chaque bloc : (x, y) du coin haut gauche, nombre de colonnes,
# largeur d’une colonne (mm, repère du feuillet : y vers le bas).
BLOCS = {
    "Alimentation": (15.24, 25.4, 1, 71.12),
    "ESP32-S3": (86.36, 25.4, 1, 91.44),
    "Bus et horloge": (86.36, 99.06, 1, 91.44),
    "Réserve": (86.36, 149.86, 2, 45.72),
    "Moteur": (177.8, 25.4, 1, 78.74),
    "Commandes et capteurs": (256.54, 25.4, 2, 76.2),
}
NOTES = (15.24, 226.06)  # coin haut gauche du bloc de notes


def notes() -> list[str]:
    """Le bloc « Notes » : ce que le dessin ne dit pas, pour câbler la carte."""
    lignes = ["Notes"]
    lignes.append(f"R3 = {composant('R3').valeur}Ω : limite du DRV8871 = 64 / R3 (kΩ) A, "
                  "force au calage sous 50 N au bord du vantail (à calibrer à l’essai).")
    lignes.append("Tout passe par la réserve : le chargeur (U7, 0,5 A) borne le courant pris au 12 V ; "
                  "le moteur est piloté en MLI à 12 V moyens.")
    lignes.append("Rappels de 100 kΩ côté câble, filtres 10 kΩ / 100 nF côté broche ; contacts au 0 V. "
                  "Adresse Modbus = valeur des micro-interrupteurs + 1.")
    for c in COMPOSANTS:
        if c.note:
            lignes.append(f"{c.reference} ({c.valeur}) : {c.note}.")
    return lignes


@dataclass(frozen=True)
class Feuillet:
    """Un schéma : ce qui le distingue d’un autre."""
    projet: str
    titre: str
    composants: tuple[Composant, ...]
    blocs: dict
    notes: tuple[str, ...]
    empreintes: dict[str, str] = field(default_factory=dict)  # référence → empreinte (circuit imprimé)
    commentaires: tuple[str, ...] = COMMENTAIRES
    cle: str = ""  # distingue ses identifiants de ceux d’un autre schéma

    def uuid(self, *cles: str) -> str:
        return _uuid(self.cle, *cles) if self.cle else _uuid(*cles)

    @property
    def racine(self) -> str:
        return self.uuid("feuillet")

    def sur_carte(self, reference: str) -> bool:
        """Faux : hors du circuit imprimé, au bout d’un fil ou enfiché."""
        return not self.empreintes or reference in self.empreintes


def feuillet_a_la_main() -> Feuillet:
    """Le schéma des cartes à pastilles."""
    return Feuillet("thyra", TITRE, COMPOSANTS, BLOCS, tuple(notes()))


ECART = PAS  # entre deux composants d’une colonne
TITRE_BLOC = 3.0


def _grille(x: float) -> float:
    return round(x / PAS) * PAS


@dataclass(frozen=True)
class Place:
    composant: Composant
    gabarit: Gabarit
    x: float  # centre du symbole, repère du feuillet
    y: float


def placer(feuillet: Feuillet | None = None) -> list[Place]:
    """Place chaque composant dans son bloc, en colonnes, de haut en bas."""
    feuillet = feuillet or feuillet_a_la_main()
    tous = gabarits(feuillet.composants)
    places = []
    for bloc, (x0, y0, colonnes, largeur) in feuillet.blocs.items():
        membres = [c for c in feuillet.composants if c.bloc == bloc]
        hauteurs = [0.0] * colonnes
        for i, c in enumerate(membres):
            g = tous[c.reference]
            col = min(range(colonnes), key=lambda k: hauteurs[k]) if colonnes > 1 else 0
            haut = y0 + TITRE_BLOC + PAS + hauteurs[col]
            cx = _grille(x0 + col * largeur + largeur / 2)
            cy = _grille(haut + PAS + g.demi_hauteur)
            places.append(Place(c, g, cx, cy))
            hauteurs[col] = cy + g.demi_hauteur + PAS - (y0 + TITRE_BLOC + PAS) + ECART
    return places


# --- Feuillet ------------------------------------------------------------------

def _instance(p: Place, f: Feuillet) -> list:
    c, g = p.composant, p.gabarit
    haut = p.y - g.demi_hauteur - PAS * 0.5
    bas = p.y + g.demi_hauteur + PAS * 0.5
    if c.forme in DIPOLES:
        ref = (p.x, p.y - 3.302)
        val = (p.x, p.y + 3.302)
    else:
        ref = (p.x, haut - 0.254)
        val = (p.x, bas + 0.762)
    empreinte = f.empreintes.get(c.reference, "")
    expr = [Sym("symbol"), [Sym("lib_id"), g.nom], [Sym("at"), p.x, p.y, 0], [Sym("unit"), 1],
            [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes")],
            [Sym("on_board"), Sym("yes" if f.sur_carte(c.reference) else "no")],
            [Sym("dnp"), Sym("no")], [Sym("uuid"), f.uuid("symbole", c.reference)],
            _propriete("Reference", c.reference, *ref),
            _propriete("Value", c.valeur, *val),
            _propriete("Footprint", f"thyra:{empreinte}" if empreinte else "", p.x, p.y, cache=True),
            _propriete("Datasheet", "", p.x, p.y, cache=True),
            _propriete("Description", c.role, p.x, p.y, cache=True)]
    for b in c.broches:
        expr.append([Sym("pin"), b.numero, [Sym("uuid"), f.uuid("broche", c.reference, b.numero)]])
    expr.append([Sym("instances"), [Sym("project"), f.projet,
                                     [Sym("path"), f"/{f.racine}", [Sym("reference"), c.reference], [Sym("unit"), 1]]]])
    return expr


def _connexions(p: Place, f: Feuillet) -> list:
    """Le bout de fil et l’étiquette de chaque broche, ou sa croix."""
    sortie = []
    for b in p.composant.broches:
        bx, by, cote = p.gabarit.broches[b.numero]
        x, y = p.x + bx, p.y - by
        cle = (p.composant.reference, b.numero)
        if b.reseau is None:
            sortie.append([Sym("no_connect"), [Sym("at"), x, y], [Sym("uuid"), f.uuid("croix", *cle)]])
            continue
        fin = x - FIL if cote == "gauche" else x + FIL
        sortie.append([Sym("wire"), [Sym("pts"), _xy(x, y), _xy(fin, y)], _trait(0),
                       [Sym("uuid"), f.uuid("fil", *cle)]])
        angle, justifier = (180, ("right", "bottom")) if cote == "gauche" else (0, ("left", "bottom"))
        sortie.append([Sym("label"), b.reseau, [Sym("at"), fin, y, angle],
                       _effets(justifier=justifier), [Sym("uuid"), f.uuid("etiquette", *cle)]])
    return sortie


def _texte(f: Feuillet, texte, x, y, cle, taille=POLICE, gras=False):
    return [Sym("text"), texte, [Sym("exclude_from_sim"), Sym("no")], [Sym("at"), x, y, 0],
            _effets(taille, justifier=("left", "bottom"), gras=gras), [Sym("uuid"), f.uuid("texte", cle)]]


def schema(f: Feuillet | None = None) -> str:
    """Le contenu d’un ``.kicad_sch`` ; sans argument, celui des cartes à pastilles."""
    f = f or feuillet_a_la_main()
    places = placer(f)
    vus, bibliotheque = set(), [Sym("lib_symbols")]
    for p in places:
        if p.gabarit.nom not in vus:
            vus.add(p.gabarit.nom)
            bibliotheque.append(p.gabarit.expr)
    bloc_cartouche = [Sym("title_block"), [Sym("title"), f.titre], [Sym("rev"), REVISION],
                      [Sym("company"), SOCIETE]]
    for i, texte in enumerate(f.commentaires, start=1):
        bloc_cartouche.append([Sym("comment"), i, texte])
    expr = [Sym("kicad_sch"), [Sym("version"), VERSION_FICHIER], [Sym("generator"), "thyra-generer"],
            [Sym("generator_version"), "1"], [Sym("uuid"), f.racine], [Sym("paper"), "A3"],
            bloc_cartouche, bibliotheque]
    for bloc, (x0, y0, _, _) in f.blocs.items():
        expr.append(_texte(f, bloc, x0, y0 + TITRE_BLOC, f"bloc/{bloc}", 2.54, gras=True))
    for i, ligne in enumerate(f.notes):
        expr.append(_texte(f, ligne, NOTES[0], NOTES[1] + i * 1.8 * POLICE + (0 if i == 0 else 1.5),
                           f"note/{i}", 2.54 if i == 0 else POLICE, gras=i == 0))
    for p in places:
        expr += _connexions(p, f)
    for p in places:
        expr.append(_instance(p, f))
    expr.append([Sym("sheet_instances"), [Sym("path"), "/", [Sym("page"), "1"]]])
    expr.append([Sym("embedded_fonts"), Sym("no")])
    return ecrire(expr) + "\n"


def _renomme(expr: list, nouveau: str) -> list:
    """Le symbole sous un autre nom (bibliothèque : sans le préfixe « thyra: »)."""
    return [expr[0], nouveau, *expr[2:]]


def bibliotheque(composants=COMPOSANTS) -> str:
    """Une bibliothèque ``.kicad_sym`` : les symboles de ces composants."""
    vus, expr = set(), [Sym("kicad_symbol_lib"), [Sym("version"), VERSION_BIBLIOTHEQUE],
                        [Sym("generator"), "thyra-generer"], [Sym("generator_version"), "1"]]
    for g in gabarits(composants).values():
        if g.nom not in vus:
            vus.add(g.nom)
            expr.append(_renomme(g.expr, _court(g.nom)))
    return ecrire(expr) + "\n"


def table_des_bibliotheques(nom: str = "thyra") -> str:
    """``sym-lib-table`` : la bibliothèque du projet."""
    return ('(sym_lib_table\n\t(version 7)\n\t(lib (name "thyra") (type "KiCad") '
            f'(uri "${{KIPRJMOD}}/{nom}.kicad_sym") (options "") (descr "Symboles de la carte Thyra"))\n)\n')


def projet() -> str:
    """Un ``thyra.kicad_pro`` minimal : KiCad complète le reste à l’ouverture."""
    return '{\n  "meta": {\n    "filename": "thyra.kicad_pro",\n    "version": 3\n  }\n}\n'
