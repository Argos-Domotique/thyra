import datetime
import functools

import pytest

from parametres import PREREGLAGES
from porte import chiffrage as module_chiffrage
from porte.chiffrage import (OUTILLAGE, PIECES, QUINCAILLERIE, SANS_LIEN, SANS_PRIX, Regle,
                             RegleQuincaillerie, RegleOutil, chiffrer as chiffrer_tout,
                             csv_chiffrage)
from porte.modele import construire
from porte.piece import boite, depuis_forme
from porte.prix import Article, table_versionnee

DATE = datetime.date(2026, 12, 11)

# Les pièces seules : ni quincaillerie ni outillage.
chiffrer = functools.partial(chiffrer_tout, quincaillerie=[], outillage=[])


def article(reference, mesure="u", prix=10.0, date=DATE, conditionnement=1, unite="pièce",
            lien="https://www.exemple.fr/a"):
    return Article(reference, f"article {reference}", mesure, conditionnement, unite,
                   prix, date, "fournisseur", lien)


def piece(designation, longueur=1000, section="S", groupe="Cadre", forme=None):
    forme = forme if forme is not None else boite(0, longueur, 0, 10, 0, 10)
    return depuis_forme(f"{designation} 1", groupe, designation, "Aluminium", section,
                        longueur, forme)


def test_une_piece_au_metre_est_achetee_avec_ses_chutes():
    pieces = [piece("Montant", 500), piece("Montant", 500)]
    prix = {"TUBE": article("TUBE", "m", prix=20.0, unite="m")}
    ligne, = chiffrer(pieces, prix, [Regle("TUBE", "m", "Montant")]).lignes
    assert ligne.quantite == 2
    assert ligne.besoin == pytest.approx(1.0)
    assert ligne.quantite_achat == pytest.approx(1.1)  # 10 % de chutes
    assert ligne.montant == pytest.approx(22.0)


def test_une_tole_se_compte_a_sa_surface():
    tole = piece("Vantail", 400, forme=boite(0, 400, 0, 4, 0, 500))
    prix = {"TOLE": article("TOLE", "m²", prix=100.0, unite="m²")}
    ligne, = chiffrer([tole], prix, [Regle("TOLE", "m²", "Vantail")]).lignes
    assert ligne.besoin == pytest.approx(0.2, rel=0.02)  # 400 × 500 mm, chants en plus


def test_une_piece_sans_regle_est_signalee_et_hors_du_total():
    pieces = [piece("Montant"), piece("Inconnue")]
    chiffrage = chiffrer(pieces, {"A": article("A")}, [Regle("A", "u", "Montant")])
    sans_prix, = chiffrage.sans_prix
    assert (sans_prix.designation, sans_prix.reference, sans_prix.montant) == ("Inconnue", "", None)
    assert chiffrage.total == pytest.approx(10.0)


def test_une_reference_absente_de_la_table_est_signalee():
    chiffrage = chiffrer([piece("Montant")], {}, [Regle("ABSENTE", "u", "Montant")])
    ligne, = chiffrage.sans_prix
    assert ligne.reference == "ABSENTE"
    assert chiffrage.total == 0


def test_une_piece_peut_reunir_plusieurs_articles():
    regles = [Regle("CARTE", "u", "Carte"), Regle("ESP32", "u", "Carte")]
    prix = {"CARTE": article("CARTE", prix=3.0), "ESP32": article("ESP32", prix=12.0)}
    chiffrage = chiffrer([piece("Carte")], prix, regles)
    assert [l.reference for l in chiffrage.lignes] == ["CARTE", "ESP32"]
    assert chiffrage.total == pytest.approx(15.0)


def test_une_regle_filtre_sur_la_section():
    regles = [Regle("T4", "u", "Vantail", section=r"Tôle 4 mm.*"),
              Regle("T3", "u", "Vantail", section=r"Tôle 3 mm.*")]
    prix = {"T4": article("T4"), "T3": article("T3")}
    ligne, = chiffrer([piece("Vantail", section="Tôle 3 mm, angles R 6")], prix, regles).lignes
    assert ligne.reference == "T3"


