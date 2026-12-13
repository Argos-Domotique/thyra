"""Les circuits à commander, nus ou équipés (tickets #38 et #39) : leur devis, leur
liste d’achat et ce que le site en dit à côté de la version câblée à la main."""

import functools
import json
import re
from pathlib import Path

import pytest

from parametres import PREREGLAGES
from porte import commande
from porte.chiffrage import PIECES, chiffrer, chiffrer_circuits
from porte.commandee import PLAQUES_COMMANDEES
from porte.modele import construire
from porte.nue import PLAQUES_NUES
from porte.prix import table_versionnee

# Ce que la carte commandée porte déjà : rien de tout cela ne s’achète plus.
REMPLACES = {"CARTE-PASTILLES-80x120", "CARTE-PASTILLES-9x5", "SUPPORT-1x24", "DRV8871", "INA219", "RS485-3V3",
             "DS3231", "ABAISSEUR-5V", "MOSFET-P", "ADAPTATEUR-SOT23", "RESISTANCE-330", "RESISTANCE-10K",
             "RESISTANCE-47K", "RESISTANCE-100K", "RESISTANCE-220K", "CONDENSATEUR-100N", "CONDENSATEUR-100U",
             "FUSIBLE-PTC", "DIODE-1N5822", "DIODE-1N4007", "DIP-4", "SUPERCONDENSATEUR", "BORNIER-2"}
AJOUTES = {commande.CIRCUIT_PRINCIPALE, commande.CIRCUIT_RESERVE, commande.DOUANE, commande.REFERENCE_PORT}
# Le circuit nu ne remplace que les deux plaques.
PLAQUES_A_PASTILLES = {"CARTE-PASTILLES-80x120", "CARTE-PASTILLES-9x5"}
AJOUTES_NUE = {commande.CIRCUIT_NU_PRINCIPALE, commande.CIRCUIT_NU_RESERVE, commande.DOUANE, commande.REFERENCE_PORT}


@functools.cache
def _listes(nom):
    prix = table_versionnee()
    main = chiffrer(construire(PREREGLAGES[nom]).pieces, prix)
    toute_faite = chiffrer_circuits(construire(PREREGLAGES[nom], plaques=PLAQUES_COMMANDEES).pieces, prix,
                                    commande.devis(1))
    return main, toute_faite


@functools.cache
def _liste_nue(nom):
    return chiffrer_circuits(construire(PREREGLAGES[nom], plaques=PLAQUES_NUES).pieces, table_versionnee(),
                             commande.devis(1, nues=True))


# --- Le devis -----------------------------------------------------------------

def test_on_commande_au_moins_deux_cartes_equipees_et_cinq_circuits_nus():
    assert [commande.devis(n).cartes for n in (1, 2, 3)] == [2, 2, 3]
    nus = [p.poste for p in commande.devis(3).postes if "nus" in p.poste]
    assert nus == ["5 circuits nus"] * 2


def test_le_devis_additionne_les_tarifs_du_fabricant():
    """Le calcul de la carte de la réserve, refait à la main : deux faces équipées,
    donc l’assemblage « Standard » ; douze cellules pour deux cartes."""
    t = {c: x.montant for c, x in commande.tarifs_versionnes().items()}
    usd = (t["circuits-petits"] + t["mise-en-route-standard"] + t["pochoir-standard"] + 4 * t["article-standard"]
           + t["gabarit"] + t["bandes"]
           + 2 * 72 * t["soudure-cms"] + t["main-d-oeuvre"] + 2 * 14 * t["soudure-traversante"]
           + 2 * t["composants-reserve"] + 12 * t["C2891382"])
    assert commande.devis(1).ttc("reserve") == pytest.approx(usd / t["euro"] * 1.2, abs=0.03)


