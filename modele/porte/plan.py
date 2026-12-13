"""Le plan d’une carte, en SVG : ses trous repérés (colonnes en
lettres, rangées en chiffres), ses composants à leurs cotes et les fils à
souder, numérotés. Vu du côté des composants."""

from __future__ import annotations

import math

from porte.carte import Cylindre, Liaison, Plaque, emprise, nom_colonne

TROU = "#ced4da"
CARTE_FOND = "#f4fce3"
CARTE_TRAIT = "#5c940d"
POSEE, POSEE_FOND = "#868e96", "#f1f3f5"
ETAPE, ETAPE_FOND = "#d9480f", "#fff4e6"
# Une couleur par fil, assez sombre pour se lire sur la carte.
FILS = ("#c92a2a", "#1864ab", "#2b8a3e", "#862e9c", "#e67700", "#0b7285", "#a61e4d", "#364fc7")
RAYON_NUMERO = 7.5


def _n(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}"


def _texte(x, y, texte, corps, couleur, gras=False, halo=False) -> str:
    """Un texte centré ; `halo` le détache de ce qu’il recouvre par un liseré blanc."""
    if halo:
        blanc = _texte(x, y, texte, corps, "#ffffff", gras).replace(
            "<text ", '<text stroke="#ffffff" stroke-width="2.5" stroke-linejoin="round" ')
        return blanc + _texte(x, y, texte, corps, couleur, gras)
    graisse = ' font-weight="700"' if gras else ""
    return (f'<text x="{_n(x)}" y="{_n(y)}" text-anchor="middle" dominant-baseline="middle" '
            f'font-size="{corps}"{graisse} fill="{couleur}">{texte}</text>')


def _etiquette(c) -> str:
    return c.etiquette.replace("cellule ", "") or c.reference


def _au_dos(plaque: Plaque, c) -> bool:
    """Une pièce à souder au dos d’un circuit imprimé : son contour se voit à
    travers celles du dessus."""
    return plaque.imprimee and c not in plaque.soudes and c.emprise.h1 <= 0


