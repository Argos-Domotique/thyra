"""L’implantation de l’électronique (ticket #32) : chaque composant à ses cotes,
à sa place, sans en recouvrir un autre, et des liaisons qui sont celles du
schéma électronique."""

import itertools

import pytest

from parametres import MARGE_BOITIER
from porte.carte import (
    CABLAGES,
    CARTE_PRINCIPALE,
    CARTE_RESERVE,
    EPAISSEUR_CARTE,
    FILS,
    PLAQUES,
    blocs,
    emprise,
    liaisons_fils,
    liaisons_module,
    liaisons_plaque,
    nom_colonne,
    volume,
)
from porte.fiche import lire_modules

MODULES = lire_modules()


@pytest.fixture(scope="module", params=PLAQUES, ids=lambda p: p.designation)
def plaque(request):
    return request.param


def _recouvre(a, b):
    """Le volume commun de deux pavés, à 0,01 mm près par axe."""
    cotes = [min(a.x1, b.x1) - max(a.x0, b.x0), min(a.y1, b.y1) - max(a.y0, b.y0),
             min(a.h1, b.h1) - max(a.h0, b.h0)]
    return all(c > 0.01 for c in cotes)


def test_aucun_composant_n_en_recouvre_un_autre(plaque):
    for a, b in itertools.combinations(plaque.composants, 2):
        assert not any(_recouvre(emprise(p), emprise(q)) for p in a.corps for q in b.corps), (a.nom, b.nom)


def test_chaque_composant_tient_sur_sa_carte_et_laisse_la_place_des_tetes_de_vis(plaque):
    for c in plaque.composants:
        e = c.emprise
        assert 0 <= e.x0 and e.x1 <= plaque.largeur and 0 <= e.y0 and e.y1 <= plaque.hauteur, c.nom
        for x, y in plaque.vis:
            dx, dy = max(e.x0 - x, x - e.x1, 0), max(e.y0 - y, y - e.y1, 0)
            assert (dx * dx + dy * dy) ** 0.5 >= 2.75, (c.nom, x, y)  # tête M3 : Ø 5,5


def test_une_broche_par_trou_sauf_la_resistance_de_sa_cellule(plaque):
    occupes = {}
    for c in plaque.composants:
        for _, p in c.broches:
            if p.trou:
                occupes.setdefault(p.trou, []).append(c.reference)
    for trou, refs in occupes.items():
        assert len(refs) == 1 or sorted(r[0] for r in refs) == ["R", "U"], (trou, refs)
        assert plaque is CARTE_RESERVE or len(refs) == 1


def test_les_broches_sont_sous_leur_composant(plaque):
    for c in plaque.composants:
        e = c.emprise
        for _, p in c.broches:
            assert e.x0 - 4 <= p.x <= e.x1 + 4 and e.y0 - 4 <= p.y <= e.y1 + 4, (c.nom, p)


def test_les_petites_pieces_tiennent_sous_l_esp32():
    esp32 = next(c for c in CARTE_PRINCIPALE.composants if c.designation == "Module ESP32-S3")
    dessous = [c for c in CARTE_PRINCIPALE.composants if c.designation in ("Résistance", "Condensateur 100 nF")
               and c.reference != "R3"]
    assert len(dessous) == 21
    for c in dessous:
        assert c.emprise.h1 < esp32.emprise.h0 + 1e-6


def test_tout_le_schema_est_sur_une_carte_ou_au_bout_d_un_fil():
    """Chaque composant du schéma est dessiné sur une carte, ou est une pièce
    du boîtier reliée par un fil."""
    sur_carte = {c.reference for p in PLAQUES for c in p.composants}
    au_bout = {f[0] for fils in FILS.values() for f in fils}
    schema = {b["reference"] for liste in MODULES["reseaux"].values() for b in liste}
    assert sur_carte | au_bout == schema
    assert "U7" in au_bout and "M1" in au_bout


