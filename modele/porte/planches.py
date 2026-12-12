"""Les plans A3 de fabrication d’un préréglage : six planches, une par PDF
(et son aperçu SVG, la même page, pour le site), vues calculées par TechDraw
(voir porte.dessin).

1. Ensemble : la porte fermée et ouverte vue du côté protégé, de droite, ses
   cotes hors tout et ses caractéristiques.
2. Vantail : la découpe de la tôle, puis le vantail équipé (crémaillère,
   boudin, aimant).
3. Cadre : les profilés, leurs longueurs, les trous de fixation (l’interface
   de montage), la lumière du U pour le pignon, celle du capot pour l’arbre,
   la coupe du guidage, la cloison arrière et le support du boîtier.
4. Perçages du boîtier : passage de l’arbre, presse-étoupes, LED, bouton et
   axe du levier, cotés depuis les bords de la boîte ; et le chemin du câble
   du bus (porte/cable.py), de son presse-étoupe au mur.
5. Positions de pose : toutes les cotes de la notice « Monter la porte »
   (porte/cotes.py), sous-étape par sous-étape, mot pour mot : où se pose
   chaque pièce et chaque fixation (rivets, vis, équerres, capteurs, aimant,
   support, cordons de colle).

Toutes les vues sont orientées comme on regarde la porte depuis le côté
protégé : x vers la droite. Une porte rangée à gauche se dessine en miroir.
"""

from __future__ import annotations

import math
from collections import Counter

import FreeCAD

from porte import debrayage as D
from porte.boitier import (ARBRE, COIN, COLONNES_CORPS, COUVERCLE_DEDANS, DEBATTEMENT_DEBRAYAGE,
                           ENCOCHE_PRESSES, JEU_COLONNE, PERCAGE_M3, PLATINE_BAS, PLATINE_DEMI,
                           PLATINE_EP, PLATINE_HAUT, PLOTS_PLATINE)
from porte.cable import BOUCLE, PAS_ATTACHES, CheminCable, chemin_cable_bus
from porte.cotes import origine_percage
from porte.dessin import (Case, Planche, Repere, couper, couper_lignes, echelle_pour, formes, mm,
                          projeter)
from porte.modele import ENGAGEMENT, RAYON_ANGLES, Modele, construire
from porte.piece import Piece
from porte.piece import boite as _pave

FACE = (0, -1, 0)  # depuis le côté protégé
DROITE = (1, 0, 0)  # u vers le mur, v vers le haut
DESSUS = (0, 0, 1)  # u = x, v vers le mur
DESSOUS = (0, 0, -1)  # u = x, v vers le côté protégé

FACES = {"fond": "Fond", "couvercle": "Couvercle", "dessous": "Dessous"}

# Clé → (titre, référence de la planche). La clé suit le nom du préréglage
# dans le nom du PDF : plan-350x450-1-ensemble.pdf.
PLANCHES = {
    "1-ensemble": ("Ensemble", "1/6"),
    "2-vantail": ("Vantail", "2/6"),
    "3-cadre": ("Cadre", "3/6"),
    "4-boitier": ("Perçages du boîtier", "4/6"),
    "5-pose": ("Positions de pose", "5/6"),
    "6-debrayage": ("Débrayage", "6/6"),
}


def _boite(pieces) -> FreeCAD.BoundBox:
    boite = FreeCAD.BoundBox()
    for piece in pieces:
        boite.add(piece.forme.BoundBox)
    return boite


class Contexte:
    """Le modèle, son préréglage et ce que les planches répètent."""

    def __init__(self, modele: Modele, prereglage: str):
        self.modele = modele
        self.prereglage = prereglage
        self.p = modele.parametres

    def groupes(self, *noms: str) -> list[Piece]:
        return [x for x in self.modele.pieces if x.groupe in noms]

    def boite(self, *noms: str) -> FreeCAD.BoundBox:
        return _boite(self.modele.piece(n) for n in noms)

    def cartouche(self) -> list[str]:
        p = self.p
        return [
            f"Porte {self.prereglage} : passage {p.largeur} × {p.hauteur} mm, rangée à "
            f"{p.cote_rangement} (vue du côté protégé)",
            f"Vantail aluminium {mm(p.epaisseur_vantail)} mm ; boîte Gewiss {self.modele.boite.reference}",
            "Cotes en mm ; échelle sous chaque vue",
            "Généré par modele/generer.py depuis modele/parametres.py",
            "Choix de dessin à revoir à l’essai (version essai-porte)",
        ]

    def planche(self, cle: str) -> Planche:
        titre, reference = PLANCHES[cle]
        return Planche(titre, reference, self.cartouche())


def _echelle_commune(vues_cases, marges) -> int:
    g, b, d, h = marges
    return max(echelle_pour(v, case.largeur - g - d, case.hauteur - b - h)
               for v, case in vues_cases)


def _debit(pieces: list[Piece]) -> list[tuple[str, str, str, str, str]]:
    """Les lignes de débit : pièces identiques réunies, dans l’ordre du modèle."""
    compte = Counter((x.designation, x.section, x.longueur_mm, x.materiau) for x in pieces)
    vues, lignes = set(), []
    for x in pieces:
        cle = (x.designation, x.section, x.longueur_mm, x.materiau)
        if cle in vues:
            continue
        vues.add(cle)
        lignes.append((x.designation, x.section, mm(x.longueur_mm), str(compte[cle]),
                       x.materiau))
    return lignes