def test_le_devis_retombe_sur_les_totaux_lus_sur_le_site():
    """Deux cartes équipées de chaque, fichiers déposés sur jlcpcb.com le 13 décembre
    2026 : 94,01 $ et 101,75 $, la réserve sans ses douze cellules."""
    d, t = commande.devis(1), {c: x.montant for c, x in commande.tarifs_versionnes().items()}
    cellules = 12 * t["C2891382"] + 24 * t["soudure-traversante"]
    assert d.ttc("principale") == pytest.approx(94.01 / t["euro"] * 1.2, abs=0.5)
    assert d.ttc("reserve") == pytest.approx((101.75 + cellules) / t["euro"] * 1.2, abs=0.5)
    assert d.port == pytest.approx(33.36 / t["euro"] * 1.2, abs=0.01)


def test_le_devis_dit_d_ou_vient_chaque_poste():
    natures = {(p.circuit, p.poste.split(" ")[-1]): p.nature for p in commande.devis(1).postes}
    assert set(natures.values()) == {commande.RELEVE}  # plus rien d’estimé


def test_les_circuits_nus_se_vendent_par_cinq_et_servent_a_trois_portes():
    un, trois = commande.devis(1, nues=True), commande.devis(3, nues=True)
    assert (un.cartes, trois.cartes) == (5, 5)
    assert un.postes == trois.postes
    assert [p.poste for p in un.postes] == ["5 circuits nus"] * 2
    t = {c: x.montant for c, x in commande.tarifs_versionnes().items()}
    assert un.marchandise == pytest.approx((8.70 + 4.00) / t["euro"], abs=0.02)
    assert un.port == pytest.approx(22.58 / t["euro"] * 1.2, abs=0.01)


def test_le_forfait_de_douane_s_arrete_a_150_euros():
    nu = commande.devis(1, nues=True)
    assert nu.marchandise <= 150
    assert nu.douane == pytest.approx(2 * (3 * 1.2 + 2))
    cher = commande.devis(1)
    assert cher.marchandise > 150 and cher.douane is None
    assert commande.DOUANE not in cher.articles()


def test_une_ligne_de_tarif_invalide_est_refusee():
    entete = ";".join(commande.COLONNES) + "\n"
    with pytest.raises(ValueError, match="ligne 2"):
        commande.lire_tarifs(entete + "a;A;1;USD;deviné;2026-12-13;\n")


# --- Les deux listes d’achat ------------------------------------------------------

@pytest.mark.parametrize("nom", PREREGLAGES)
def test_chaque_liste_n_achete_que_ce_qui_sert(nom):
    main, toute_faite = ({l.reference for l in c.lignes} for c in _listes(nom))
    assert main - toute_faite == REMPLACES
    assert toute_faite - main == AJOUTES
    nue = {l.reference for l in _liste_nue(nom).lignes}
    assert main - nue == PLAQUES_A_PASTILLES
    assert nue - main == AJOUTES_NUE


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_ce_qui_reste_a_poser_est_dans_la_liste_commandee(nom):
    _, toute_faite = _listes(nom)
    quantites = {l.reference: l.quantite for l in toute_faite.lignes if l.categorie == PIECES}
    assert [quantites[r] for r in ("ESP32-S3-DEVKITC-1", "PILE-CR1220", "CHARGEUR-ZK4KX",
                                   "MICRO-RUPTEUR")] == [1, 1, 1, 1]


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_seule_la_douane_au_dela_de_150_euros_est_sans_prix(nom):
    main, toute_faite = _listes(nom)
    assert not main.sans_prix and not _liste_nue(nom).sans_prix
    assert [l.reference for l in toute_faite.sans_prix] == [commande.DOUANE]
    assert toute_faite.total > 0 and toute_faite.date_releve


# --- L’étape 14 et la comparaison, telles que publiées -------------------------------

STATIQUE = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "porte"