def test_une_piece_fournie_avec_une_autre_n_est_pas_listee():
    chiffrage = chiffrer([piece("Boîte étanche"), piece("Couvercle")],
                         {"B": article("B")}, [Regle("B", "u", "Boîte étanche")],
                         fournies_avec={"Couvercle": "Boîte étanche"})
    assert [l.designation for l in chiffrage.lignes] == ["Boîte étanche"]


def test_une_mesure_qui_ne_correspond_pas_a_la_table_est_refusee():
    with pytest.raises(ValueError, match="mesure"):
        chiffrer([piece("Montant")], {"A": article("A", "m")}, [Regle("A", "u", "Montant")])


def test_le_total_est_date_du_releve_le_plus_ancien():
    prix = {"A": article("A", date=datetime.date(2026, 12, 1)),
            "B": article("B", date=datetime.date(2026, 12, 9))}
    chiffrage = chiffrer([piece("Montant"), piece("Patin")], prix,
                         [Regle("A", "u", "Montant"), Regle("B", "u", "Patin")])
    assert chiffrage.date_releve == datetime.date(2026, 12, 1)


def test_le_csv_signale_les_pieces_sans_prix_et_date_le_total():
    prix = {"A": article("A", prix=12.5, date=datetime.date(2026, 12, 1))}
    texte = csv_chiffrage(chiffrer([piece("Montant"), piece("Inconnue")], prix,
                                   [Regle("A", "u", "Montant")]))
    lignes = texte.splitlines()
    assert lignes[0].startswith("categorie;groupe;designation;")
    assert lignes[0].endswith(";lien;signalement")
    assert SANS_PRIX in next(l for l in lignes if ";Inconnue;" in l)
    total = lignes[-1].split(";")
    assert total[0] == "Total"
    assert total[2] == "Total partiel : 1 ligne sans prix"
    assert "12,50" in total and "2026-12-01" in total


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_piece_du_modele_est_reliee_a_une_reference(nom):
    chiffrage = chiffrer(construire(PREREGLAGES[nom]).pieces, table_versionnee())
    assert [l.designation for l in chiffrage.lignes if not l.reference] == []


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_prereglage_a_un_total_date(nom):
    chiffrage = chiffrer(construire(PREREGLAGES[nom]).pieces, table_versionnee())
    assert chiffrage.total > 0
    assert chiffrage.date_releve is not None


def test_le_vantail_suit_son_epaisseur():
    references = {nom: {l.reference for l in chiffrer(construire(p).pieces, table_versionnee()).lignes
                        if l.designation == "Vantail"}
                  for nom, p in PREREGLAGES.items()}
    assert references == {"350 × 450": {"ALU-TOLE-4"}, "400 × 500": {"ALU-TOLE-3"}}


# --- Quincaillerie et outillage ----------------------------------------------

def _n(designation):
    return lambda pieces: sum(1 for p in pieces if p.designation == designation)


def test_la_quincaillerie_se_compte_depuis_les_pieces_et_s_achete_par_boite():
    pieces = [piece("Montant"), piece("Montant"), piece("Capot", groupe="Capot")]
    regles = [RegleQuincaillerie("Cadre", "Vis des montants (4 par montant)", "VIS", "u",
                                 lambda ps: 4 * _n("Montant")(ps)),
              RegleQuincaillerie("Capot", "Vis du capot (3)", "VIS", "u",
                                 lambda ps: 3 * _n("Capot")(ps))]
    prix = {"VIS": article("VIS", prix=6.0, conditionnement=50, unite="boîte de 50")}
    ligne, = [l for l in chiffrer_tout(pieces, prix, [], quincaillerie=regles, outillage=[]).lignes
              if l.categorie == QUINCAILLERIE]
    assert ligne.groupe == "Cadre, Capot"
    assert ligne.designation == "Vis des montants (4 par montant) ; Vis du capot (3)"
    assert ligne.besoin == 11  # une ligne par référence : les besoins s’additionnent
    assert ligne.quantite_achat == 1
    assert ligne.montant == pytest.approx(6.0)