# --- 1 Ensemble --------------------------------------------------------------


def _ensemble(c: Contexte) -> Planche:
    planche = c.planche("1-ensemble")
    gauche, droite = planche.zone().grille(1, 2, poids=[3, 2])[0]
    (haut,), (bas,) = gauche.grille(2, 1)
    p, m = c.p, c.modele
    ouverte = construire(p, position="ouverte")
    marges = (24, 26, 10, 6)
    vues = [projeter(formes(m.pieces), FACE), projeter(formes(ouverte.pieces), FACE)]
    n = _echelle_commune(zip(vues, (haut, bas)), marges)
    cadre = _boite(m.groupe("Cadre"))
    for vue, case, etat in zip(vues, (haut, bas), ("fermée", "ouverte")):
        r = planche.placer(vue, case, marges=marges, echelle=n)
        r.cote((cadre.XMin, r.v0), (cadre.XMax, r.v0), -8, mm(m.longueur_cadre))
        r.cote((0, 0), (p.largeur, 0), -14)
        r.cote((r.u0, 0), (r.u0, p.hauteur), -8)
        r.cote((r.u0, r.v0), (r.u0, r.v1), -16)
        r.titre(f"Vue de face, côté protégé, porte {etat}", f"1:{n}", ecart=19)

    (cote_droit,), (bas_droit,) = droite.grille(2, 1)
    r = planche.placer(projeter(formes(m.pieces), DROITE), cote_droit, marges=(10, 26, 30, 6))
    r.cote((r.u0, r.v0), (r.u1, r.v0), -8)
    r.cote((r.u1, r.v0), (r.u1, r.v1), 8)
    r.titre("Vue de droite", f"1:{r.echelle} ; côté protégé à gauche, mur à droite", ecart=19)

    b = m.boite_englobante()
    vantail = m.piece("Vantail 1").forme.BoundBox
    lignes = [
        ("Passage", f"{p.largeur} × {p.hauteur} mm"),
        ("Côté de rangement", f"{p.cote_rangement}, vu du côté protégé"),
        ("Encombrement", f"{mm(b.XLength)} × {mm(b.ZLength)} × {mm(b.YLength)} mm (L × H × P)"),
        ("Cadre", f"{mm(m.longueur_cadre)} mm de long, {len(m.trous_fixation)} trous "
                  f"Ø {mm(m.trous_fixation[0].diametre_mm)}"),
        ("Vantail", f"{mm(vantail.XLength)} × {mm(vantail.ZLength)} × "
                    f"{mm(p.epaisseur_vantail)} mm"),
        ("Course", f"{mm(m.course)} mm"),
        ("Boîte", f"Gewiss {m.boite.reference}, {m.boite.largeur} × {m.boite.hauteur} × "
                  f"{m.boite.profondeur}"),
    ]
    x, y = bas_droit.x0 + 4, bas_droit.y1 - 4
    planche.page.texte(x, y, "Caractéristiques", taille=3.2, gras=True)
    planche.tableau(x, y - 3, ("", ""), lignes, (32, 92), taille=2.1)
    planche.notes(planche.bandeau(), [
        " ; ".join(f"{ref} {titre}" for titre, ref in PLANCHES.values()),
        "Le côté protégé porte le boîtier, le levier de débrayage et le bouton : "
        "on le monte du côté qu’aucun prédateur n’atteint.",
    ], titre="Planches")
    return planche


# --- 2 Vantail ---------------------------------------------------------------


