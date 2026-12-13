"""La version commandée toute faite (ticket #37) : mêmes fonctions, mêmes broches,
mêmes adresses et mêmes bornes que les cartes à pastilles ; des pistes assez
larges ; deux 0 V séparés ; des fichiers que le fabricant peut lire."""

import csv
import io
import itertools
import json
import math
import re
import zipfile

import pytest

import bilan
import carte
import commandee
import courants
import equilibrage
import fabrication
import generer
import pcb
from commandee import A_LA_MAIN, ARTICLES, CIRCUITS, PRINCIPALE, RESERVE

SUR_FIL = {"U1", "U7", "M1", "S1", "S2", "S3", "S4", "D2"}


@pytest.fixture(params=CIRCUITS, ids=lambda c: c.nom)
def circuit(request):
    return request.param


def _broches(composant):
    return {b.nom: b.reseau for b in composant.broches}


# --- Les deux versions sont la même électronique --------------------------------------------

def test_chaque_broche_de_l_esp32_a_le_meme_signal_que_sur_la_carte_a_pastilles():
    """Lu sur les pastilles des deux barrettes du circuit, pas sur le schéma."""
    lues = {}
    for barrette, connecteur in (("P1", "J1"), ("P2", "J3")):
        for q in pcb.pastilles_posees(PRINCIPALE):
            if q.reference == barrette:
                lues[f"{connecteur}-{q.numero}"] = q.reseau
    assert lues == {b.numero: b.reseau for b in carte.composant("U1").broches}
    signaux = {nom: lues[numero] for numero, nom in carte.ESP32_DEVKITC_1 if nom in carte.AFFECTATION_ESP32}
    assert signaux == {nom: reseau for nom, (reseau, _) in carte.AFFECTATION_ESP32.items()}


def test_les_barrettes_ont_le_brochage_et_l_entraxe_de_la_devkitc_1():
    trous = {(q.reference, int(q.numero)): (q.x, q.y) for q in pcb.pastilles_posees(PRINCIPALE)
             if q.reference in ("P1", "P2")}
    assert len(trous) == 44
    for n in range(1, 23):
        assert trous["P1", n] == pytest.approx((trous["P1", 1][0] + (n - 1) * 2.54, trous["P1", 1][1]), abs=1e-3)
        assert trous["P2", n][0] == pytest.approx(trous["P1", n][0])
    assert trous["P2", 1][1] - trous["P1", 1][1] == pytest.approx(22.86)


def test_les_adresses_i2c_sont_les_memes():
    """INA219 : A0 et A1 au 0 V donnent 0x40 (fiche TI), comme le module livré.
    DS3231 et DS3231M : 0x68, gravée dans la puce."""
    usage = carte.AFFECTATION_ESP32["GPIO8"][1]
    a_la_main = dict(re.findall(r"(INA219|DS3231) \((0x[0-9a-f]{2})\)", usage))
    assert a_la_main == {"INA219": "0x40", "DS3231": "0x68"}
    ina, rtc = PRINCIPALE.piece("U3").composant, PRINCIPALE.piece("U5").composant
    assert (_broches(ina)["A0"], _broches(ina)["A1"]) == ("GND", "GND")
    assert a_la_main["INA219"] in ina.note and rtc.valeur == "DS3231M" and a_la_main["DS3231"] in rtc.note
    for puce, reference in ((ina, "U3"), (rtc, "U5")):
        module = _broches(carte.composant(reference))
        assert {n: _broches(puce)[n] for n in ("SDA", "SCL")} == {n: module[n] for n in ("SDA", "SCL")}
    assert carte.composant("U3").valeur.startswith("INA219") and carte.composant("U5").valeur.startswith("DS3231")


def test_les_borniers_ont_les_memes_bornes():
    borniers = [c for c in carte.COMPOSANTS if c.reference.startswith("J")]
    assert len(borniers) == 8
    for c in borniers:
        circuit = RESERVE if c.reference == "J8" else PRINCIPALE
        bornes = {q.numero: q.reseau for q in pcb.pastilles_posees(circuit) if q.reference == c.reference}
        assert bornes == {b.numero: b.reseau for b in c.broches}, c.reference
    # Les fils du moteur : au bornier du module DRV8871 à la main, ici à J9.
    moteur = _broches(carte.composant("U2"))
    assert _broches(PRINCIPALE.piece("J9").composant) == {n: moteur[n] for n in ("OUT1", "OUT2")}