def _notice(nom):
    return json.loads((STATIQUE / f"notice-{nom.replace(' × ', 'x')}.json").read_text("utf-8"))


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_seule_l_etape_14_a_trois_facons(nom):
    etapes = _notice(nom)["etapes"]
    for cle in ("sous_etapes_nue", "sous_etapes_commandee"):
        assert [e["numero"] for e in etapes if cle in e] == [14]
    etape = etapes[13]
    assert len(etape["sous_etapes"]) > len(etape["sous_etapes_nue"]) >= len(etape["sous_etapes_commandee"])
    for s in etape["sous_etapes_nue"] + etape["sous_etapes_commandee"]:
        assert s["consignes"]
        assert (STATIQUE / s["image"]).is_file()


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_facon_commandee_controle_et_charge_la_reserve(nom):
    sous = _notice(nom)["etapes"][13]["sous_etapes_commandee"]
    textes = [" ".join(s["consignes"]) for s in sous]
    controle = next(i for i, t in enumerate(textes) if "continuité" in t)
    cinq_volts = next(i for i, t in enumerate(textes) if "entre 4,8 et 5,2 V" in t)
    esp32 = next(i for i, s in enumerate(sous) if any(p["designation"] == "Module ESP32-S3" for p in s["pieces"]))
    charge = next(i for i, t in enumerate(textes) if "chaque cellule" in t and "2,8 V" in t)
    assert controle < cinq_volts < esp32 < charge
    assert "jamais été essayées" in textes[0]


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_facon_commandee_ne_fait_rien_souder_de_ce_que_la_carte_porte(nom):
    sous = _notice(nom)["etapes"][13]["sous_etapes_commandee"]
    references = {r for s in sous for p in s["pieces"] for r in p["references"]}
    assert not references & REMPLACES
    assert not re.search(r"trou [A-Z]+\d+", json.dumps(sous, ensure_ascii=False))
    # Plus une seule soudure sur les cartes ; on peut encore y chercher un défaut.
    assert not re.search(r"\b(souder|étain|fer à souder)\b", json.dumps(sous, ensure_ascii=False), re.I)


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_facon_nue_soude_tout_sans_aucun_fil_entre_les_pieces(nom):
    etape = _notice(nom)["etapes"][13]
    sous = etape["sous_etapes_nue"]

    def pieces(liste):
        return sorted((p["designation"], p["quantite"]) for s in liste for p in s["pieces"])

    assert pieces(sous) == pieces(etape["sous_etapes"])
    liaisons = [l for s in sous for l in s["liaisons"]]
    # R3 sur son module, puis ce qui sort des cartes : chargeur, moteur, contact.
    assert all(l.startswith(("R3, ", "chargeur, ", "moteur, ", "codeur, ", "contact « débrayée », ")) for l in liaisons)
    textes = [" ".join(s["consignes"]) for s in sous]
    soudure = max(i for i, s in enumerate(sous) if any(p["designation"] == "Module RS-485" for p in s["pieces"]))
    controle = next(i for i, t in enumerate(textes) if "continuité" in t)
    charge = next(i for i, t in enumerate(textes) if "2,50 V" in t)
    assert soudure < controle < charge
    assert "jamais été essayés" in textes[0]


def test_la_comparaison_publiee_suit_les_listes_d_achat():
    publie = json.loads((STATIQUE / "cartes-comparees.json").read_text("utf-8"))
    une, trois = publie["comparaison"]
    assert (une["portes"], trois["portes"]) == (1, 3)
    for nom in PREREGLAGES:
        main, toute_faite = _listes(nom)
        nue = _liste_nue(nom)
        assert une["total_eur"][nom] == {"main": main.total, "nue": nue.total, "commandee": toute_faite.total}
        assert nue.total - main.total == pytest.approx(
            une["cartes_eur"]["nue"] - une["cartes_eur"]["main"], abs=0.01)
        assert toute_faite.total - main.total == pytest.approx(
            une["cartes_eur"]["commandee"] - une["cartes_eur"]["main"], abs=0.01)
    assert any("douane" in n["quoi"] for n in publie["non_connus"])