def _vantail(c: Contexte) -> Planche:
    planche = c.planche("2-vantail")
    gauche, droite = planche.zone().grille(1, 2, poids=[2, 1])[0]
    m, p = c.modele, c.p
    vantail = m.piece("Vantail 1")
    b = vantail.forme.BoundBox

    r = planche.placer(projeter([vantail.forme], FACE), gauche, marges=(24, 28, 14, 8))
    r.cote((b.XMin, b.ZMin), (b.XMax, b.ZMin), -10)
    r.cote((b.XMin, b.ZMin), (b.XMin, b.ZMax), -10)
    x, y = r.p(b.XMax, b.ZMax)
    planche.page.texte(x + 2, y + 1, "4 × R 6", taille=2.4)
    r.titre("Découpe du vantail", f"1:{r.echelle} ; tôle aluminium 5754, épaisseur "
            f"{mm(p.epaisseur_vantail)} mm", ecart=21)

    (haut,), (bas,) = droite.grille(2, 1)
    equipe = m.groupe("Vantail") + [m.piece("Aimant 1")]
    r = planche.placer(projeter(formes(equipe), FACE), haut, marges=(18, 26, 12, 6))
    aimant = m.piece("Aimant 1").forme.BoundBox
    # Le bord arrière : celui qui entre le dernier sous le capot, en face du
    # bord de fermeture (boudin).
    arriere = b.XMax if p.cote_rangement == "droite" else b.XMin
    r.cote((aimant.Center.x, aimant.ZMin), (arriere, aimant.ZMin), -5)
    # Sa hauteur, son milieu depuis le haut du vantail : la cote de la notice.
    r.cote((arriere, aimant.Center.z), (arriere, b.ZMax), 6)
    boudin = m.piece("Boudin EPDM 1").forme.BoundBox
    r.cote((r.u0, boudin.ZMin), (r.u0, boudin.ZMax), -6)
    r.titre("Vantail équipé", f"1:{r.echelle} ; crémaillère, boudin, aimant", ecart=19)

    # Le haut du vantail seul, coupé au milieu : épaisseur et crémaillère.
    cremaillere = m.piece("Crémaillère 1").forme.BoundBox
    haut_seul, _ = couper(equipe, (0, 0, -1), -(b.ZMax - 30))
    gardees, sections = couper(haut_seul, (1, 0, 0), (b.XMin + b.XMax) / 2)
    r = planche.placer(projeter(gardees, DROITE, sections), bas, marges=(24, 26, 24, 6))
    r.cote((cremaillere.YMin, r.v1), (cremaillere.YMax, r.v1), 4)
    r.cote((r.u1, cremaillere.ZMin), (r.u1, cremaillere.ZMax), 4)
    r.cote((b.YMin, r.v0), (b.YMax, r.v0), -6)
    r.titre("Chant haut, coupe au milieu", f"1:{r.echelle} ; "
            "côté protégé à gauche", ecart=19)

    planche.notes(planche.bandeau(), [
        f"Tôle aluminium 5754 de {mm(p.epaisseur_vantail)} mm, découpée à {mm(b.XLength)} × "
        f"{mm(b.ZLength)} mm, quatre angles R {RAYON_ANGLES} vus de face, chants ébavurés.",
        f"Crémaillère module 1 en POM, {mm(m.piece('Crémaillère 1').longueur_mm)} mm, "
        f"{m.dents_cremaillere} dents centrées, sur le chant haut. Boudin EPDM sur le bord "
        f"de fermeture, du seuil au haut du passage. Aimant collé côté protégé.",
        "Aucun perçage dessiné : la fixation de la crémaillère sur un chant de 3 ou 4 mm "
        "(collage structural ou équerre vissée) se choisit à l’essai.",
    ], titre="Vantail", taille=2.0)
    return planche


# --- 3 Cadre -----------------------------------------------------------------