def test_chaque_piece_du_schema_a_la_main_est_dans_la_version_commandee():
    references = {p.reference for c in CIRCUITS for p in c.pieces}
    assert {c.reference for c in carte.COMPOSANTS} - references == {"U8"}  # les six cellules, une par une
    assert {f"SC{k}" for k in range(1, 7)} <= references
    assert {p.reference for p in PRINCIPALE.pieces if not p.empreinte} == SUR_FIL


def test_les_pieces_communes_gardent_leurs_reseaux():
    ailleurs = {"U6": {"+5V"}}  # la puce de l’abaisseur ne sort son 5 V qu’au bout de sa bobine, L1
    assert PRINCIPALE.piece("L1").reseau("2") == "+5V"
    for c in CIRCUITS:
        for p in c.pieces:
            if p.reference in {x.reference for x in carte.COMPOSANTS}:
                attendus = {b.reseau for b in carte.composant(p.reference).broches} - {None}
                assert attendus - ailleurs.get(p.reference, set()) <= {b.reseau for b in p.composant.broches}, p.reference


def test_le_pilote_et_le_bus_sont_commandes_par_les_memes_signaux():
    pilote, bus = _broches(PRINCIPALE.piece("U2").composant), _broches(PRINCIPALE.piece("U4").composant)
    a_la_main = _broches(carte.composant("U2"))
    assert all(pilote[n] == a_la_main[n] for n in ("IN1", "IN2", "VM", "ILIM"))
    assert (bus["D"], bus["R"], bus["A"], bus["B"]) == ("RS485_TX", "RS485_RX", "RS485_A", "RS485_B")


# --- Le courant --------------------------------------------------------------------------

def test_la_largeur_suit_la_regle_ipc_2221():
    assert courants.largeur_min(1) == pytest.approx(0.30, abs=0.01)
    assert courants.largeur_min(4) == pytest.approx(2.03, abs=0.02)


def test_chaque_trajet_de_puissance_est_assez_large_pour_son_courant(circuit):
    for reseau, depart, arrivee, courant in courants.TRAJETS[circuit.nom]:
        largeur = courants.largeur_min(courant)
        assert courants.relie(circuit, reseau, depart, arrivee, largeur), (reseau, depart, arrivee, largeur)


def test_le_controle_des_trajets_voit_une_piste_trop_fine():
    assert not courants.relie(PRINCIPALE, "+12V", ("D1", "1"), ("J2", "1"), 3)
    assert not courants.relie(PRINCIPALE, "GND", ("J2", "4"), ("J2", "2"), 0.1)


def test_les_deux_0v_ne_se_touchent_pas():
    """Le 0 V du câble ne va que du bornier J1 au chargeur ; aucun cuivre ne le
    joint à celui de la carte, et le DRC tient leur écart."""
    cable = {(q.reference, q.numero) for q in pcb.pastilles_posees(PRINCIPALE) if q.reseau == "0V_BORNIER"}
    assert cable == {("J1", "2"), ("J2", "2")}
    assert PRINCIPALE.piece("J2").reseau("4") == "GND"
    assert all(plan.reseau == "GND" for plan in PRINCIPALE.plans)
    reglages = json.loads(pcb.projet(PRINCIPALE))["board"]["design_settings"]["rules"]
    assert reglages["min_clearance"] >= 0.2
    assert not any("0V_BORNIER" in {b.reseau for b in p.composant.broches} for p in RESERVE.pieces)


# --- La réserve ----------------------------------------------------------------------------

def _cellules(capacites=(100,) * 6, depart=(0,) * 6, seuils=((2.5, 0.05),) * 6):
    return tuple(equilibrage.Cellule(c, v, s, h) for c, v, (s, h) in zip(capacites, depart, seuils))


@pytest.mark.parametrize("cellules", [
    _cellules(),
    _cellules((90, 130, 100, 110, 95, 120)),                 # la tolérance des cellules, −10 à +30 %
    _cellules((80, 120, 100, 110, 90, 100)),                 # et au-delà : ± 20 %
    _cellules(depart=(2.0, 0, 1.0, 0, 0.5, 0)),              # posées sans les décharger
    _cellules((80, 120, 120, 120, 100, 80),
              seuils=((2.55, 0.08), (2.45, 0.02), (2.45, 0.02), (2.55, 0.08), (2.5, 0.05), (2.45, 0.02))),
], ids=["identiques", "capacites", "capacites_20", "tensions", "pire"])
def test_aucune_cellule_ne_depasse_sa_tension_sans_charge_une_par_une(cellules):
    charge = equilibrage.charger(cellules)
    assert max(charge.tension_max_V) <= 2.77 < equilibrage.TENSION_MAX_CELLULE_V
    assert sum(charge.tensions_V) == pytest.approx(bilan.TENSION_CHARGE_V, abs=0.01)
    assert charge.duree_s < 15 * 60