def test_une_regle_de_quincaillerie_qui_ne_compte_rien_n_a_pas_de_ligne():
    regles = [RegleQuincaillerie("Capot", "Vis du capot", "VIS", "u", _n("Capot"))]
    chiffrage = chiffrer_tout([piece("Montant")], {"VIS": article("VIS")}, [],
                              quincaillerie=regles, outillage=[])
    assert [l for l in chiffrage.lignes if l.categorie == QUINCAILLERIE] == []


def test_l_outillage_est_a_part_et_hors_du_total():
    pieces = [piece("Montant"), piece("Capot", groupe="Capot")]
    outils = [RegleOutil("Cadre", "Couper", "SCIE"), RegleOutil("Capot", "Couper", "SCIE"),
              RegleOutil("Vantail", "Coller", "SERRE-JOINTS")]
    prix = {"M": article("M", prix=10.0), "SCIE": article("SCIE", prix=15.0)}
    chiffrage = chiffrer_tout(pieces, prix, [Regle("M", "u", "Montant")], quincaillerie=[],
                              outillage=outils)
    outil, = [l for l in chiffrage.lignes if l.categorie == OUTILLAGE]  # une fois, groupe présent
    assert (outil.groupe, outil.reference, outil.quantite_achat) == ("Cadre", "SCIE", 1)
    assert chiffrage.total == pytest.approx(10.0)
    assert chiffrage.sous_totaux == {PIECES: 10.0, QUINCAILLERIE: 0, OUTILLAGE: 15.0}


def test_une_ligne_sans_lien_est_signalee_mais_comptee_a_son_prix():
    prix = {"A": article("A", prix=12.0, lien="")}
    chiffrage = chiffrer([piece("Montant")], prix, [Regle("A", "u", "Montant")])
    ligne, = chiffrage.sans_lien
    assert ligne.reference == "A"
    assert chiffrage.sans_prix == []
    assert chiffrage.total == pytest.approx(12.0)
    texte = csv_chiffrage(chiffrage)
    assert next(l for l in texte.splitlines() if ";Montant;" in l).endswith(f";;{SANS_LIEN}")
    assert "1 ligne sans lien" in texte.splitlines()[-1]


def test_le_csv_donne_lien_sous_totaux_et_outillage_hors_total():
    prix = {"A": article("A", prix=10.0, lien="https://www.exemple.fr/a"),
            "SCIE": article("SCIE", prix=15.0, lien="https://www.exemple.fr/scie")}
    chiffrage = chiffrer_tout([piece("Montant")], prix, [Regle("A", "u", "Montant")],
                              quincaillerie=[], outillage=[RegleOutil("Cadre", "Couper", "SCIE")])
    lignes = [l.split(";") for l in csv_chiffrage(chiffrage).splitlines()]
    entete = lignes[0]
    montant = entete.index("montant_eur")
    piece_, outil = lignes[1], lignes[2]
    assert piece_[0] == PIECES and piece_[entete.index("lien")] == "https://www.exemple.fr/a"
    assert outil[0] == OUTILLAGE
    sous_totaux = {l[2]: l[montant] for l in lignes if l[0] == "Sous-total"}
    assert sous_totaux == {PIECES: "10,00", QUINCAILLERIE: "0,00",
                           f"{OUTILLAGE} (hors total)": "15,00"}
    assert lignes[-1][0] == "Total" and lignes[-1][montant] == "10,00"


# --- Sur le modèle -----------------------------------------------------------

@pytest.fixture(scope="module")
def modeles():
    from dataclasses import replace
    vus = {}
    for nom, p in PREREGLAGES.items():
        vus[nom] = construire(p)
        vus[f"{nom} à gauche"] = construire(replace(p, cote_rangement="gauche"))
    return vus


def _quincaillerie(modele):
    return {l.reference: l for l in chiffrer_tout(modele.pieces, table_versionnee()).lignes
            if l.categorie == QUINCAILLERIE}


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_assemblage_du_modele_a_sa_quincaillerie(modeles, nom):
    modele = modeles[nom]
    groupes = {g for l in _quincaillerie(modele).values() for g in l.groupe.split(", ")}
    assert set(modele.groupes()) <= groupes


