"""Le crépuscule civil et le lever que suit une porte autonome.

On les voit de l’extérieur : c’est l’instant où la porte se met en marche.
"""

from datetime import datetime, timezone

import pytest

from simulee.porte import PorteSimulee

JAMAIS, CREPUSCULE = 0, 1
HEURE_S = 3600
MARGE_S = 120
PORTEE_CAPTEUR_MM = 1  # la porte s’arrête dès que le capteur voit le vantail

LIEUX = {
    "Quito": (-0.18, -78.47),
    "Paris": (48.85, 2.35),
    "Reykjavik": (64.15, -21.94),
    "Tromsø": (69.65, 18.96),
    "Sydney": (-33.87, 151.21),
    "Auckland": (-36.85, 174.76),
}

# Publiées par l’U.S. Naval Observatory (aa.usno.navy.mil/api/rstt/oneday, tz=0),
# relevées le 14 décembre 2026 : lieu, jour UTC, lever, fin du crépuscule civil.
PUBLIEES = [
    ("Quito", "2027-01-01", "11:13", "23:44"),
    ("Quito", "2027-03-20", "11:18", "23:45"),
    ("Quito", "2027-06-21", "11:12", "23:42"),
    ("Quito", "2027-10-15", "10:56", "23:24"),
    ("Paris", "2027-01-01", "07:44", "16:41"),
    ("Paris", "2027-03-20", "05:54", "18:34"),
    ("Paris", "2027-06-21", "03:47", "20:40"),
    ("Paris", "2027-10-15", "06:10", "17:33"),
    ("Paris", "2027-12-21", "07:41", "16:33"),
    ("Reykjavik", "2027-01-01", "11:20", "17:00"),
    ("Reykjavik", "2027-03-20", "07:29", "20:31"),
    ("Reykjavik", "2027-10-15", "08:17", "18:57"),
    ("Reykjavik", "2027-12-21", "11:22", "16:49"),
    ("Tromsø", "2027-03-20", "04:45", "18:01"),
    ("Tromsø", "2027-10-15", "05:54", "16:06"),
    ("Sydney", "2027-01-01", "18:48", "09:38"),
    ("Sydney", "2027-06-21", "21:00", "07:21"),
    ("Sydney", "2027-10-15", "19:13", "08:34"),
    ("Auckland", "2027-03-20", "18:24", "06:59"),
    ("Auckland", "2027-06-21", "19:34", "05:41"),
    ("Auckland", "2027-12-21", "16:58", "08:10"),
]


def instant(jour: str, heure: str) -> int:
    return int(datetime.fromisoformat(f"{jour}T{heure}").replace(tzinfo=timezone.utc).timestamp())


def porte_au_soleil(lieu: str, heure_utc: int, *, ouverte: bool, crepuscule: int = 0, lever: int = 0,
                    fermer: int = CREPUSCULE, ouvrir: int = 1) -> PorteSimulee:
    latitude, longitude = LIEUX[lieu]
    porte = PorteSimulee(ouverte=ouverte, heure_utc=heure_utc)
    porte.regler(latitude=round(latitude * 1e6), longitude=round(longitude * 1e6),
                 decalage_crepuscule=crepuscule, decalage_lever=lever,
                 perte_contact_fermer=fermer, perte_contact_ouvrir_au_lever=ouvrir)
    return porte


def ouverte(porte) -> bool:
    return porte.position_mm >= porte.course_mm - PORTEE_CAPTEUR_MM


def fermee(porte) -> bool:
    return porte.position_mm <= PORTEE_CAPTEUR_MM


def attendre_un_depart(porte, au_plus_s: int) -> int | None:
    """Dans combien de secondes le vantail part, ou rien s’il reste là tout ce temps."""
    depart = porte.position_mm
    for s in range(1, au_plus_s + 1):
        porte.avancer(1)
        if porte.position_mm != depart:
            return s
    return None


@pytest.mark.parametrize("lieu, jour, lever, crepuscule", PUBLIEES)
def test_la_porte_suit_les_heures_publiees(lieu, jour, lever, crepuscule):
    for publiee, ouverte in [(lever, False), (crepuscule, True)]:
        with porte_au_soleil(lieu, instant(jour, publiee) - 600, ouverte=ouverte) as porte:
            parti = attendre_un_depart(porte, 1200)
            assert parti is not None
            assert abs(parti - 600) <= MARGE_S