def test_sans_detecteur_une_cellule_faible_depasserait():
    """Ce que la charge une par une évitait sur la carte à pastilles."""
    sans = tuple(equilibrage.Cellule(c, seuil_V=99) for c in (80, 120, 100, 110, 90, 100))
    assert max(equilibrage.charger(sans).tension_max_V) > equilibrage.TENSION_MAX_CELLULE_V


def test_la_purge_vide_plus_vite_que_le_chargeur_ne_remplit():
    assert equilibrage.COURANT_PURGE_MIN_A > bilan.COURANT_RECHARGE_A
    assert equilibrage.DECLENCHEMENT_MAX_V < equilibrage.TENSION_MAX_CELLULE_V
    assert equilibrage.DECLENCHEMENT_MAX_V ** 2 / 8.2 < equilibrage.PUISSANCE_RESISTANCE_W / 2


def test_l_energie_suffit_meme_avec_les_cellules_les_plus_faibles():
    """−10 % au pire (fiche CDA) : une fermeture et 24 h de veille, marge ×2."""
    v = {m: bilan.puissance_sur_reserve(m, postes=commandee.POSTES) for m in ("mouvement", "veille")}
    besoin = bilan.MARGE_RESERVE * (v["mouvement"] * bilan.DUREE_COURSE_MAX_S + v["veille"] * bilan.DUREE_VEILLE_S)
    assert 0.9 * bilan.reserve().energie_utile_J >= besoin


def test_la_veille_tient_dans_la_marge_de_la_reserve():
    veille = bilan.puissance_sur_reserve("veille", postes=commandee.POSTES)
    assert veille <= bilan.puissance_sur_reserve("veille")
    assert [nom for nom, _ in commandee.POSTES] == [nom for nom, _ in carte.POSTES]


# --- La place --------------------------------------------------------------------------------

def test_les_pieces_tiennent_sur_la_carte_sans_se_recouvrir(circuit):
    for p in circuit.sur_carte:
        x0, x1, y0, y1 = pcb.emprise(p)
        assert x0 >= -0.3 and y0 >= -0.3 and x1 <= circuit.largeur + 0.3 and y1 <= circuit.hauteur + 0.3, p.reference
    for a, b in itertools.combinations(circuit.sur_carte, 2):
        if a.dessous == b.dessous:
            (ax0, ax1, ay0, ay1), (bx0, bx1, by0, by1) = pcb.emprise(a), pcb.emprise(b)
            assert max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1) >= -0.01, (a.reference, b.reference)


# --- Les fichiers -----------------------------------------------------------------------------

def test_deux_generations_donnent_les_memes_fichiers_et_ils_sont_a_jour(tmp_path):
    ecrits = generer.ecrire_les_circuits(tmp_path / "kicad", tmp_path / "livrables")
    assert len(ecrits) == 5 + 2 * 9
    for chemin in ecrits:
        dossier = pcb.ICI / chemin.parent.name if chemin.parent.parent.name == "kicad" else fabrication.DOSSIER
        assert (dossier / chemin.name).read_text("utf-8") == chemin.read_text("utf-8"), (
            f"{chemin.name} n’est plus à jour : lance « python3 electronique/generer.py »")


def test_chaque_piece_a_souder_a_son_article_au_catalogue(circuit):
    for p in circuit.sur_carte:
        if p.article:
            assert p.article in ARTICLES, p.reference
        else:
            assert any(p.reference in m["references"] for m in A_LA_MAIN[circuit.nom]), p.reference