@pytest.mark.parametrize("nom", [n for p in PREREGLAGES for n in (p, f"{p} à gauche")])
def test_un_trou_de_fixation_une_vis_une_rondelle_une_cheville(modeles, nom):
    modele = modeles[nom]
    q = _quincaillerie(modele)
    trous = len(modele.trous_fixation)
    assert trous > 0
    assert [q[r].besoin for r in ("TIRE-FOND-INOX-6x120", "RONDELLE-INOX-M6", "CHEVILLE-NYLON-10")] \
        == [trous] * 3


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_la_quincaillerie_suit_les_pieces_du_modele(modeles, nom):
    modele = modeles[nom]
    q = _quincaillerie(modele)
    n = lambda d: sum(1 for p in modele.pieces if p.designation == d)
    # 2 vis par capteur, 4 par moteur, et des vis plus courtes pour les
    # entretoises : 2 par entretoise, 4 entretoises par carte et pour le chargeur
    assert q["VIS-INOX-M3x10"].besoin == 2 * n("Capteur reed") + 4 * n("Moteur")
    # … et 3 par moyeu, sur la manivelle et sur le levier.
    assert q["VIS-INOX-M3x6"].besoin == 24 + 3 * n("Moyeu") == 30 and q["ENTRETOISE-M3-10"].besoin == 12 + 4
    assert q["VIS-INOX-M3x20"].besoin == 2 * n("Contact débrayée") + 4 * n("Platine moteur") == 6
    assert q["ECROU-FREIN-M3"].besoin == 2 * n("Capteur reed") + 2 * n("Contact débrayée")
    assert q["RONDELLE-INOX-M3"].besoin == 2 * 2 + 2  # sous les écrous des capteurs, sous le contact
    # Une rallonge de 1 m à 4 conducteurs, deux fils par capteur à raccorder.
    assert q["CABLE-4x0,22"].besoin == 1
    assert q["RACCORD-ETANCHE-0,25"].besoin == 2 * n("Capteur reed") == 4
    cremaillere = next(p for p in modele.pieces if p.designation == "Crémaillère")
    assert q["COLLE-EPOXY"].besoin >= cremaillere.longueur_mm / 1000


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_l_outillage_du_modele_est_liste_une_fois_hors_du_total(modeles, nom):
    chiffrage = chiffrer_tout(modeles[nom].pieces, table_versionnee())
    outils = [l.reference for l in chiffrage.lignes if l.categorie == OUTILLAGE]
    assert outils and len(outils) == len(set(outils))
    achats = sum(l.montant for l in chiffrage.lignes if l.categorie != OUTILLAGE)
    assert chiffrage.total == pytest.approx(achats)


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_chaque_ligne_d_achat_a_un_lien_et_un_prix_date(modeles, nom):
    chiffrage = chiffrer_tout(modeles[nom].pieces, table_versionnee())
    assert [l.reference for l in chiffrage.sans_prix] == []
    assert [l.reference for l in chiffrage.sans_lien] == []
    assert all(l.article.date_releve for l in chiffrage.lignes)


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_la_boite_s_achete_par_un_lien_avec_son_indice_d_etancheite(modeles, nom):
    """Ticket #34."""
    ligne, = [l for l in chiffrer_tout(modeles[nom].pieces, table_versionnee()).lignes
              if l.designation == "Boîte étanche"]
    assert ligne.reference == "GEWISS-GW44208" and "IP56" in ligne.article.article
    assert ligne.article.lien.startswith("https://") and "gw44208" in ligne.article.lien
    assert ligne.article.date_releve and "estimation" not in ligne.article.type_fournisseur


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_les_capteurs_sont_des_littelfuse_59140_010_et_leur_aimant(modeles, nom):
    """Ticket #29 : le contact d’alarme SAS301, ni étanche ni à ces cotes, et
    l’aimant en disque, sans distance de détection connue, sont remplacés."""
    chiffrage = chiffrer_tout(modeles[nom].pieces, table_versionnee())
    articles = {l.reference: l.article for l in chiffrage.lignes}
    assert "59140-010" in articles["REED-ETANCHE"].article
    assert "57140-000" in articles["AIMANT-REED"].article
    for reference in ("REED-ETANCHE", "AIMANT-REED", "CABLE-4x0,22", "RACCORD-ETANCHE-0,25"):
        assert articles[reference].lien and articles[reference].date_releve
    assert not [a for a in articles.values() if "SAS301" in a.article or "sas301" in a.lien]


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_le_u_et_les_patins_s_achetent_par_un_lien_en_une_barre_et_une_plaque(modeles, nom):
    """Ticket #30 : le U de la section dessinée, en barre de 1 m, et les deux
    patins débités dans une seule plaque de PEHD."""
    chiffrage = chiffrer_tout(modeles[nom].pieces, table_versionnee())
    for designation, reference in (("U du haut", "ALU-U-40x40x3"), ("Patin PEHD", "PEHD-PLAQUE-15")):
        ligne, = [l for l in chiffrage.lignes if l.designation == designation]
        assert ligne.reference == reference
        assert ligne.article.lien.startswith("https://") and ligne.article.date_releve
        assert ligne.quantite_achat == 1 and ligne.montant > 0


