"""Le tutoriel de commande des cartes (ticket #40) : dix étapes, une capture
datée du site du fabricant par écran, tous les réglages, aucune donnée
personnelle."""

import json
import re
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
COMPOSANTS = DEPOT / "docs-site" / "src" / "components"
DONNEES = COMPOSANTS / "commanderCartes.json"
CAPTURES = DEPOT / "docs-site" / "static" / "img" / "commande"
PAGE = DEPOT / "docs" / "porte" / "cartes-electroniques.mdx"
TUTORIEL = json.loads(DONNEES.read_text("utf-8"))
ETAPES = TUTORIEL["etapes"]
ECRANS = [(e["titre"], s) for e in ETAPES for s in e["ecrans"]]
NE_PAS_TOUCHER = "Ne pas toucher"

SUJETS = ("Avant de commencer", "compte", "supercondensateurs", "Carte principale : le circuit",
          "Carte principale : l’assemblage", "aperçu", "Carte de la réserve", "Panier et paiement",
          "problème", "Après la commande")

REGLAGES_CIRCUIT = (
    "Base Material", "Layers", "Dimensions", "PCB Qty", "Product Type", "Different Design",
    "Delivery Format", "PCB Thickness", "PCB Color", "Silkscreen", "Material Type", "Surface Finish",
    "Outer Copper Weight", "Via Covering", "Via Plating Method", "Min via hole size/diameter",
    "Board Outline Tolerance", "Confirm Production file", "Mark on PCB", "Electrical Test",
    "Gold Fingers", "Castellated Holes", "Edge Plating", "Blind Slots", "UL Marking",
    "Humidity Indicator Card", "4-Wire Kelvin Test", "Paper between PCBs", "Appearance Quality",
    "Silkscreen Technology", "Package Box", "Inspection Report", "PCB Remark")
REGLAGES_ASSEMBLAGE = (
    "PCBA Type", "Assembly Side", "PCBA Qty", "Tooling holes", "Confirm Parts Placement",
    "Stencil Storage", "Fixture Storage", "Parts Selection", "Bake Components", "Photo Confirmation",
    "Board Cleaning", "Conformal Coating", "Packaging", "Special stencil",
    "Depanel boards & edge rail before delivery", "Solder Paste", "Flying Probe Test",
    "Nitrogen reflow soldering", "Function test", "Assembly remark")


def _reglages(etape: int) -> dict[str, str]:
    return {r[0]: r[1] for s in ETAPES[etape - 1]["ecrans"] for r in s.get("reglages", [])}


def test_le_tutoriel_a_les_dix_etapes_dans_l_ordre():
    assert len(ETAPES) == 10
    for etape, sujet in zip(ETAPES, SUJETS):
        assert sujet in etape["titre"]


def test_la_page_montre_le_tutoriel_et_garde_ses_avertissements():
    texte = PAGE.read_text("utf-8")
    assert "<CommanderPasAPas />" in texte
    assert "Jamais essayés" in texte and "En équiper une seule porte" in texte
    composant = (COMPOSANTS / "CommanderPasAPas.tsx").read_text("utf-8")
    for signe in ("‹ Précédent", "Suivant ›", 'aria-live="polite"', "Non vérifié", "captures_du"):
        assert signe in composant


@pytest.mark.parametrize("ecran", [s for _, s in ECRANS], ids=[s["titre"] for _, s in ECRANS])
def test_chaque_ecran_du_site_a_sa_capture_decrite_et_ses_mots_expliques(ecran):
    if not ecran["sur_le_site"]:
        assert "image" not in ecran
        return
    assert ecran.get("mots") or ecran.get("reglages"), "les termes anglais à l’écran sont expliqués"
    if "image" in ecran:
        assert (CAPTURES / f"{ecran['image']}.webp").is_file()
        assert ecran["alt"]
    else:  # seul ce qui vient après un paiement n’a pas de capture
        assert ecran["verifie"] is False


