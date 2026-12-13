"""Les cartes commandées toutes faites (ticket #38) : leur devis, leur liste
d’achat et ce que le site en dit à côté de la version câblée à la main."""

import functools
import json
import re
from pathlib import Path

import pytest

from parametres import PREREGLAGES
from porte import commande
from porte.chiffrage import PIECES, chiffrer, chiffrer_commandee
from porte.commandee import PLAQUES_COMMANDEES
from porte.modele import construire
from porte.prix import table_versionnee

# Ce que la carte commandée porte déjà : rien de tout cela ne s’achète plus.
REMPLACES = {"CARTE-PASTILLES-80x120", "CARTE-PASTILLES-9x5", "SUPPORT-1x24", "DRV8871", "INA219", "RS485-3V3",
             "DS3231", "ABAISSEUR-5V", "MOSFET-P", "ADAPTATEUR-SOT23", "RESISTANCE-330", "RESISTANCE-10K",
             "RESISTANCE-47K", "RESISTANCE-100K", "RESISTANCE-220K", "CONDENSATEUR-100N", "CONDENSATEUR-100U",
             "FUSIBLE-PTC", "DIODE-1N5822", "DIODE-1N4007", "DIP-4"}
AJOUTES = {commande.CIRCUIT_PRINCIPALE, commande.CIRCUIT_RESERVE, commande.DOUANE, commande.REFERENCE_PORT}


@functools.cache
def _listes(nom):
    prix = table_versionnee()
    main = chiffrer(construire(PREREGLAGES[nom]).pieces, prix)
    toute_faite = chiffrer_commandee(construire(PREREGLAGES[nom], plaques=PLAQUES_COMMANDEES).pieces, prix)
    return main, toute_faite


# --- Le devis -----------------------------------------------------------------

def test_on_commande_au_moins_deux_cartes_equipees_et_cinq_circuits_nus():
    assert [commande.devis(n).cartes for n in (1, 2, 3)] == [2, 2, 3]
    nus = [p.poste for p in commande.devis(3).postes if "nus" in p.poste]
    assert nus == ["5 circuits nus"] * 2


def test_le_devis_additionne_les_tarifs_du_fabricant():
    """Le calcul de la carte de la réserve, refait à la main."""
    t = {c: x.montant for c, x in commande.tarifs_versionnes().items()}
    usd = (t["circuits-petits"] + t["mise-en-route"] + t["pochoir"] + 2 * t["article-etendu"]
           + 2 * 72 * t["soudure-cms"] + 2 * t["reste-reserve"])
    assert commande.devis(1).ttc("reserve") == pytest.approx(usd / t["euro"] * 1.2, abs=0.03)


def test_le_devis_dit_ce_qui_est_estime():
    natures = {(p.circuit, p.poste.split(" ")[-1]): p.nature for p in commande.devis(1).postes}
    assert set(natures.values()) == {commande.PUBLIE, commande.ESTIME}
    assert natures["principale", "pochoir"] == commande.PUBLIE
    assert natures["principale", "nus"] == natures["principale", "cartes"] == commande.ESTIME


def test_le_forfait_de_douane_s_arrete_a_150_euros():
    assert commande.devis(1).marchandise <= 150
    assert commande.devis(1).douane == pytest.approx(2 * (3 * 1.2 + 2))
    cher = commande.devis(10)
    assert cher.marchandise > 150 and cher.douane is None
    assert commande.DOUANE not in cher.articles()


def test_une_ligne_de_tarif_invalide_est_refusee():
    entete = ";".join(commande.COLONNES) + "\n"
    with pytest.raises(ValueError, match="ligne 2"):
        commande.lire_tarifs(entete + "a;A;1;USD;deviné;2026-12-13;\n")


# --- Les deux listes d’achat ------------------------------------------------------

@pytest.mark.parametrize("nom", PREREGLAGES)
def test_la_liste_commandee_n_achete_que_ce_qui_sert(nom):
    main, toute_faite = ({l.reference for l in c.lignes} for c in _listes(nom))
    assert main - toute_faite == REMPLACES
    assert toute_faite - main == AJOUTES


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_ce_qui_reste_a_poser_est_dans_la_liste_commandee(nom):
    _, toute_faite = _listes(nom)
    quantites = {l.reference: l.quantite for l in toute_faite.lignes if l.categorie == PIECES}
    assert [quantites[r] for r in ("ESP32-S3-DEVKITC-1", "PILE-CR1220", "SUPERCONDENSATEUR", "BORNIER-2",
                                   "CHARGEUR-ZK4KX", "MICRO-RUPTEUR")] == [1, 1, 6, 1, 1, 1]


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_seul_le_port_est_sans_prix(nom):
    main, toute_faite = _listes(nom)
    assert not main.sans_prix
    assert [l.reference for l in toute_faite.sans_prix] == [commande.REFERENCE_PORT]
    assert toute_faite.total > 0 and toute_faite.date_releve


# --- L’étape 14 et la comparaison, telles que publiées -------------------------------

STATIQUE = Path(__file__).resolve().parents[2] / "docs-site" / "static" / "porte"


def _notice(nom):
    return json.loads((STATIQUE / f"notice-{nom.replace(' × ', 'x')}.json").read_text("utf-8"))


@pytest.mark.parametrize("nom", PREREGLAGES)
def test_seule_l_etape_14_a_deux_facons(nom):
    etapes = _notice(nom)["etapes"]
    assert [e["numero"] for e in etapes if "sous_etapes_commandee" in e] == [14]
    etape = etapes[13]
    assert len(etape["sous_etapes"]) > len(etape["sous_etapes_commandee"])
    for s in etape["sous_etapes_commandee"]:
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


def test_la_comparaison_publiee_suit_les_listes_d_achat():
    publie = json.loads((STATIQUE / "cartes-comparees.json").read_text("utf-8"))
    une, trois = publie["comparaison"]
    assert (une["portes"], trois["portes"]) == (1, 3)
    for nom in PREREGLAGES:
        main, toute_faite = _listes(nom)
        assert une["total_eur"][nom] == {"main": main.total, "commandee": toute_faite.total}
        assert toute_faite.total - main.total == pytest.approx(
            une["cartes_eur"]["commandee"] - une["cartes_eur"]["main"], abs=0.01)
    assert any("Port" in n["quoi"] for n in publie["non_connus"])