def test_chaque_broche_reliee_a_un_trou_ou_un_point_nomme():
    au_bout = {f[0] for fils in FILS.values() for f in fils} - {"J8"}
    for reseau, liste in MODULES["reseaux"].items():
        for b in liste:
            if b["reference"] in au_bout:
                continue
            points = [p for plaque in PLAQUES for p in plaque.points(b["reference"], b["numero"])]
            assert points and all(p.ou for p in points), (reseau, b)


def _toutes_les_liaisons():
    sortie = [l for reseaux in CABLAGES.values() for l in liaisons_plaque(CARTE_PRINCIPALE, MODULES, reseaux)]
    sortie += liaisons_plaque(CARTE_RESERVE, MODULES) + liaisons_module(MODULES)
    return sortie + [l for cle in FILS for l in liaisons_fils(cle, MODULES)]


def test_les_liaisons_de_la_notice_sont_exactement_celles_du_schema():
    """Les broches que la notice fait relier, de proche en proche, forment les
    réseaux du schéma : ni broche oubliée, ni liaison en trop."""
    parent = {}

    def racine(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    for l in _toutes_les_liaisons():
        broches = [(b.reference, b.numero) for b in l.broches]
        assert len(broches) >= 2 and l.texte, l
        for a in broches[1:]:
            parent[racine(a)] = racine(broches[0])
    groupes = {}
    for broche in list(parent):
        groupes.setdefault(racine(broche), set()).add(broche)
    schema = [{(b["reference"], b["numero"]) for b in liste} for liste in MODULES["reseaux"].values()]
    assert sorted(map(sorted, groupes.values())) == sorted(map(sorted, schema))


def test_chaque_reseau_de_la_carte_principale_a_sa_sous_etape():
    ranges = [r for reseaux in CABLAGES.values() for r in reseaux]
    assert len(ranges) == len(set(ranges))
    tous = {l.reseau for l in liaisons_plaque(CARTE_PRINCIPALE, MODULES)}
    assert tous == set(ranges)


def test_les_broches_des_composants_portent_les_numeros_du_schema():
    par_composant = {c["reference"]: c for c in MODULES["composants"]}
    assert par_composant
    numeros = {}
    for liste in MODULES["reseaux"].values():
        for b in liste:
            numeros.setdefault(b["reference"], set()).add(b["numero"])
    for plaque in PLAQUES:
        for reference in {c.reference for c in plaque.composants}:
            places = {n for c in plaque.composants if c.reference == reference for n, _ in c.broches}
            assert numeros[reference] <= places, reference


def test_chaque_cote_a_sa_source(plaque):
    assert plaque.source.startswith("https://")
    for c in plaque.composants:
        assert c.cotes and c.source.startswith("https://"), c.nom


def test_les_noms_des_trous():
    assert [nom_colonne(c) for c in (0, 25, 26, 41)] == ["A", "Z", "AA", "AP"]
    assert CARTE_PRINCIPALE.trou(10, 5).trou == "K6"
    with pytest.raises(ValueError):
        CARTE_PRINCIPALE.trou(42, 0)


def test_le_volume_de_l_electronique_contient_ses_trois_blocs():
    largeur, hauteur, profondeur = volume(MARGE_BOITIER)
    places = blocs(MARGE_BOITIER)
    assert set(places) == {"Carte principale", "Carte de la réserve", "Chargeur"}
    for u, v, l, h in places.values():
        assert 0 <= u and u + l <= largeur and 0 <= v and v + h <= hauteur
    for (ua, va, la, ha), (ub, vb, lb, hb) in itertools.combinations(places.values(), 2):
        ecart = max(ub - ua - la, ua - ub - lb, vb - va - ha, va - vb - hb)
        assert ecart >= MARGE_BOITIER
    assert profondeur == pytest.approx(10 + EPAISSEUR_CARTE + 45.5)