def test_les_captures_sont_datees_et_toutes_utilisees():
    assert re.fullmatch(r"2026-\d\d-\d\d", TUTORIEL["captures_du"])
    citees = {s["image"] for _, s in ECRANS if "image" in s}
    assert {f.stem for f in CAPTURES.iterdir()} == citees
    assert sum(f.stat().st_size for f in CAPTURES.iterdir()) < 2_500_000


def test_ce_qui_vient_apres_un_paiement_est_dit_non_verifie():
    assert all(s["verifie"] is False for s in ETAPES[9]["ecrans"])
    assert any(s["verifie"] is False for s in ETAPES[2]["ecrans"])


def test_chaque_terme_anglais_en_gras_est_explique_dans_son_etape():
    for etape in ETAPES:
        connus = " ".join(m[0] for s in etape["ecrans"] for m in s.get("mots", []))
        connus += " ".join(f"{r[0]} {r[1]}" for s in etape["ecrans"] for r in s.get("reglages", []))
        for s in etape["ecrans"]:
            for texte in [s.get("texte", ""), *s.get("gestes", []), *s.get("notes", [])]:
                for terme in re.findall(r"\*\*(.+?)\*\*", texte):
                    assert terme in connus, f"{etape['titre']} : « {terme} » n’est pas expliqué"


def test_chaque_reglage_a_sa_valeur_ou_ne_pas_toucher():
    circuit, principale, reserve = _reglages(4), _reglages(5), _reglages(7)
    assert not [nom for nom in REGLAGES_CIRCUIT if nom not in circuit]
    assert not [nom for nom in REGLAGES_ASSEMBLAGE if nom not in principale]
    assert circuit["Surface Finish"] == "HASL(with lead)"
    choix = ("PCBA Type", "Assembly Side", "PCBA Qty")
    assert [principale[c] for c in choix] == ["Economic", "Top Side", "2"]
    assert [reserve[c] for c in choix] == ["Standard", "Both Sides", "2"]
    assert reserve["Depanel boards & edge rail before delivery"] == "Yes"
    assert all([*circuit.values(), *principale.values(), *reserve.values()])
    assert sum(v.startswith(NE_PAS_TOUCHER) for v in circuit.values()) > 20


def test_le_total_lu_sur_le_site_est_compare_au_devis():
    devis = json.loads((DEPOT / "docs-site/static/porte/cartes-comparees.json").read_text("utf-8"))
    releve = TUTORIEL["releve"]
    assert re.fullmatch(r"2026-\d\d-\d\d", releve["date"])
    for p in releve["paiements"]:
        postes = [p[c] for c in ("marchandise_usd", "port_usd", "tva_usd", "frais_europeens_usd", "avance_usd")]
        assert round(sum(postes), 2) == p["total_usd"], p["transporteur"]
        taxe = p["marchandise_usd"] + p["port_usd"] + p["frais_europeens_usd"]
        assert p["tva_usd"] == pytest.approx(0.2 * taxe, abs=0.01)
    # Le devis, sans les supercondensateurs, achetés à part : le même panier.
    une = devis["comparaison"][0]["devis"]["commandee"]
    cellules = sum(p["eur"] for p in une["postes"] if "supercondensateurs" in p["poste"])
    site = releve["paiements"][0]["marchandise_usd"] / devis["euro_en_dollars"]
    assert une["marchandise_eur"] - cellules == pytest.approx(site, abs=0.5)


def test_aucun_fichier_du_tutoriel_ne_porte_de_donnee_personnelle():
    textes = DONNEES.read_text("utf-8") + (COMPOSANTS / "CommanderPasAPas.tsx").read_text("utf-8")
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w{2,}", textes)  # e-mail
    # Les numéros de projet et de commande du fabricant portent celui du client.
    assert not re.search(r"\b[WY]\d*-\d{6,}|SMT0\d{8,}", textes)
    for capture in CAPTURES.iterdir():
        octets = capture.read_bytes()
        assert octets[:4] == b"RIFF" and b"EXIF" not in octets and b"XMP " not in octets
