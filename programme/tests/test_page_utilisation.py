"""La page « Utiliser la porte » du site dit ce que fait le programme : ses tableaux
sont comparés au contrat et rejoués sur la porte simulée."""

import re
from pathlib import Path

import pytest
import yaml

from simulee.porte import PorteSimulee, led_montree

DEPOT = Path(__file__).resolve().parents[2]
PORTE = DEPOT / "docs" / "porte"
PAGE = PORTE / "utiliser-la-porte.mdx"
CONTRAT = yaml.safe_load((DEPOT / "api" / "contrat.yaml").read_text("utf-8"))
DEFAUTS = {d["titre"]: d for d in CONTRAT["defauts"]}
REGLAGES = {r["nom"]: r for r in CONTRAT["reglages"]}

ALARME = 3
A_APPRENDRE = 1 << 5
COURSE_S = 60
MARGE_S = 0.2


def tableau(entete: str) -> dict[str, list[str]]:
    """Le tableau dont la première colonne porte ce titre : ses lignes, par leur première case, sans le gras."""
    lignes = PAGE.read_text("utf-8").splitlines()
    debut = next(i for i, ligne in enumerate(lignes) if ligne.startswith(f"| {entete} |"))
    rendu = {}
    for ligne in lignes[debut + 2:]:
        if not ligne.startswith("|"):
            break
        premiere, *autres = [case.strip() for case in ligne.strip("|").split("|")]
        rendu[premiere.replace("**", "")] = autres
    return rendu


# Le bouton : les durées écrites sur la page, essayées sur la porte.


def durees() -> dict[str, list[int]]:
    return {geste.split(" ")[0]: [int(n) for n in re.findall(r"\d+", geste)] for geste in tableau("Appui")}


def test_la_page_donne_les_trois_gestes_du_bouton():
    assert durees() == {"Court": [2], "Long": [2, 10], "Tenu": [10]}


def test_les_durees_de_la_page_sont_celles_du_programme(porte):
    court, long, oubli = durees().values()
    porte.appuyer(court[0] - MARGE_S)
    porte.avancer(COURSE_S)
    assert porte.lire("etat") == 0, "un appui court ouvre"

    porte.taire_capteur("fermee")
    porte.appuyer(court[0] - MARGE_S)
    porte.avancer(2 * COURSE_S)
    porte.taire_capteur("fermee", False)
    assert porte.lire("defauts") == 1, "bloquée"
    porte.appuyer(long[0] + MARGE_S)
    assert porte.lire("defauts") == 0, "un appui long acquitte"

    porte.appuyer(long[1] - MARGE_S)
    assert porte.lire("defauts") == 0, "pas encore l’appui de 10 s"
    porte.appuyer(oubli[0] + MARGE_S)
    assert porte.lire("defauts") == A_APPRENDRE


# La LED


def test_la_page_donne_chaque_couleur_de_la_led():
    assert list(tableau("LED")) == ["Verte", "Verte, clignotante", "Rouge", "Orange", "Éteinte"]


@pytest.mark.parametrize("couleur", ["rouge", "orange"])
def test_chaque_defaut_est_range_sous_la_couleur_que_montre_la_led(couleur):
    attendus = {titre for titre, d in DEFAUTS.items() if led_montree(ALARME, 1 << d["code"] - 1, 0) == couleur}
    ranges = set(tableau(f"LED {couleur}"))
    assert ranges & set(DEFAUTS) == attendus
    if couleur == "rouge":
        assert led_montree(ALARME, 0, 0) == "rouge"
        assert "Aucun défaut" in ranges  # arrêtée entre ses capteurs


@pytest.mark.parametrize("couleur", ["rouge", "orange"])
def test_chaque_defaut_a_sa_cause_et_ce_qu_il_faut_faire(couleur):
    for titre, cases in tableau(f"LED {couleur}").items():
        assert len(cases) == 2 and all(cases), titre


# Ce qu’elle fait seule


@pytest.mark.parametrize("entete, reglage", [("Fermer", "perte_contact_fermer"), ("En coupure", "en_coupure")])
def test_chaque_choix_dit_son_risque_et_lequel_est_celui_d_usine(entete, reglage):
    lignes = tableau(entete)
    titres = {v["nom"]: v["titre"] for v in REGLAGES[reglage]["valeurs"]}
    assert [t.removesuffix(" (usine)") for t in lignes] == list(titres.values())
    assert [t for t in lignes if t.endswith(" (usine)")] == [f"{titres[REGLAGES[reglage]['usine']]} (usine)"]
    for titre, cases in lignes.items():
        assert len(cases) == 2 and all(cases), titre


def test_ouvrir_au_lever_dit_son_risque_et_son_choix_d_usine():
    assert REGLAGES["perte_contact_ouvrir_au_lever"]["usine"] is False
    lignes = tableau("Ouvrir au lever")
    assert list(lignes) == ["Non (usine)", "Oui"]
    assert all(len(cases) == 2 and all(cases) for cases in lignes.values())


def test_les_reglages_du_soleil_ont_leur_valeur_d_usine():
    lignes = tableau("Réglage")
    for nom in ("decalage_crepuscule", "decalage_lever", "delai_perte_contact"):
        assert lignes[REGLAGES[nom]["titre"]][0] == f"{REGLAGES[nom]['usine']} min"
    assert {"Latitude et longitude", "Heure"} <= set(lignes)


def test_la_page_dit_la_mise_en_route_dans_l_ordre():
    texte = PAGE.read_text("utf-8")
    route = texte[texte.index("## Première mise en route"):texte.index("## Le bouton")]
    ordre = [route.index(m) for m in ("](./installer-le-programme)", "](./monter-la-porte)", "**Apprendre**",
                                      "](./installer-le-programme#régler-la-porte)")]
    assert ordre == sorted(ordre)


# Qui y renvoie


def test_la_notice_et_le_readme_renvoient_a_la_page():
    assert "](./utiliser-la-porte)" in (PORTE / "monter-la-porte.mdx").read_text("utf-8")
    readme = (DEPOT / "README.md").read_text("utf-8")
    assert "](docs/porte/utiliser-la-porte.mdx)" in readme
    assert "en cours d’écriture" not in readme