@pytest.mark.parametrize("lever, crepuscule", [(45, 30), (-90, -120), (180, 180)])
def test_les_decalages_s_ajoutent_aux_heures_du_soleil(lever, crepuscule):
    for publiee, decalage, ouverte in [("06:10", lever, False), ("17:33", crepuscule, True)]:
        debut = instant("2027-10-15", publiee) + decalage * 60 - 600
        with porte_au_soleil("Paris", debut, ouverte=ouverte, lever=lever, crepuscule=crepuscule) as porte:
            parti = attendre_un_depart(porte, 1200)
            assert parti is not None
            assert abs(parti - 600) <= MARGE_S


def test_un_decalage_change_dans_la_journee_vaut_pour_le_soir_meme():
    with porte_au_soleil("Paris", instant("2027-10-15", "16:00"), ouverte=True) as porte:
        porte.avancer(60)
        porte.regler(decalage_crepuscule=60)
        attendu = instant("2027-10-15", "18:33") - porte.lire("heure")
        assert abs(attendre_un_depart(porte, 4 * HEURE_S) - attendu) <= MARGE_S


def test_l_heure_se_recalcule_chaque_jour():
    """Jamais une heure fixe : à Tromsø en octobre, le crépuscule avance de 4 min par jour."""
    with porte_au_soleil("Tromsø", instant("2027-10-15", "12:00"), ouverte=True) as porte:
        departs = []
        for _ in range(5):
            departs.append(attendre_un_depart(porte, 12 * HEURE_S))
            porte.avancer(12 * HEURE_S - departs[-1])
            assert fermee(porte)
            porte.avancer(12 * HEURE_S)
            assert ouverte(porte)
    ecarts = [hier - aujourd_hui for hier, aujourd_hui in zip(departs, departs[1:])]
    assert all(180 <= e <= 300 for e in ecarts), ecarts


# Les jours sans crépuscule civil, ou sans lever


def test_nuit_blanche_la_porte_ferme_quand_le_soleil_est_le_plus_bas():
    """Reykjavik, 21 juin : le soleil se couche à 00:04 et se lève à 02:55, sans crépuscule civil."""
    with porte_au_soleil("Reykjavik", instant("2027-06-21", "00:30"), ouverte=True) as porte:
        # Son passage le plus haut est publié à 13:30 ; le plus bas est douze heures avant.
        assert abs(attendre_un_depart(porte, 2 * HEURE_S) - HEURE_S) <= MARGE_S
        porte.avancer(60)
        assert fermee(porte)
        ouverture = instant("2027-06-21", "02:55") - porte.lire("heure")
        assert abs(attendre_un_depart(porte, 2 * HEURE_S) - ouverture) <= MARGE_S


def test_soleil_de_minuit_la_porte_reste_ouverte():
    with porte_au_soleil("Tromsø", instant("2027-06-20", "12:00"), ouverte=True, crepuscule=30) as porte:
        assert attendre_un_depart(porte, 48 * HEURE_S) is None


def test_nuit_polaire_la_porte_s_ouvre_quand_le_soleil_est_le_plus_haut():
    """Tromsø, 21 décembre : pas de lever, crépuscule civil de 08:31 à 12:53, publié."""
    with porte_au_soleil("Tromsø", instant("2027-12-21", "09:00"), ouverte=False) as porte:
        milieu = (instant("2027-12-21", "08:31") + instant("2027-12-21", "12:53")) // 2
        assert abs(attendre_un_depart(porte, 3 * HEURE_S) - (milieu - instant("2027-12-21", "09:00"))) <= MARGE_S
        porte.avancer(60)
        fermeture = instant("2027-12-21", "12:53") - porte.lire("heure")
        assert abs(attendre_un_depart(porte, 3 * HEURE_S) - fermeture) <= MARGE_S


@pytest.mark.parametrize("latitude", [-90, -78, 78, 90])
def test_aux_poles_la_porte_marche_encore(latitude):
    for jour in ["2027-03-20", "2027-06-21", "2027-09-23", "2027-12-21"]:
        with PorteSimulee(ouverte=True, heure_utc=instant(jour, "00:00")) as porte:
            porte.regler(latitude=latitude * 10**6, longitude=180 * 10**6,
                         perte_contact_fermer=CREPUSCULE, perte_contact_ouvrir_au_lever=1)
            porte.avancer(24 * HEURE_S)
            assert porte.lire("defauts") == 0
            assert ouverte(porte) or fermee(porte)