def _cadre(c: Contexte) -> Planche:
    planche = c.planche("3-cadre")
    m, p = c.modele, c.p
    zone = planche.zone()
    milieu = zone.y0 + zone.hauteur * 0.52
    haut = Case(zone.x0, milieu, zone.x1, zone.y1)
    bas = Case(zone.x0, zone.y0, zone.x1, milieu)
    face, coupe = haut.grille(1, 2, poids=[3, 1])[0]
    u_case, capot_case, trous_case = bas.grille(1, 3, poids=[5, 3, 3])[0]

    cadre = _boite(m.groupe("Cadre"))
    guidage = m.groupe("Cadre") + m.groupe("Guidage")
    r = planche.placer(projeter(formes(guidage), FACE), face, marges=(34, 26, 10, 14))
    r.cote((cadre.XMin, r.v0), (cadre.XMax, r.v0), -8, mm(m.longueur_cadre))
    r.cote((0, r.v1), (p.largeur, r.v1), 6)
    trous = sorted(m.trous_fixation, key=lambda t: (t.x_mm, t.z_mm))
    gauche = [t for t in trous if t.x_mm == trous[0].x_mm]
    r.chaine([cadre.ZMin] + [t.z_mm for t in gauche] + [cadre.ZMax], r.u0, -8, verticale=True)
    r.cote((r.u0, cadre.ZMin), (r.u0, cadre.ZMax), -18)
    xs = sorted({t.x_mm for t in trous})
    r.cote((xs[0], cadre.ZMax), (xs[-1], cadre.ZMax), 12, f"{mm(xs[-1] - xs[0])} entre axes")
    r.titre("Cadre et guidage, vue de face", f"1:{r.echelle} ; côté protégé ; "
            f"trous Ø {mm(trous[0].diametre_mm)} percés de part en part", ecart=19)

    milieu_passage = p.largeur / 2
    pieces = guidage + m.groupe("Vantail")
    gardees, sections = couper(pieces, (1, 0, 0), milieu_passage)
    r = planche.placer(projeter(gardees, DROITE, sections), coupe, marges=(16, 26, 26, 6))
    vantail = m.piece("Vantail 1").forme.BoundBox
    r.cote((r.u1, p.hauteur), (r.u1, vantail.ZMax), 6)
    r.cote((r.u1, vantail.ZMin), (r.u1, 0), 6)
    r.cote((r.u1, 0), (r.u1, p.hauteur), 14)
    r.titre("Coupe au milieu du passage", f"1:{r.echelle} ; engagement {ENGAGEMENT} mm "
            "en haut et en bas", ecart=19)

    # Le U : vu de dessus et de face, avec la lumière du pignon.
    u = m.piece("U du haut 1")
    bu = u.forme.BoundBox
    pignon = m.piece("Pignon 1").forme.BoundBox
    lumiere = m.lumiere_u
    (u_dessus,), (u_face,) = u_case.grille(2, 1)
    r = planche.placer(projeter([u.forme], DESSUS), u_dessus, marges=(18, 24, 10, 4))
    r.chaine([bu.XMin, lumiere.x0, lumiere.x1, bu.XMax], r.v0, -6)
    r.cote((r.u1, bu.YMin), (r.u1, bu.YMin + lumiere.profondeur), 6)
    r.titre("U du haut, vu de dessus", f"1:{r.echelle} ; lumière du pignon dans l’âme",
            ecart=17)
    r = planche.placer(projeter([u.forme], FACE), u_face, marges=(18, 24, 10, 4))
    r.cote((r.u1, bu.ZMax - lumiere.hauteur), (r.u1, bu.ZMax), 6)
    r.titre("U du haut, vu de face", f"1:{r.echelle} ; lumière dans l’aile avant", ecart=17)

    capot = m.piece("Capot 1")
    bc = capot.forme.BoundBox
    rayon = ARBRE / 2 + 1
    capot_haut, capot_bas = (ligne[0] for ligne in capot_case.grille(2, 1))
    r = planche.placer(projeter([capot.forme], FACE), capot_haut, marges=(20, 24, 22, 4))
    r.chaine([bc.XMin, pignon.Center.x - rayon, pignon.Center.x + rayon, bc.XMax], r.v0, -6)
    r.cote((r.u1, bc.ZMin), (r.u1, bc.ZMax), 6)
    r.titre("Capot, vu de face", f"1:{r.echelle} ; lumière de l’arbre", ecart=17)

    # Vues de droite (u vers le mur, v vers le haut) : la cloison arrière, qui
    # ferme la zone de rangement derrière le vantail, et l’équerre du boîtier.
    for nom, case, titre in (("Cloison arrière 1", capot_bas.grille(1, 2)[0][0], "Cloison arrière"),
                             ("Support du boîtier 1", capot_bas.grille(1, 2)[0][1],
                              "Support du boîtier")):
        b = m.piece(nom).forme.BoundBox
        r = planche.placer(projeter([m.piece(nom).forme], DROITE), case, marges=(14, 24, 14, 4))
        r.cote((b.YMin, r.v0), (b.YMax, r.v0), -6)
        r.cote((r.u1, b.ZMin), (r.u1, b.ZMax), 6)
        r.titre(titre, f"vue de droite, 1:{r.echelle}", ecart=17)

    lignes = []
    for i, x in enumerate(xs):
        nom = "gauche" if i == 0 else "droite"
        for t in (t for t in trous if t.x_mm == x):
            lignes.append((f"Montant {nom}", mm(t.x_mm - cadre.XMin), mm(t.z_mm - cadre.ZMin),
                           f"Ø {mm(t.diametre_mm)}"))
    x, y = trous_case.x0 + 4, trous_case.y1 - 4
    planche.page.texte(x, y, "Trous de fixation", taille=2.8, gras=True)
    y = planche.tableau(x, y - 2.5, ("Trou", "x", "z", "Ø"), lignes, (30, 16, 16, 14), taille=1.9)
    planche.notes(Case(x, trous_case.y0, trous_case.x1 - 2, y - 2), [
        "x et z depuis l’angle bas gauche du cadre, vu du côté protégé : c’est "
        "l’interface de montage."], taille=1.9)

    debit = _debit(guidage + m.groupe("Capot") + [m.piece("Support du boîtier 1")])
    bandeau = planche.bandeau()
    planche.page.texte(bandeau.x0, bandeau.y1 - 3, "Débit", taille=2.6, gras=True)
    planche.tableau(bandeau.x0, bandeau.y1 - 5, ("Pièce", "Section", "Long.", "Qté", "Matière"),
                    [ligne[:4] + (ligne[4].split(",")[0],) for ligne in debit],
                    (44, 70, 14, 9, 70), taille=1.8)
    return planche


# --- 4 Perçages du boîtier ---------------------------------------------------


