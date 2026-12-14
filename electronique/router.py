"""Trace les pistes que ``commandee.py`` et ``nue.py`` ne dessinent pas. Se lance à la main, sur un poste.

    modele/.venv/bin/python electronique/router.py [principale|reserve|nue-principale|nue-reserve]

À relancer quand une pièce ou une piste de puissance bouge. Le résultat va dans
``<dossier>/<nom>.pistes.json``, qui est versionné : la CI ne route rien, elle
vérifie avec le DRC de KiCad, seul juge du résultat.

La méthode : une grille de 0,25 mm sur les deux faces, le plus court chemin (A*)
pour chaque liaison, une traversée coûtant quelques millimètres. Deux réseaux
peuvent d’abord se disputer un passage ; chaque tour le rend plus cher, jusqu’à
ce que l’un des deux en prenne un autre (« negotiated congestion », l’algorithme
de PathFinder). Demande numpy, que le modèle installe déjà.
"""

from __future__ import annotations

import heapq
import json
import math
import sys

import numpy as np

import pcb
import nue
from commandee import CIRCUITS as COMMANDES, Circuit

CIRCUITS = (*COMMANDES, *nue.CIRCUITS)

G = 0.25                 # pas de la grille (mm)
COUCHES = ("F.Cu", "B.Cu")
COUT_TRAVERSEE = 14.0    # en pas de grille
TOURS = 60
TETE_DE_VIS = 3.0        # rayon sans piste autour d’un trou de fixation
MARGE_PISTE, MARGE_PASTILLE = 0.04, 0.012

# Les deux fils de mesure du shunt partent de ses pastilles, pas de la piste du
# moteur : la chute dans le cuivre fausserait le courant lu.
MESURES = {"principale": ((("U3", "7"), ("R24", "1")), (("U3", "8"), ("R24", "2")))}


class Grille:
    def __init__(self, circuit: Circuit):
        self.c = circuit
        self.nx, self.ny = round(circuit.largeur / G) + 1, round(circuit.hauteur / G) + 1
        self.n = self.nx * self.ny
        self.x, self.y = np.arange(self.nx) * G, np.arange(self.ny) * G

    def _fenetre(self, x0, y0, x1, y1):
        i0, i1 = max(0, math.floor(x0 / G)), min(self.nx, math.ceil(x1 / G) + 1)
        j0, j1 = max(0, math.floor(y0 / G)), min(self.ny, math.ceil(y1 / G) + 1)
        return slice(j0, j1), slice(i0, i1)

    def rectangle(self, masque, x, y, dx, dy, d, valeur=1):
        """Les nœuds à moins de ``d`` d’un rectangle centré, demi-côtés ``dx``, ``dy``."""
        f = self._fenetre(x - dx - d, y - dy - d, x + dx + d, y + dy + d)
        ok = (np.abs(self.x[f[1]] - x)[None, :] < dx + d - 1e-9) & (np.abs(self.y[f[0]] - y)[:, None] < dy + d - 1e-9)
        masque[f] += ok * valeur

    def segment(self, masque, a, b, d, valeur=1):
        f = self._fenetre(min(a[0], b[0]) - d, min(a[1], b[1]) - d, max(a[0], b[0]) + d, max(a[1], b[1]) + d)
        px, py = self.x[f[1]][None, :] - a[0], self.y[f[0]][:, None] - a[1]
        ux, uy = b[0] - a[0], b[1] - a[1]
        l2 = ux * ux + uy * uy
        t = np.clip((px * ux + py * uy) / l2, 0, 1) if l2 else 0
        masque[f] += (np.hypot(px - t * ux, py - t * uy) < d - 1e-9) * valeur


