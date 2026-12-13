"""Le circuit nu à souder soi-même (ticket #39) : les cartes à pastilles, leurs
fils devenus des pistes. Mêmes réseaux, mêmes bornes, mêmes bords ; rien que des
modules et des pièces à pattes."""

import itertools
import re
import zipfile

import pytest

import carte
import courants
import fabrication
import nue
import pcb
from commandee import CIRCUITS as MONTES

SUR_FIL = {"U1", "U7", "M1", "S1", "S2", "S3", "S4", "D2"}


@pytest.fixture(params=nue.CIRCUITS, ids=lambda c: c.nom)
def circuit(request):
    return request.param


def test_chaque_broche_du_schema_a_la_main_est_sur_le_meme_reseau():
    """Lu sur les pastilles des deux circuits, pas sur leur schéma."""
    lues = {}
    for c in nue.CIRCUITS:
        for q in pcb.pastilles_posees(c):
            if q.numero:
                lues.setdefault(q.cle, set()).add(q.reseau)
    assert all(len(r) == 1 for r in lues.values())
    lues = {cle: next(iter(r)) for cle, r in lues.items()}
    for barrette, connecteur in (("P1", "J1"), ("P2", "J3")):
        for n in range(1, 23):
            lues["U1", f"{connecteur}-{n}"] = lues.pop((barrette, str(n)))
    cellules = {k: (lues.pop((f"SC{k}", "1")), lues.pop((f"SC{k}", "2"))) for k in range(1, 7)}
    attendues = {(c.reference, b.numero): b.reseau for c in carte.COMPOSANTS for b in c.broches
                 if c.reference not in SUR_FIL - {"U1"} | {"U8", "R3"}}
    # Sur le module DRV8871 : R3 et les fils du moteur.
    attendues = {cle: r for cle, r in attendues.items() if cle not in {("U2", n) for n in "367"}}
    assert lues == attendues
    banc = [b.reseau for b in carte.composant("U8").broches]
    assert [cellules[k] for k in range(6, 0, -1)] == list(zip(banc, banc[1:]))


def test_tout_se_soude_au_fer(circuit):
    """Des trous partout, au pas de 2,54 mm au moins ; les seules pastilles sans trou sont
    larges, pour une résistance couchée."""
    for p in circuit.sur_carte:
        siennes = [q for q in pcb.pastilles_posees(circuit) if q.reference == p.reference]
        if p.empreinte == "R_Axial_a_plat":
            assert all(len(q.faces) == 1 and min(q.dx, q.dy) * 2 >= 2.5 for q in siennes)
            continue
        assert all(len(q.faces) == 2 for q in siennes), p.reference
        for a, b in itertools.combinations(siennes, 2):
            assert max(abs(a.x - b.x), abs(a.y - b.y)) >= 2.5, p.reference


def test_le_circuit_nu_prend_la_place_des_autres(circuit):
    monte = next(c for c in MONTES if c.remplace == circuit.remplace)
    assert (circuit.largeur, circuit.hauteur, circuit.vis) == (monte.largeur, monte.hauteur, monte.vis)
    for p in circuit.sur_carte:
        if p.reference.startswith("J"):  # les borniers, à 3 mm près : leur corps est plus étroit
            for b in p.composant.broches:
                a, c = (pcb.broche_en(x, p.reference, b.numero) for x in (circuit, monte))
                assert max(abs(a[0] - c[0]), abs(a[1] - c[1])) <= 3, (p.reference, b.numero)


def test_les_pieces_tiennent_sans_se_recouvrir(circuit):
    for p in circuit.sur_carte:
        x0, x1, y0, y1 = pcb.emprise(p)
        assert x0 >= -0.3 and y0 >= -0.3 and x1 <= circuit.largeur + 0.3 and y1 <= circuit.hauteur + 0.3, p.reference
    for a, b in itertools.combinations(circuit.sur_carte, 2):
        if a.dessous == b.dessous:
            (ax0, ax1, ay0, ay1), (bx0, bx1, by0, by1) = pcb.emprise(a), pcb.emprise(b)
            assert max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1) >= -0.01, (a.reference, b.reference)


def test_chaque_trajet_de_puissance_est_assez_large_pour_son_courant(circuit):
    for reseau, depart, arrivee, courant in courants.TRAJETS[circuit.nom]:
        assert courants.relie(circuit, reseau, depart, arrivee, courants.largeur_min(courant)), (reseau, depart, arrivee)


def test_aucun_courant_de_plus_d_un_ampere_ne_passe_par_une_petite_traversee(circuit):
    """Une traversée percée à 0,3 mm porte ≈ 1 A."""
    for reseau, depart, arrivee, courant in courants.TRAJETS[circuit.nom]:
        if courant > 1:
            assert courants.relie(circuit, reseau, depart, arrivee, courants.largeur_min(courant),
                                  par_traversee=False), (reseau, depart, arrivee)


def test_les_deux_0v_ne_se_touchent_pas():
    cable = {q.cle for q in pcb.pastilles_posees(nue.PRINCIPALE) if q.reseau == "0V_BORNIER"}
    assert cable == {("J1", "2"), ("J2", "2")}
    assert all(plan.reseau == "GND" for plan in nue.PRINCIPALE.plans)


def test_le_fabricant_ne_recoit_que_les_gerbers(circuit):
    publie = next(c for c in fabrication.description()["circuits_nus"] if c["nom"] == circuit.nom)
    assert publie["fichiers"] == [f"thyra-{circuit.nom}-gerbers.zip"]
    with zipfile.ZipFile(fabrication.DOSSIER / publie["fichiers"][0]) as z:
        noms = z.namelist()
        bord = re.findall(r"^X(-?\d+)Y(-?\d+)D0[12]\*", z.read(f"{circuit.nom}-Edge_Cuts.gm1").decode(), re.M)
    assert len(noms) == 11
    assert (max(int(x) for x, _ in bord) / 1e6, max(int(y) for _, y in bord) / 1e6) == (circuit.largeur, circuit.hauteur)