def test_chaque_regle_designe_une_piece_du_modele_ou_compte_quelque_chose(modeles):
    """Une règle qui ne compte rien sur aucun préréglage est une faute de frappe."""
    pieces = modeles["350 × 450"].pieces
    muettes = [r.designation for r in module_chiffrage.REGLES_QUINCAILLERIE if not r.compte(pieces)]
    assert muettes == []


def test_rien_n_est_a_imprimer_en_3d(modeles):
    textes = [f"{p.designation} {p.section} {p.materiau}".lower() for p in modeles["350 × 450"].pieces]
    assert not [t for t in textes if "imprim" in t or "pla " in t or "petg" in t]


def test_une_piece_qui_tient_dans_une_barre_n_achete_qu_une_barre():
    """Les chutes d’une barre ne comptent pas quand les pièces y tiennent."""
    prix = {"BARRE": article("BARRE", "m", prix=80.0, conditionnement=0.5, unite="barre de 500 mm")}
    regles = [Regle("BARRE", "m", "Crémaillère")]
    ligne, = chiffrer([piece("Crémaillère", 472)], prix, regles).lignes
    assert ligne.quantite_achat == 1
    trois, = chiffrer([piece("Crémaillère", 240)] * 3, prix, regles).lignes
    assert trois.quantite_achat == 2  # deux pièces par barre


@pytest.mark.parametrize("nom", list(PREREGLAGES))
def test_le_levier_son_axe_et_son_ressort_sont_chacun_dans_la_liste_d_achat(modeles, nom):
    """Ticket #33 : chacun avec un lien, ou la matière où le découper ; l’arbre
    et l’axe du levier se coupent dans la même barre, achetée une fois."""
    chiffrage = chiffrer_tout(modeles[nom].pieces, table_versionnee())
    lignes = {l.designation: l for l in chiffrage.lignes}
    attendu = {"Levier de débrayage": "ALU-TOLE-3", "Manivelle": "ALU-TOLE-3",
               "Axe du levier": "INOX-ROND-8", "Ressort du levier": "RESSORT-LEVIER",
               "Patte du ressort": "ALU-TOLE-1,5", "Presse-étoupe du levier": "PRESSE-ETOUPE-M16",
               "Moyeu": "MOYEU-8", "Bague d’arrêt": "BAGUE-ARRET-8", "Mousse du joint": "MOUSSE-EPDM-30x3"}
    for designation, reference in attendu.items():
        assert lignes[designation].reference == reference
        assert lignes[designation].article.lien.startswith("https://"), designation
    axe, arbre = lignes["Axe du levier"], lignes["Arbre"]
    assert axe.reference == arbre.reference
    assert axe.longueur_mm + arbre.longueur_mm < 1000 * axe.article.conditionnement
    assert axe.quantite_achat + arbre.quantite_achat == 1