def test_le_catalogue_est_releve_et_en_stock():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", commandee.DATE_RELEVE)
    utilises = {p.article: 0 for c in CIRCUITS for p in c.sur_carte if p.article}
    assert set(utilises) == set(ARTICLES)
    for nom, a in ARTICLES.items():
        besoin = sum(p.article == nom for c in CIRCUITS for p in c.sur_carte)
        # Cinq cartes, vingt fois ; les cellules, rares, s’achètent avant : cinq cartes, cinq fois.
        assert a.stock >= (25 if a.a_acheter_avant else 100) * besoin, nom
        assert re.fullmatch(r"C\d+", a.code), nom
    assert len({a.code for a in ARTICLES.values()}) == len(ARTICLES)
    assert [a.modele for a in ARTICLES.values() if a.a_acheter_avant] == ["CXP-3R0107R-TW-S1"]


def test_rien_ne_se_soude_a_la_main_sur_les_cartes_commandees(circuit):
    """Les fichiers du fabricant couvrent tout ce qui a des pastilles, les six
    cellules et le bornier J8 compris (ticket #39)."""
    posees = {p.reference for p in circuit.sur_carte}
    for quoi in ("composants.csv", "positions.csv"):
        listees = {r for l in _lire(circuit, quoi) for r in l["Designator"].split(",")}
        assert listees == posees, quoi
    if circuit is RESERVE:
        assert {f"SC{k}" for k in range(1, 7)} | {"J8"} <= posees
    assert all(m["geste"] and m["raison"] and not m["soudure"] for m in A_LA_MAIN[circuit.nom])


def test_la_face_equipee_est_celle_que_dit_la_page(circuit):
    """La réserve s’équipe des deux côtés : JLCPCB l’accepte, en assemblage
    « Standard », parce qu’il porte lui-même la carte à 90 × 70 mm avec ses bords."""
    faces = {l["Layer"] for l in _lire(circuit, "positions.csv")}
    assert faces == ({"Top"} if circuit is PRINCIPALE else {"Top", "Bottom"})
    assert all(not RESERVE.piece(r).dessous for r in ("J8", "SC1", "SC6"))


def test_les_cellules_ont_leur_place_au_plus_gros():
    """Ø 22 ± 1,5 mm (fiche CDA) : deux voisines ne se touchent pas, et elles ne
    débordent ni de la carte ni sur J8 et les vis."""
    d = commandee.CELLULE_DIAMETRE_MAX
    centres = [(x, y) for x, y, _ in commandee.CELLULES.values()]
    assert all(math.dist(a, b) > d for a, b in itertools.combinations(centres, 2))
    x0, x1, y0, y1 = pcb.emprise(RESERVE.piece("J8"))
    for x, y in centres:
        assert d / 2 < x < RESERVE.largeur - d / 2 and d / 2 < y < RESERVE.hauteur - d / 2
        assert math.dist((x, y), (min(max(x, x0), x1), min(max(y, y0), y1))) > d / 2
        assert all(math.dist((x, y), v) > d / 2 + 3 for v in RESERVE.vis)


def test_la_description_compte_les_soudures_que_facture_le_fabricant():
    """Six borniers de 4, deux de 2, les barrettes et les micro-interrupteurs."""
    assert fabrication.soudures(PRINCIPALE)["traversantes"] == 6 * 4 + 2 * 2 + 2 * 22 + 8
    assert fabrication.soudures(RESERVE) == {"surface": 6 * (3 + 3 + 2 + 2 + 2), "traversantes": 6 * 2 + 2}


def _lire(circuit, quoi):
    return list(csv.DictReader(io.StringIO((fabrication.DOSSIER / fabrication.nom_fichier(circuit, quoi)).read_text("utf-8"))))


def test_les_listes_du_fabricant_disent_les_memes_pieces(circuit):
    composants, positions = _lire(circuit, "composants.csv"), _lire(circuit, "positions.csv")
    references = [r for l in composants for r in l["Designator"].split(",")]
    assert sorted(references) == sorted(l["Designator"] for l in positions)
    assert sorted(references) == sorted(p.reference for p in circuit.sur_carte if p.article)
    for l in composants:
        assert (l["Comment"], l["LCSC Part #"]) in {(a.modele, a.code) for a in ARTICLES.values()}
    for l in positions:
        x, y = (float(l[k].removesuffix("mm")) for k in ("Mid X", "Mid Y"))
        assert 0 < x < circuit.largeur and 0 < y < circuit.hauteur
        assert l["Layer"] == ("Bottom" if circuit.piece(l["Designator"]).dessous else "Top")