def _boitier(c: Contexte) -> Planche:
    planche = c.planche("4-boitier")
    m = c.modele
    zone = planche.zone()
    milieu = zone.y0 + zone.hauteur * 0.5
    cases = tuple(Case(zone.x0, milieu, zone.x1, zone.y1).grille(1, 3)[0])
    tableau_case, cable_case = Case(zone.x0, zone.y0, zone.x1, milieu).grille(
        1, 2, poids=[1, 2])[0]
    corps, couvercle = m.piece("Boîte étanche 1"), m.piece("Couvercle 1")
    marges = (24, 26, 8, 6)
    vues = [
        ("couvercle", projeter([couvercle.forme], FACE), "Couvercle, vu du côté protégé"),
        ("fond", projeter([corps.forme], FACE), "Fond, vu par la boîte ouverte"),
        ("dessous", projeter([corps.forme, couvercle.forme], DESSOUS),
         "Dessous, couvercle en haut"),
    ]
    n = _echelle_commune(((v, case) for (_, v, _), case in zip(vues, cases)), marges)
    for (face, vue, titre), case in zip(vues, cases):
        r = planche.placer(vue, case, marges=marges, echelle=n)
        percages = [x for x in m.percages_boitier if x.face == face]
        x0, h0, _, _ = origine_percage(m, percages[0])
        if face == "dessous":
            # u = x, v = -y : la face du couvercle (y le plus petit) est en haut.
            positions = [(x.x_mm, -x.h_mm) for x in percages]
            r.chaine([x0] + [u for u, _ in positions], r.v0, -8)
            r.chaine([-h0] + [v for _, v in positions], r.u0, -8, verticale=True)
        else:
            positions = [(x.x_mm, x.h_mm) for x in percages]
            r.chaine([x0] + [u for u, _ in positions], r.v0, -8)
            r.chaine([h0] + [v for _, v in positions], r.u0, -8, verticale=True)
        for percage, (u, v) in zip(percages, positions):
            x, y = r.p(u, v)
            decalage = percage.diametre_mm / 2 / r.echelle + 0.8
            decalage_v = decalage + percage.course_mm / r.echelle
            planche.page.texte(x + decalage, y + decalage_v, f"Ø {mm(percage.diametre_mm)}",
                               taille=2.0)
        r.titre(titre, f"1:{n}", ecart=19)

    lignes = []
    for x in m.percages_boitier:
        x0, h0, _, _ = origine_percage(m, x)
        lignes.append((x.nom, FACES[x.face], mm(x.x_mm - x0), mm(x.h_mm - h0),
                       f"Ø {mm(x.diametre_mm)}" + (f" × {mm(x.diametre_mm + x.course_mm)}"
                                                   if x.course_mm else ""), x.etancheite))
    xt, yt = tableau_case.x0 + 4, tableau_case.y1 - 6
    planche.page.texte(xt, yt, "Perçages", taille=3.0, gras=True)
    planche.tableau(xt, yt - 3, ("Perçage", "Face", "x", "z ou y", "Ø", "Refermé par"), lignes,
                    (36, 17, 12, 13, 14, 34), taille=2.1)
    _cable(c, planche, cable_case)
    planche.notes(planche.bandeau(), [
        f"Boîte Gewiss {m.boite.reference} ({m.boite.largeur} × {m.boite.hauteur} × "
        f"{m.boite.profondeur} mm dehors), {m.boite.indice} : chaque trou est refermé par la pièce du "
        "tableau, aucun autre n’est percé.",
        "x depuis le bord gauche de la pièce percée (la boîte, ou son couvercle, plus large), vue du côté "
        "protégé ; z depuis son bas ; sur le dessous, y depuis le bord ouvert de la boîte.",
        "Presse-étoupes M16 : le câble du bus (12 V, 0 V, A, B) et la rallonge des capteurs. "
        "Ils sont dessous pour que l’eau ne remonte pas le long des câbles jusque dans la boîte.",
        f"Câble du bus (recommandation de pose) : une boucle d’égouttage sous son "
        f"presse-étoupe, creux {mm(BOUCLE)} mm plus bas (le point le plus bas du câble, "
        f"l’eau goutte là), puis le long du capot et du montant côté rangement, et contre le "
        f"mur au-delà du montant ; une attache tous les {mm(PAS_ATTACHES)} mm au plus, sans "
        f"percer le capot. Jamais devant le passage.",
        f"Le passage de l’arbre est une lumière : deux trous Ø {mm(ARBRE + 1)}, l’un "
        f"{mm(DEBATTEMENT_DEBRAYAGE)} mm au-dessus de l’autre (z donne celui du bas), et la matière limée "
        "entre eux. Le joint à lèvre, dehors, la couvre toujours. La boîte tient au "
        "U du haut par le support du boîtier (planche 3/6), vissée contre son fond ; la "
        "platine tient sur les plots du fond (planche 6/6). Toute la visserie est cotée sur la planche 5/6.",
    ], titre="Notes", taille=2.1)
    return planche