def dessiner(plaque: Plaque, posees: set[str], nouvelles: set[str], liaisons: list[Liaison],
             cadre: tuple[float, float, float, float]) -> list[str]:
    """La carte dans le cadre (x0, y0, x1, y1, px) : en gris les composants déjà
    posés, en orange ceux de la sous-étape, en couleur ses fils."""
    x0, y0, x1, y1 = cadre
    bande = 16  # px : les repères des colonnes et des rangées
    echelle = min((x1 - x0 - 2 * bande) / plaque.largeur, (y1 - y0 - 2 * bande) / plaque.hauteur)
    gx = x0 + bande
    gy = y0 + bande + ((y1 - y0 - 2 * bande) - plaque.hauteur * echelle) / 2

    def place(x, y):
        return gx + x * echelle, gy + (plaque.hauteur - y) * echelle

    bas = gy + plaque.hauteur * echelle
    droite = gx + plaque.largeur * echelle
    neuve = plaque.nom in nouvelles
    lignes = ['<g class="plan" font-family="sans-serif">',
              f'<g class="{"etape" if neuve else "posee"}">',
              f'<rect x="{_n(gx)}" y="{_n(gy)}" width="{_n(plaque.largeur * echelle)}" '
              f'height="{_n(plaque.hauteur * echelle)}" fill="{CARTE_FOND}" '
              f'stroke="{ETAPE if neuve else CARTE_TRAIT}" stroke-width="1.6"/>']
    for x, y in plaque.vis:
        px, py = place(x, y)
        lignes.append(f'<circle cx="{_n(px)}" cy="{_n(py)}" r="{_n(1.6 * echelle)}" fill="#ffffff" '
                      f'stroke="{CARTE_TRAIT}" stroke-width="1"/>')
    lignes.append("</g>")
    lignes.append(f'<g class="trous" fill="{TROU}">')
    vis = [place(*v) for v in plaque.vis]
    for c in range(plaque.colonnes):
        for r in range(plaque.rangees):
            px, py = place(*plaque.xy(c, r))
            if all(math.dist((px, py), v) > 3 * echelle for v in vis):
                lignes.append(f'<circle cx="{_n(px)}" cy="{_n(py)}" r="1.3"/>')
    lignes.append("</g>")
    for c in range(plaque.colonnes):
        px, _ = place(*plaque.xy(c, 0))
        for y in (gy - 8, bas + 8):
            lignes.append(_texte(px, y, nom_colonne(c), 8.5, "#495057"))
    for r in range(plaque.rangees):
        _, py = place(*plaque.xy(0, r))
        for x in (gx - 8, droite + 8):
            lignes.append(_texte(x, py, str(r + 1), 8.5, "#495057"))

    # Du plus bas au plus haut : le DevKitC-1 recouvre les pièces posées sous lui,
    # dessiné sans fond pour les laisser voir.
    # Ce que le fabricant a soudé arrive avec la carte : posé quand elle l’est.
    soudes = set(plaque.soudes)
    composants = sorted((*plaque.soudes, *(c for c in plaque.composants if c.nom in posees | nouvelles)),
                        key=lambda c: (c.nom in nouvelles, _au_dos(plaque, c), c.emprise.h0))
    etiquettes = []
    for c in composants:
        neuf = neuve if c in soudes else c.nom in nouvelles
        trait, fond = (ETAPE, ETAPE_FOND) if neuf else (POSEE, POSEE_FOND)
        dessous = c.emprise.h1 <= 0
        leve = c.emprise.h0 >= 8
        lignes.append(f'<g class="{"etape" if neuf else "posee"}" fill="{"none" if leve or dessous else fond}" '
                      f'stroke="{trait}" stroke-width="1.2"'
                      + (' stroke-dasharray="3 2"' if dessous else "") + ">")
        corps = c.corps[:2] if leve else c.corps[:1] + c.corps[2:]
        for forme in corps:
            e = emprise(forme)
            (ax, ay), (bx, by) = place(e.x0, e.y1), place(e.x1, e.y0)
            if isinstance(forme, Cylindre) and forme.axe == "h":
                lignes.append(f'<circle cx="{_n((ax + bx) / 2)}" cy="{_n((ay + by) / 2)}" '
                              f'r="{_n(forme.diametre / 2 * echelle)}"/>')
            else:
                lignes.append(f'<rect x="{_n(ax)}" y="{_n(ay)}" width="{_n(bx - ax)}" '
                              f'height="{_n(by - ay)}" rx="1.5"/>')
        lignes.append("</g>")
        for numero, p in c.broches:
            px, py = place(p.x, p.y)
            lignes.append(f'<circle cx="{_n(px)}" cy="{_n(py)}" r="2.2" fill="{trait}"/>')
            if plaque.imprimee:  # le nom imprimé à côté de la borne
                if p.lieu:
                    etiquettes.append(_texte(px, py - 10, p.lieu, 9, trait, True, halo=True))
            elif c.designation == "Bornier":
                # du côté du bord de la carte, là où entre le fil
                e = c.emprise
                if e.x1 - e.x0 > e.y1 - e.y0:
                    etiquettes.append(_texte(px, py - 10, numero, 8, trait, True))
                else:
                    etiquettes.append(_texte(px - 10, py, numero, 8, trait, True))
        e = c.emprise
        cx, cy = place((e.x0 + e.x1) / 2, (e.y0 + e.y1) / 2)
        if c.designation == "Bornier" and plaque.imprimee:
            (_, a), (_, b) = c.broches[:2]
            if a.y == b.y:
                cy += 16
            else:
                cx += 24
        elif c.designation == "Bornier":
            if e.x1 - e.x0 > e.y1 - e.y0:
                cy += 13
            else:
                cx += 12
        if leve:
            cy += 14
        elif dessous and not plaque.imprimee:
            cy += 18
        petit = min(e.x1 - e.x0, e.y1 - e.y0) < 4
        etiquettes.append(_texte(cx, cy, _etiquette(c), 9 if petit else 12, trait, True, halo=True))

    lignes += etiquettes
    numeros: list[tuple[float, float]] = []
    for i, l in enumerate(liaisons, 1):
        if not l.points:
            continue
        couleur = FILS[(i - 1) % len(FILS)]
        points = [place(p.x, p.y) for p in l.points]
        lignes.append(f'<g class="etape fil" data-numero="{i}">')
        lignes.append(f'<path d="M{" L".join(f"{_n(x)} {_n(y)}" for x, y in points)}" fill="none" '
                      f'stroke="{couleur}" stroke-width="1.8" stroke-linejoin="round" '
                      'stroke-linecap="round"/>')
        lignes += [f'<circle cx="{_n(x)}" cy="{_n(y)}" r="2.8" fill="{couleur}"/>' for x, y in points]
        lignes.append("</g>")
        numeros.append(_place_numero(points, numeros))
    for (i, _), (x, y) in zip(((i, l) for i, l in enumerate(liaisons, 1) if l.points), numeros):
        couleur = FILS[(i - 1) % len(FILS)]
        lignes += [f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{RAYON_NUMERO}" fill="#ffffff" '
                   f'stroke="{couleur}" stroke-width="1.3"/>',
                   _texte(x, y + 0.5, str(i), 9.5, couleur, True)]
    lignes.append("</g>")
    return lignes


def _place_numero(points, pris) -> tuple[float, float]:
    """Le numéro d’un fil, sur un de ses brins, à l’écart des autres numéros."""
    candidats = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        for t in (0.5, 0.3, 0.7, 0.15, 0.85):
            candidats.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    if not pris:
        return candidats[0]
    libre = [c for c in candidats if min(math.dist(c, p) for p in pris) > 2 * RAYON_NUMERO + 2]
    return libre[0] if libre else max(candidats, key=lambda c: min(math.dist(c, p) for p in pris))
