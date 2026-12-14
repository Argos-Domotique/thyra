"""Les circuits imprimés à commander tout faits (ticket #37) prennent la place des
cartes à pastilles dans la boîte : mêmes bords, mêmes trous de vis, mêmes
borniers à 3 mm près, et rien qui dépasse ou qui touche autre chose."""

import itertools
import json
import math

import pytest

from parametres import MARGE_BOITIER, PREREGLAGES
from porte.carte import CARTE_PRINCIPALE, CARTE_RESERVE, CHARGEUR, ENTRETOISE, PLAQUES, TROU_VIS, blocs
from porte.commandee import PLAQUES_COMMANDEES
from porte.fiche import MODULES
from porte.modele import construire

FABRICATION = json.loads((MODULES.parent / "fabrication" / "fabrication.json").read_text("utf-8"))
CIRCUITS = {c["remplace"]: c for c in FABRICATION["circuits"]}


@pytest.fixture(params=PLAQUES, ids=lambda p: p.designation)
def plaque(request):
    return request.param


@pytest.fixture
def circuit(plaque):
    return CIRCUITS[plaque.designation]


def test_chaque_carte_a_pastilles_a_son_circuit():
    assert set(CIRCUITS) == {p.designation for p in PLAQUES}


def test_memes_bords_et_memes_trous_de_vis(plaque, circuit):
    assert (circuit["largeur_mm"], circuit["hauteur_mm"], circuit["epaisseur_mm"]) == (plaque.largeur, plaque.hauteur, 1.6)
    assert [(v["x"], v["y"]) for v in circuit["trous_de_vis"]] == list(plaque.vis)
    assert {v["diametre_mm"] for v in circuit["trous_de_vis"]} == {TROU_VIS}


def test_les_bornes_sont_au_meme_endroit(plaque, circuit):
    """Un fil coupé pour l’une va à l’autre : moins de 3 mm d’écart."""
    for reference, bornier in circuit["bornes"].items():
        if reference == "J9":  # les fils du moteur : sur le module DRV8871, à la main
            places = {"1": plaque.points("U2", "6")[0], "2": plaque.points("U2", "7")[0]}
            ecart_max = 6
        else:
            places = {b["numero"]: plaque.points(reference, b["numero"])[0] for b in bornier["bornes"]}
            ecart_max = 3
        for b in bornier["bornes"]:
            p = places[b["numero"]]
            assert math.dist((p.x, p.y), (b["x"], b["y"])) <= ecart_max, (reference, b["nom"])


def _volumes(circuit):
    """Chaque pièce du dessus en pavé (x0, x1, y0, y1, h0, h1)."""
    return {c["reference"]: (*c["emprise"], 0, c["hauteur_mm"]) for c in circuit["composants"] if c["face"] == "dessus"}


def _se_touchent(a, b):
    return all(min(a[i + 1], b[i + 1]) - max(a[i], b[i]) > 0.01 for i in (0, 2, 4))


def test_rien_ne_depasse_de_la_place_des_cartes_a_pastilles(plaque, circuit):
    # 1,5 mm de plus : la cellule la plus haute que sa fiche admet (47 mm), voir le
    # test suivant.
    haut = max(c.emprise.h1 for c in plaque.composants) + 1.5
    for c in circuit["composants"]:
        x0, x1, y0, y1 = c["emprise"]
        assert -0.3 <= x0 and x1 <= plaque.largeur + 0.3 and -0.3 <= y0 and y1 <= plaque.hauteur + 0.3, c["reference"]
        if c["face"] == "dessus":
            assert c["hauteur_mm"] <= haut + 1e-6, c["reference"]
        else:  # entre la carte et la platine, où dépassent déjà les pattes soudées
            assert c["hauteur_mm"] <= ENTRETOISE - 5, c["reference"]


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_les_cartes_commandees_ne_touchent_rien_dans_la_boite(nom):
    modele = construire(PREREGLAGES[nom], plaques=PLAQUES_COMMANDEES)
    carte = modele.piece("Carte de la réserve 1").forme
    voisins = [p for p in modele.pieces if p.designation in (
        "Couvercle", "Boîte étanche", "Axe du levier", "Manivelle", "Moyeu de la manivelle", "Chargeur", "Moteur",
        "Berceau du moteur", "Carte principale")]
    assert len(voisins) >= 8
    for p in voisins:
        assert carte.distToShape(p.forme)[0] >= 2, p.nom


def test_les_tetes_de_vis_ont_leur_place(circuit):
    for c in circuit["composants"]:
        x0, x1, y0, y1 = c["emprise"]
        for v in circuit["trous_de_vis"]:
            dx, dy = max(x0 - v["x"], v["x"] - x1, 0), max(y0 - v["y"], v["y"] - y1, 0)
            assert math.hypot(dx, dy) >= 2.75, (c["reference"], v)  # tête M3 : Ø 5,5


def test_l_esp32_s_enfiche_aux_memes_trous_et_ne_touche_rien():
    circuit = CIRCUITS[CARTE_PRINCIPALE.designation]
    esp32 = next(c for c in CARTE_PRINCIPALE.composants if c.designation == "Module ESP32-S3")
    volumes = _volumes(circuit)
    for reference, connecteur in (("P1", "J1"), ("P2", "J3")):
        bouts = [esp32.points(f"{connecteur}-{n}")[0] for n in (1, 22)]
        x0, x1, y0, y1, _, h = volumes[reference]
        assert (x0 + x1) / 2 == pytest.approx((bouts[0].x + bouts[1].x) / 2, abs=0.05)
        assert (y0 + y1) / 2 == pytest.approx(bouts[0].y, abs=0.05)
        assert h == pytest.approx(esp32.emprise.h0)
    for pave in esp32.corps:
        for reference, v in volumes.items():
            assert not _se_touchent((pave.x0, pave.x1, pave.y0, pave.y1, pave.h0, pave.h1), v), reference


def test_les_cartes_et_le_chargeur_gardent_leurs_places_dans_la_boite():
    """Les blocs de l’électronique, à la place des cartes à pastilles : la boîte,
    la platine et les entretoises du modèle ne changent donc pas."""
    places = blocs(MARGE_BOITIER)
    for nom, c in CIRCUITS.items():
        assert places[nom][2:] == (c["largeur_mm"], c["hauteur_mm"])
    assert places["Chargeur"][2:] == CHARGEUR[:2]
    for (ua, va, la, ha), (ub, vb, lb, hb) in itertools.combinations(places.values(), 2):
        assert max(ub - ua - la, ua - ub - lb, vb - va - ha, va - vb - hb) >= MARGE_BOITIER


def test_les_six_cellules_sont_aux_memes_places():
    cellules = {c.lieu: c for c in CARTE_RESERVE.composants if c.designation == "Supercondensateur"}
    volumes = _volumes(CIRCUITS[CARTE_RESERVE.designation])
    for k in range(1, 7):
        e, v = cellules[f"cellule {k}"].emprise, volumes[f"SC{k}"]
        assert (v[0] + v[1]) / 2 == pytest.approx((e.x0 + e.x1) / 2, abs=1)
        assert (v[2] + v[3]) / 2 == pytest.approx((e.y0 + e.y1) / 2, abs=1)
        assert e.h1 <= v[5] <= e.h1 + 1.5