def _fleche(r: Repere, a, b, taille: float = 2.2) -> None:
    """Une flèche pleine au bout b du segment a → b (points du modèle)."""
    (xa, ya), (xb, yb) = r.p(*a), r.p(*b)
    longueur = max(((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5, 1e-9)
    ux, uy = (xb - xa) / longueur, (yb - ya) / longueur
    r.page.plein([(xb + ux * taille, yb + uy * taille),
                  (xb - uy * taille / 2, yb + ux * taille / 2),
                  (xb + uy * taille / 2, yb - ux * taille / 2)])


def _cable(c: Contexte, planche: Planche, case: Case) -> None:
    """La porte fermée vue du côté protégé et, par-dessus, le chemin du câble
    du bus : boucle sous le presse-étoupe, attaches le long du capot et du
    montant côté rangement, puis le mur ; le passage nommé, pour voir que le
    câble n’y passe pas."""
    m, p = c.modele, c.p
    chemin: CheminCable = chemin_cable_bus(m)
    r = planche.placer(projeter(formes(m.pieces), FACE), case, marges=(8, 22, 8, 4))
    a_plat = [(x, z) for x, _, z in chemin.points]
    sans_doublon = [q for q, suivant in zip(a_plat, a_plat[1:] + [None]) if q != suivant]
    r.ligne(sans_doublon, epaisseur=0.7)
    _fleche(r, sans_doublon[-2], sans_doublon[-1])
    for x, _, z in chemin.attaches:
        u, v = r.p(x, z)
        r.page.trait([(u - 1.0, v - 1.0), (u + 1.0, v + 1.0)], epaisseur=0.35)
        r.page.trait([(u - 1.0, v + 1.0), (u + 1.0, v - 1.0)], epaisseur=0.35)
    droite = p.cote_rangement == "droite"
    ancre = "gauche" if droite else "droite"
    sens = 1 if droite else -1
    u, v = r.p(chemin.creux[0], chemin.creux[2])
    r.page.texte(u, v - 3.2, "boucle d’égouttage", taille=1.9, ancre="centre")
    u, v = r.p(chemin.bout[0], chemin.bout[2])
    r.page.texte(u + sens * 2.5, v - 1.5, "vers le contrôleur", taille=1.9, ancre=ancre)
    u, v = r.p(chemin.coin[0], chemin.coin[2])
    r.page.texte(u + sens * 2.5, v + 1.5, "le long du mur", taille=1.9, ancre=ancre)
    u, v = r.p(p.largeur / 2, p.hauteur / 2)
    r.page.texte(u, v, "passage", taille=2.4, ancre="centre", gras=True)
    r.titre("Chemin du câble du bus", f"1:{r.echelle} ; vue du côté protégé ; "
            "× : une attache", ecart=13)


# --- 5 Positions de pose ------------------------------------------------------

TAILLE_POSE = 1.7  # mm : le texte du tableau des positions de pose
COLONNES_POSE = 3


def lignes_pose(modele: Modele) -> list[tuple[str, str]]:
    """(« 4.2-3 », texte) : chaque cote de la notice, sous-étape par
    sous-étape, numérotée comme sur son image."""
    from porte.notice import poser

    return [(f"{x.numero}.{x.sous}-{n}", cote.ligne)
            for x in poser(modele) for n, cote in enumerate(x.cotes, 1)]


def _pose(c: Contexte) -> Planche:
    planche = c.planche("5-pose")
    zone = planche.zone()
    pas = TAILLE_POSE * 1.5
    largeur = zone.largeur / COLONNES_POSE
    repere = 12
    colonne, x, y = 0, zone.x0, zone.y1 - 3
    planche.page.texte(x, y, "Positions de pose : les cotes de la notice « Monter la porte »",
                       taille=2.8, gras=True)
    y -= 6
    for etiquette, texte in lignes_pose(c.modele):
        morceaux = couper_lignes(texte, largeur - repere - 4, TAILLE_POSE)
        if y - pas * len(morceaux) < zone.y0:
            colonne += 1
            if colonne >= COLONNES_POSE:
                raise ValueError("planche 5 : trop de cotes pour trois colonnes")
            x, y = zone.x0 + colonne * largeur, zone.y1 - 9
        planche.page.texte(x, y, etiquette, taille=TAILLE_POSE, gras=True)
        for morceau in morceaux:
            planche.page.texte(x + repere, y, morceau, taille=TAILLE_POSE)
            y -= pas
        y -= pas * 0.25
    planche.notes(planche.bandeau(), [
        "Chaque ligne est une cote de la notice : « 4.2-3 » est la cote 3 de l’image de la "
        "sous-étape 4.2. Cotes en mm, mesurées depuis un bord ou un repère visible de la pièce "
        "déjà posée (bord, bout, haut, bas, milieu) ; gauche et droite vus du côté protégé, "
        "avant = côté protégé.",
        "Équerres : 30 mm coupés dans la cornière 30 × 30 × 3, deux rivets Ø 4,8 dans chaque "
        "aile ; derrière le U, l’aile contre le montant ou la cloison est recoupée à 20 mm.",
    ], titre="Notes", taille=2.1)
    return planche


# --- 6 Débrayage ---------------------------------------------------------------


def _trous_debrayage(c: Contexte) -> dict[str, list[tuple[str, tuple[float, float], str]]]:
    """Les trous des tôles du débrayage : par pièce, (nom, (u, v), Ø ou
    largeur × longueur), en cotes dans la boîte, au repos."""
    m = c.modele.mecanisme
    u, v = m.axe
    queue, (g0, g1), (t0, t1) = (u - D.LEVIER_QUEUE, v), m.lumiere_guide, m.lumiere

    def lumiere(largeur, a, b):
        return f"{mm(largeur)} × {mm(round(largeur + math.dist(a, b), 1))}"

    moyeu = [(f"Moyeu {i}", p, f"Ø {mm(D.TROU_M3)}") for i, p in enumerate(D.points_moyeu(m, 0), 1)]
    milieu_guide = (g0[0], (g0[1] + g1[1]) / 2)
    return {
        "Levier de débrayage 1": [("Axe", (u, v), f"Ø {mm(D.TROU_AXE_TOLE)}"),
                                  ("Ressort", queue, f"Ø {mm(D.TROU_RESSORT)}"), *moyeu],
        "Manivelle 1": [("Axe", (u, v), f"Ø {mm(D.TROU_AXE_TOLE)}"),
                        ("Téton", m.teton(0), f"Ø {mm(D.TROU_M4)}"), *moyeu],
        "Berceau du moteur 1": [
            ("Pivot", m.pivot, f"Ø {mm(D.TROU_M4)}"),
            ("Sortie du moteur", (m.u_arbre, m.v_arbre), f"Ø {mm(D.TROU_ARBRE_BERCEAU)}"),
            *((f"Vis du moteur {i}", p, f"Ø {mm(D.TROU_M3)}") for i, p in enumerate(m.vis_moteur, 1)),
            ("Lumière du guidage (debout), milieu", milieu_guide, lumiere(D.LUMIERE_GUIDE, g0, g1)),
            ("Lumière du téton (couchée), milieu", ((t0[0] + t1[0]) / 2, t0[1]),
             lumiere(D.TETON + 0.2, t0, t1))],
        "Platine moteur 1": [
            ("Pivot", m.pivot, f"Ø {mm(D.TROU_M4)}"), ("Guidage", m.guide, f"Ø {mm(D.TROU_M4)}"),
            ("Bout de l’axe du levier", m.axe, f"Ø {mm(D.TROU_AXE_PLATINE)}"),
            *((f"Contact {i}", p, f"Ø {mm(D.TROU_M3)}") for i, p in enumerate(m.trous_contact, 1)),
            *((f"Vis dans la boîte {i}", (x + COUVERCLE_DEDANS[0] / 2, z + COUVERCLE_DEDANS[1] / 2),
               f"Ø {mm(PERCAGE_M3)}") for i, (x, z) in enumerate(PLOTS_PLATINE, 1))],
    }


def _debrayage(c: Contexte) -> Planche:
    """Le mécanisme embrayé et débrayé, puis chaque tôle à découper, ses bords
    et ses trous cotés depuis son coin bas gauche."""
    planche = c.planche("6-debrayage")
    m, meca = c.modele, c.modele.mecanisme
    coffret = m.piece("Boîte étanche 1").forme.BoundBox
    gauche = c.p.cote_rangement == "gauche"

    def place(u, v):  # des cotes dans la boîte au modèle
        x = coffret.XMax - COIN[0] - u if gauche else coffret.XMin + COIN[0] + u
        return x, coffret.ZMin + COIN[1] + v

    (haut,), (bas,) = planche.zone().grille(2, 1)
    mecanisme, levier, manivelle, patte, pli = haut.grille(1, 5, poids=[95, 125, 55, 73, 36])[0]
    (embraye,), (debraye,) = mecanisme.grille(2, 1)
    berceau, platine, tableau = bas.grille(1, 3, poids=[108, 144, 132])[0]

    # Le mécanisme, vu du côté protégé, couvercle et électronique retirés.
    noms = ("Berceau du moteur 1", "Moteur 1", "Manivelle 1", "Contact débrayée 1", "Pignon 1")
    leve = construire(c.p, debrayage=1.0)
    b = c.boite("Berceau du moteur 1", "Contact débrayée 1", "Pignon 1", "Manivelle 1")
    for modele, case, titre in ((m, embraye, "Embrayé : le pignon engrène"),
                                (leve, debraye, "Débrayé : levier levé")):
        cremaillere = modele.piece("Crémaillère 1").forme
        vues = [modele.piece(n).forme for n in noms] + [cremaillere.common(
            _pave(b.XMin - 2, b.XMax + 2, -500, 500, b.ZMin - 40, b.ZMax + 40))]
        r = planche.placer(projeter(vues, FACE), case, marges=(5, 18, 5, 4))
        ecart = modele.piece("Pignon 1").forme.BoundBox.ZMin - cremaillere.BoundBox.ZMax
        r.titre(titre, f"1:{r.echelle} ; pignon {mm(abs(round(ecart, 1)))} mm "
                f"{'au-dessus des' if ecart > 0 else 'dans les'} dents", ecart=10)

    trous = _trous_debrayage(c)
    lignes = []
    for nom, case, titre, epaisseur in (
            ("Levier de débrayage 1", levier, "Levier", D.LEVIER_EP),
            ("Manivelle 1", manivelle, "Manivelle", D.MANIVELLE_EP),
            ("Berceau du moteur 1", berceau, "Berceau du moteur", D.BERCEAU_EP),
            ("Platine moteur 1", platine, "Platine", PLATINE_EP)):
        forme = m.piece(nom).forme
        bp = forme.BoundBox
        r = planche.placer(projeter([forme], FACE), case, marges=(14, 26, 8, 6))
        r.cote((bp.XMin, bp.ZMin), (bp.XMax, bp.ZMin), -6)
        r.cote((bp.XMin, bp.ZMin), (bp.XMin, bp.ZMax), -6)
        r.titre(titre, f"1:{r.echelle} ; tôle 5754, {mm(epaisseur)} mm", ecart=16)
        for i, (quoi, point, diametre) in enumerate(trous[nom], 1):
            x, z = place(*point)
            lignes.append((titre if i == 1 else "", str(i), quoi, mm(round(x - bp.XMin, 1)),
                           mm(round(z - bp.ZMin, 1)), diametre))
            px, py = r.p(x, z)
            planche.page.texte(px + 1.2, py + 1.2, str(i), taille=1.8, gras=True)

    forme = m.piece("Patte du ressort 1").forme
    bp = forme.BoundBox
    r = planche.placer(projeter([forme], FACE), patte, marges=(14, 26, 6, 6))
    r.cote((bp.XMin, bp.ZMin), (bp.XMax, bp.ZMin), -6)
    r.cote((bp.XMin, bp.ZMin), (bp.XMin, bp.ZMax), -6)
    r.titre("Patte du ressort", f"1:{r.echelle} ; tôle {mm(D.PATTE_EP)} mm", ecart=16)
    r = planche.placer(projeter([forme], DROITE), pli, marges=(4, 26, 8, 6))
    r.cote((bp.YMin, bp.ZMin), (bp.YMax, bp.ZMin), -6)
    r.titre("De côté", f"1:{r.echelle}", ecart=16)
    x, z = place(*meca.axe)
    lignes.append(("Patte du ressort", "1", "Presse-étoupe", mm(round(x - bp.XMin, 1)),
                   mm(round(z - bp.ZMin, 1)), f"Ø {mm(D.PERCAGE_LEVIER)}"))
    x, _ = place(meca.axe[0] - D.LEVIER_QUEUE, 0)
    lignes.append(("", "2", f"Ressort : dans le pli, à {mm(D.TROU_PLI)} mm du bord libre",
                   mm(round(x - bp.XMin, 1)), "", f"Ø {mm(D.TROU_RESSORT)}"))

    x, y = tableau.x0 + 4, tableau.y1 - 4
    planche.page.texte(x, y, "Trous des tôles", taille=2.8, gras=True)
    planche.tableau(x, y - 2.5, ("Pièce", "N°", "Trou", "x", "z", "Ø"), lignes,
                    (25, 6, 54, 11, 11, 18), taille=1.75)

    u0, u1, v0, v1 = meca.fenetre
    bp = m.piece("Platine moteur 1").forme.BoundBox
    xs = sorted(place(u, 0)[0] - bp.XMin for u in (u0, u1))
    zs = [place(0, v)[1] - bp.ZMin for v in (v0, v1)]
    cb = meca.contour_berceau
    cx, cz = (c - JEU_COLONNE for c in COLONNES_CORPS)
    haut_, bas_ = (f"{mm(round(PLATINE_DEMI - cx, 1))} × {mm(round(z, 1))}"
                   for z in (PLATINE_HAUT - cz, -cz - PLATINE_BAS))
    presses = f"{mm(PLATINE_DEMI - ENCOCHE_PRESSES[0])} × {mm(ENCOCHE_PRESSES[1] - PLATINE_BAS)}"
    coins = (f"les deux du haut {haut_} ; en bas {bas_}, et {presses} côté presse-étoupes "
             f"({'à gauche' if gauche else 'à droite'})")
    planche.notes(planche.bandeau(), [
        "x et z depuis le coin bas gauche de chaque tôle, vue du côté protégé. Bords ébavurés.",
        f"Platine : fenêtre de x = {mm(xs[0])} à {mm(xs[1])} et de z = {mm(zs[0])} à {mm(zs[1])} ; les "
        "trous des entretoises se percent en présentant les cartes (planche 5/6). Coins coupés (largeur × "
        f"hauteur) : {coins}.",
        f"Berceau : {mm(cb['haut'] - cb['bas'])} mm de haut sur {mm(cb['coude'] - cb['gauche'])} mm du côté "
        f"du pivot, puis {mm(cb['oreille'] - cb['bas'])} mm. Levier : barre de {mm(D.LEVIER_LARGEUR)} mm à "
        f"bouts ronds, disque Ø {mm(2 * D.LEVIER_DISQUE)} autour de l’axe. Manivelle : disque "
        f"Ø {mm(2 * D.MANIVELLE_DISQUE)}, bout R {mm(D.MANIVELLE_BOUT)} autour du téton.",
        f"Axe : rond inox Ø {mm(D.AXE)}, {mm(m.piece('Axe du levier 1').longueur_mm)} mm, coupé dans la même "
        f"barre que l’arbre ({mm(m.piece('Arbre 1').longueur_mm)} mm).",
        f"Le levier se lève de {round(math.degrees(meca.levier_leve))}°, le berceau pivote de "
        f"{mm(round(math.degrees(meca.berceau_leve), 1))}°. Le ressort s’allonge de "
        f"{mm(round(meca.longueur_ressort(0), 1))} à {mm(round(meca.longueur_ressort(meca.levier_leve), 1))} "
        f"mm. Contact : lame coupée à {mm(D.LAME_COUPEE)} mm de sa charnière.",
    ], titre="Débrayage", taille=1.9)
    return planche


_CONSTRUCTEURS = {
    "1-ensemble": _ensemble,
    "2-vantail": _vantail,
    "3-cadre": _cadre,
    "4-boitier": _boitier,
    "5-pose": _pose,
    "6-debrayage": _debrayage,
}


def dessiner_planches(modele: Modele, prereglage: str) -> dict[str, Planche]:
    """Les six planches du préréglage, dans l’ordre de PLANCHES : chacune
    s’écrit en PDF (octets) et en aperçu SVG (svg), que montre la page Plans."""
    contexte = Contexte(modele, prereglage)
    return {cle: _CONSTRUCTEURS[cle](contexte) for cle in PLANCHES}


def planches(modele: Modele, prereglage: str) -> dict[str, bytes]:
    """Les PDF des six planches du préréglage, dans l’ordre de PLANCHES."""
    return {cle: p.octets() for cle, p in dessiner_planches(modele, prereglage).items()}