class Routeur:
    def __init__(self, circuit: Circuit):
        self.c, self.g = circuit, Grille(circuit)
        self.pastilles = list(pcb.pastilles_posees(circuit))
        self.largeurs = pcb.LARGEURS[circuit.nom]
        self.demis = sorted({pcb.PISTE_FINE / 2, *(l / 2 for l in self.largeurs.values())})
        self.r_via = pcb.TRAVERSEE[0] / 2
        forme = (2, self.g.ny, self.g.nx)
        self.occupe = {r: np.zeros(forme, np.int16) for r in [*self.demis, self.r_via]}
        self.histoire = np.zeros(forme, np.float32)
        self.trace: dict[str, list] = {}

    # --- Ce qui ne bouge pas -------------------------------------------------------

    def obstacles(self, reseau: str, r: float, via: bool, evite_soi=(), sauf=None) -> np.ndarray:
        """Les nœuds interdits au centre d’une piste (ou d’une traversée) de rayon ``r``."""
        g, c = self.g, self.c
        m = np.zeros((2, g.ny, g.nx), np.int16)
        d = r + pcb.ISOLEMENT
        bord = pcb.BORD + r
        hors = ((g.x < bord) | (g.x > c.largeur - bord))[None, :] | ((g.y < bord) | (g.y > c.hauteur - bord))[:, None]
        m += hors
        for face in (0, 1):
            for x, y in c.vis:
                g.segment(m[face], (x, y), (x, y), TETE_DE_VIS + r)
            for x0, y0, x1, y1 in c.sans_cuivre:
                g.rectangle(m[face], (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, r + 0.02)
            for q in self.pastilles:
                if COUCHES[face] not in q.faces:
                    continue
                if q.reseau != reseau or reseau in evite_soi and q.cle not in sauf:
                    g.rectangle(m[face], q.x, q.y, q.dx, q.dy, d + MARGE_PASTILLE)
                elif via:  # pas de trou dans une pastille : il boirait la soudure
                    g.rectangle(m[face], q.x, q.y, q.dx, q.dy, r + 0.05)
            for p in c.pistes:
                if p.couche == COUCHES[face] and (p.reseau != reseau or reseau in evite_soi):
                    for a, b in zip(p.points, p.points[1:]):
                        g.segment(m[face], a, b, p.largeur / 2 + d + MARGE_PISTE)
            for t in c.traversees:
                if t.reseau != reseau or reseau in evite_soi:
                    g.segment(m[face], (t.x, t.y), (t.x, t.y), t.diametre / 2 + d + MARGE_PISTE)
                elif via:
                    g.segment(m[face], (t.x, t.y), (t.x, t.y), t.diametre / 2 + r + 0.1)
        return m > 0

    def ilots(self, reseau: str) -> list[np.ndarray]:
        """Le cuivre déjà en place d’un réseau, en groupes de nœuds reliés entre eux."""
        g = self.g
        morceaux = []
        for q in self.pastilles:
            if q.reseau == reseau:
                m = np.zeros((2, g.ny, g.nx), np.int16)
                for face in map(COUCHES.index, sorted(q.faces)):
                    g.rectangle(m[face], q.x, q.y, q.dx, q.dy, -0.05)
                morceaux.append(m > 0)
        for p in self.c.pistes:
            if p.reseau == reseau:
                m = np.zeros((2, g.ny, g.nx), np.int16)
                for a, b in zip(p.points, p.points[1:]):
                    g.segment(m[COUCHES.index(p.couche)], a, b, p.largeur / 2 - 0.02)
                morceaux.append(m > 0)
        for t in self.c.traversees:
            if t.reseau == reseau:
                m = np.zeros((2, g.ny, g.nx), np.int16)
                for face in (0, 1):
                    g.segment(m[face], (t.x, t.y), (t.x, t.y), t.diametre / 2)
                morceaux.append(m > 0)
        groupes: list[np.ndarray] = []
        for m in morceaux:
            touche = [h for h in groupes if (h & m).any()]
            groupes = [h for h in groupes if not any(h is t for t in touche)]
            for h in touche:
                m = m | h
            groupes.append(m)
        return groupes

    # --- Un chemin -------------------------------------------------------------------

    def chemin(self, depart, arrivee, interdit, interdit_via, cout, cout_via):
        """A* du groupe ``depart`` au groupe ``arrivee`` ; la liste des nœuds, ou None."""
        nx, n = self.g.nx, self.g.n
        depart, arrivee = depart & ~interdit, arrivee & ~interdit
        if not depart.any() or not arrivee.any():
            return None
        but, bloque = arrivee.ravel().tolist(), interdit.ravel().tolist()
        bloque_via = interdit_via.any(axis=0).ravel().tolist()
        c, cv = cout.ravel().tolist(), cout_via.sum(axis=0).ravel().tolist()
        _, js, is_ = np.nonzero(arrivee)
        i0, i1, j0, j1 = int(is_.min()), int(is_.max()), int(js.min()), int(js.max())

        def reste(v):
            j, i = divmod(v % n, nx)
            a = max(i0 - i, 0, i - i1)
            b = max(j0 - j, 0, j - j1)
            return a + b - 0.5857864 * min(a, b)

        pas = ((1, 1.0), (-1, 1.0), (nx, 1.0), (-nx, 1.0), (nx + 1, 1.4142), (nx - 1, 1.4142), (-nx + 1, 1.4142),
               (-nx - 1, 1.4142))
        sources = np.nonzero(depart.ravel())[0].tolist()
        vu = {s: 0.0 for s in sources}
        d_ou: dict[int, int] = {}
        tas = [(reste(s), s) for s in sources]
        heapq.heapify(tas)
        ferme = set()
        while tas:
            _, v = heapq.heappop(tas)
            if v in ferme:
                continue
            ferme.add(v)
            if but[v]:
                route = [v]
                while v in d_ou:
                    v = d_ou[v]
                    route.append(v)
                return route[::-1]
            ici = vu[v]
            for saut, long in pas:
                w = v + saut
                if bloque[w] or w in ferme:
                    continue
                total = ici + long * c[w]
                if total < vu.get(w, 1e18):
                    vu[w], d_ou[w] = total, v
                    heapq.heappush(tas, (total + reste(w), w))
            p = v % n
            if not bloque_via[p]:
                w = v + n if v < n else v - n
                if w not in ferme and not bloque[w]:
                    total = ici + COUT_TRAVERSEE + cv[p]
                    if total < vu.get(w, 1e18):
                        vu[w], d_ou[w] = total, v
                        heapq.heappush(tas, (total + reste(w), w))
        return None

    # --- Un réseau, puis tous ----------------------------------------------------------

    def _noeud(self, v):
        j, i = divmod(v % self.g.n, self.g.nx)
        return v // self.g.n, round(i * G, 4), round(j * G, 4)

    def _axe(self, reseau, face, bout):
        """Le centre de la pastille, ou l’axe de la piste dessinée, où tombe ce bout :
        KiCad ne compte une liaison que si elle va jusque-là."""
        for q in self.pastilles:
            if q.reseau == reseau and COUCHES[face] in q.faces and abs(q.x - bout[0]) <= q.dx and abs(q.y - bout[1]) <= q.dy:
                # Dans une pastille allongée, au droit du bout plutôt qu’au centre.
                if q.dx > q.dy:
                    return round(min(max(bout[0], q.x - q.dx + q.dy), q.x + q.dx - q.dy), 4), q.y
                return q.x, round(min(max(bout[1], q.y - q.dy + q.dx), q.y + q.dy - q.dx), 4)
        for p in self.c.pistes:
            if p.reseau == reseau and p.couche == COUCHES[face]:
                for a, b in zip(p.points, p.points[1:]):
                    ux, uy = b[0] - a[0], b[1] - a[1]
                    s = min(1, max(0, ((bout[0] - a[0]) * ux + (bout[1] - a[1]) * uy) / (ux * ux + uy * uy)))
                    sur = a[0] + s * ux, a[1] + s * uy
                    if math.dist(sur, bout) <= p.largeur / 2:
                        return round(sur[0], 4), round(sur[1], 4)
        return next(((t.x, t.y) for t in self.c.traversees
                     if t.reseau == reseau and math.dist((t.x, t.y), bout) <= t.diametre / 2), None)

    def _marquer(self, trace, valeur):
        for genre, face, r, a, b in trace:
            for demi, m in self.occupe.items():
                d = r + demi + pcb.ISOLEMENT + MARGE_PISTE
                for f in ((0, 1) if genre == "via" else (face,)):
                    self.g.segment(m[f], a, b, d, valeur)

    def _tracer(self, reseau, groupes, r, pression, **options):
        g, trace = self.g, []
        rayons = [r] if r <= pcb.PISTE_FINE / 2 else [r, pcb.PISTE_FINE / 2]
        durs = {k: self.obstacles(reseau, k, False, **options) for k in rayons}
        dur_via = self.obstacles(reseau, self.r_via, True, **options)
        base = 1 + self.histoire
        couts = {k: base + pression * self.occupe[k] for k in rayons}
        cout_via = pression * self.occupe[self.r_via] + self.histoire
        groupes = list(groupes)
        while len(groupes) > 1:
            # Du plus petit groupe au plus proche des autres.
            groupes.sort(key=lambda m: int(m.sum()))
            a = groupes.pop(0)
            autres = np.logical_or.reduce(groupes)
            for k in rayons:
                route = self.chemin(a, autres, durs[k], dur_via, couts[k], cout_via)
                if route:
                    break
            else:
                f, j, i = (int(v[0]) for v in np.nonzero(a))
                raise SystemExit(f"{self.c.nom} : {reseau} enfermé près de ({i * G}, {j * G})")
            pts = [self._noeud(v) for v in route]
            axe_debut, axe_fin = (self._axe(reseau, p[0], p[1:]) for p in (pts[0], pts[-1]))
            if axe_debut and axe_debut != pts[0][1:]:
                trace.append(("piste", pts[0][0], k, axe_debut, pts[0][1:]))
            neuf = np.zeros_like(a)
            for v in route:
                neuf.reshape(-1)[v] = True
            debut = 0
            for q in range(1, len(pts) + 1):
                fini = q == len(pts)
                if not fini and pts[q][0] == pts[q - 1][0]:
                    u, w = pts[debut], pts[q]
                    if q - debut == 1:
                        continue
                    v0 = pts[debut + 1]
                    if abs((v0[1] - u[1]) * (w[2] - pts[q - 1][2]) - (v0[2] - u[2]) * (w[1] - pts[q - 1][1])) < 1e-9:
                        continue
                    trace.append(("piste", u[0], k, u[1:], pts[q - 1][1:]))
                    debut = q - 1
                    continue
                if q - 1 > debut:
                    trace.append(("piste", pts[debut][0], k, pts[debut][1:], pts[q - 1][1:]))
                if not fini:
                    trace.append(("via", 0, self.r_via, pts[q][1:], pts[q][1:]))
                    # Une seconde traversée du même réseau ne se perce pas contre la première.
                    g.segment(dur_via[0], pts[q][1:], pts[q][1:], 0.7, True)
                    debut = q
            if axe_fin and axe_fin != pts[-1][1:]:
                trace.append(("piste", pts[-1][0], k, pts[-1][1:], axe_fin))
            touche = [h for h in groupes if (h & neuf).any()]
            reste = [h for h in groupes if not any(h is t for t in touche)]
            groupes = reste + [np.logical_or.reduce([a, neuf, *touche])]
        return trace

    def router(self):
        travaux = []
        mesures = MESURES.get(self.c.nom, ())
        mesurees = {m[0] for m in mesures}
        for (ref, num), but in mesures:
            reseau = self.c.piece(ref).reseau(num)
            bouts = [(ref, num), but]
            travaux.append((f"mesure {ref}-{num}", reseau, pcb.PISTE_FINE / 2, self._seules(bouts),
                            {"evite_soi": (reseau,), "sauf": bouts}))
        for reseau in sorted({q.reseau for q in self.pastilles if q.reseau}):
            q_mesure = [q for q in self.pastilles if q.cle in mesurees and q.reseau == reseau]
            gardees = self.pastilles
            self.pastilles = [q for q in gardees if q not in q_mesure]
            groupes = self.ilots(reseau)
            self.pastilles = gardees
            if len(groupes) > 1:
                travaux.append((reseau, reseau, self.largeurs.get(reseau, pcb.PISTE_FINE) / 2, groupes, {}))
        # Les courts d’abord, la masse en dernier : le plan la complétera.
        def etendue(t):
            _, js, is_ = np.nonzero(np.logical_or.reduce(t[3]))
            return (t[1] == "GND", int(js.max() - js.min() + is_.max() - is_.min()))
        travaux.sort(key=etendue)

        a_faire, pression = list(travaux), 1.5
        for tour in range(TOURS):
            for cle, reseau, r, groupes, options in a_faire:
                self._marquer(self.trace.pop(cle, []), -1)
                self.trace[cle] = self._tracer(reseau, groupes, r, pression, **options)
                self._marquer(self.trace[cle], 1)
            a_faire = self._en_conflit(travaux)
            print(f"{self.c.nom}, tour {tour + 1} : {len(a_faire)} réseaux en conflit", flush=True)
            if not a_faire:
                return
            pression = min(pression * 1.35, 60)
        raise SystemExit(f"{self.c.nom} : conflits restants : {[t[0] for t in a_faire]}")

    def _seules(self, bouts):
        g, sortie = self.g, []
        for ref, num in bouts:
            m = np.zeros((2, g.ny, g.nx), np.int16)
            for q in self.pastilles:
                if q.cle == (ref, num):
                    for face in map(COUCHES.index, sorted(q.faces)):
                        g.rectangle(m[face], q.x, q.y, q.dx, q.dy, -0.05)
            sortie.append(m > 0)
        return sortie

    def _en_conflit(self, travaux):
        """Les réseaux dont une piste passe trop près d’une autre ; leurs passages renchérissent."""
        sortie = []
        for t in travaux:
            trace = self.trace[t[0]]
            self._marquer(trace, -1)  # sans soi-même
            conflit = False
            for genre, face, r, a, b in trace:
                n = max(1, round(max(abs(a[0] - b[0]), abs(a[1] - b[1])) / G))
                for s in range(n + 1):
                    i, j = round((a[0] + (b[0] - a[0]) * s / n) / G), round((a[1] + (b[1] - a[1]) * s / n) / G)
                    for f in ((0, 1) if genre == "via" else (face,)):
                        if self.occupe[r][f, j, i] > 0:
                            conflit = True
                            self.histoire[f, j, i] += 0.6
            self._marquer(trace, 1)
            if conflit:
                sortie.append(t)
        return sortie

    def ecrire(self):
        reseau_de = {f"mesure {a[0]}-{a[1]}": self.c.piece(a[0]).reseau(a[1]) for a, _ in MESURES.get(self.c.nom, ())}
        pistes, trous = [], []
        for cle in sorted(self.trace):
            reseau = reseau_de.get(cle, cle)
            for genre, face, r, a, b in self.trace[cle]:
                if genre == "via":
                    trous.append({"reseau": reseau, "x": a[0], "y": a[1], "diametre": pcb.TRAVERSEE[0],
                                  "percage": pcb.TRAVERSEE[1]})
                    continue
                avant = pistes[-1] if pistes else None
                if avant and (avant["reseau"], avant["couche"], avant["largeur"], avant["points"][-1]) == (
                        reseau, COUCHES[face], 2 * r, list(a)):
                    avant["points"].append(list(b))
                else:
                    pistes.append({"reseau": reseau, "couche": COUCHES[face], "largeur": 2 * r,
                                   "points": [list(a), list(b)]})
        blocs = [",\n".join(json.dumps(e, ensure_ascii=False) for e in liste) for liste in (pistes, trous)]
        pcb.fichier_pistes(self.c).write_text(
            f'{{"pistes": [\n{blocs[0]}\n],\n"traversees": [\n{blocs[1]}\n]}}\n', "utf-8")
        print(f"{self.c.nom} : {len(pistes)} pistes, {len(trous)} traversées")


if __name__ == "__main__":
    for circuit in CIRCUITS:
        if circuit.nom in (sys.argv[1:] or [c.nom for c in CIRCUITS]):
            routeur = Routeur(circuit)
            routeur.router()
            routeur.ecrire()