def test_l_archive_du_fabricant_est_complete_et_a_l_echelle(circuit):
    with zipfile.ZipFile(fabrication.DOSSIER / fabrication.nom_fichier(circuit, "gerbers.zip")) as z:
        fichiers = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    attendus = {"B_Cu.gbl", "B_Mask.gbs", "B_Paste.gbp", "B_Silkscreen.gbo", "Edge_Cuts.gm1", "F_Cu.gtl", "F_Mask.gts",
                "F_Paste.gtp", "F_Silkscreen.gto", "NPTH.drl", "PTH.drl"}
    assert set(fichiers) == {f"{circuit.nom}-{n}" for n in attendus}
    bord = re.findall(r"^X(-?\d+)Y(-?\d+)D0[12]\*", fichiers[f"{circuit.nom}-Edge_Cuts.gm1"], re.M)
    xs, ys = {int(x) / 1e6 for x, _ in bord}, {int(y) / 1e6 for _, y in bord}
    assert (min(xs), max(xs), min(ys), max(ys)) == (0, circuit.largeur, 0, circuit.hauteur)
    vis = {(float(x), float(y)) for x, y in re.findall(r"^X([\d.]+)Y([\d.]+)$", fichiers[f"{circuit.nom}-NPTH.drl"], re.M)}
    assert set(circuit.vis) <= vis
    for nom in ("F_Cu.gtl", "B_Cu.gbl"):
        assert fichiers[f"{circuit.nom}-{nom}"].count("D01*") >= len(circuit.pistes) / 2
    if circuit.plans:  # le plan de masse est rempli
        assert all("G36*" in fichiers[f"{circuit.nom}-{n}"] for n in ("F_Cu.gtl", "B_Cu.gbl"))


def test_les_dates_de_kicad_disparaissent_des_fichiers():
    gerber = ("%TF.CreationDate,2026-12-13T08:35:01+00:00*%\nG04 Created by KiCad (PCBNEW 10.0.8) date 2026-12-13 08:35:01*\n"
              "; DRILL file KiCad 10.0.8 date 2026-12-13T08:35:01\n")
    propre = fabrication.normaliser(gerber)
    assert "12-13" not in propre and "G04 Created by KiCad (PCBNEW 10.0.8)*" in propre


def test_une_piece_du_dessous_est_posee_en_miroir():
    """Le centre d’une pièce ne bouge pas quand on la retourne ; ses pastilles, si."""
    p = RESERVE.piece("Q16")
    assert p.dessous and {q.faces for q in pcb.pastilles_posees(RESERVE) if q.reference == "Q16"} == {frozenset({"B.Cu"})}
    assert math.dist(pcb.centre(p), (p.x, p.y)) < 0.3


# La broche 1 (ou la cathode, ou le « + ») de chaque boîtier à la rotation 0 du
# fabricant, depuis le centre : lue dans son aperçu, jlcpcb.com, 13 décembre 2026.
BROCHE_1_CHEZ_LE_FABRICANT = {"D4": (1, -1), "Q1": (1, -1), "U6": (1, -1), "C2": (-1, 0), "S5": (-1, -1),
                              "U2": (-1, -1), "U3": (-1, -1), "U4": (-1, -1), "U5": (-1, -1),
                              "D1": (-1, 0), "D3": (-1, 0)}


@pytest.mark.parametrize("reference", BROCHE_1_CHEZ_LE_FABRICANT)
def test_chaque_piece_orientee_est_posee_dans_le_sens_des_pastilles(reference):
    """Une puce ou un condensateur tourné ne marche pas, ou brûle."""
    principale = next(c for c in commandee.CIRCUITS if c.nom == "principale")
    piece = next(p for p in principale.sur_carte if p.reference == reference)
    x, y = BROCHE_1_CHEZ_LE_FABRICANT[reference]
    for _ in range(int(fabrication.rotation(piece)) // 90):
        x, y = -y, x
    cx, cy = pcb.centre(piece)
    broche = next(q for q in pcb.pastilles_posees(principale) if (q.reference, q.numero) == (reference, "1"))

    def signe(d):
        return 0 if abs(d) < 0.01 else (1 if d > 0 else -1)

    assert (signe(broche.x - cx), signe(broche.y - cy)) == (x, y)


@pytest.mark.parametrize("circuit", commandee.CIRCUITS, ids=lambda c: c.nom)
def test_le_fabricant_lit_la_liste_sans_caractere_abime(circuit):
    """Son site affiche « 脳 » à la place de « × »."""
    assert fabrication.composants_csv(circuit).isascii()
