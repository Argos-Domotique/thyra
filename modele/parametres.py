"""Le seul fichier de paramètres de la porte.

Change un préréglage ci-dessous (ou ajoutes-en un), puis relance la génération :

    freecadcmd modele/generer.py

Un préréglage est nommé par les cotes de son passage, largeur × hauteur, en
millimètres. Le passage va de 250 à 600 mm de large et de 300 à 700 mm de
haut : des cotes hors de cette plage sont refusées avec un message qui la cite.
Le côté de rangement (« gauche » ou « droite ») est celui où le vantail se
range quand la porte est ouverte, vu du côté protégé ; « gauche » dessine la
porte en miroir.
"""

from __future__ import annotations

from dataclasses import dataclass

LARGEUR_MIN, LARGEUR_MAX = 250, 600
HAUTEUR_MIN, HAUTEUR_MAX = 300, 700
PLAGE = f"{LARGEUR_MIN}–{LARGEUR_MAX} × {HAUTEUR_MIN}–{HAUTEUR_MAX} mm"
COTES_DE_RANGEMENT = ("gauche", "droite")


class ParametreHorsLimites(ValueError):
    """Un paramètre sort des limites admises."""


@dataclass(frozen=True)
class Parametres:
    largeur: int  # passage clair, mm
    hauteur: int  # passage clair, mm
    cote_rangement: str = "droite"
    # Vantail en aluminium : 4 mm par défaut, 3 mm pour le 400 × 500 (sous
    # réserve de l’essai, version essai-porte).
    epaisseur_vantail: float = 4

    def __post_init__(self):
        if not (LARGEUR_MIN <= self.largeur <= LARGEUR_MAX
                and HAUTEUR_MIN <= self.hauteur <= HAUTEUR_MAX):
            raise ParametreHorsLimites(
                f"passage de {self.largeur} × {self.hauteur} mm hors de la plage "
                f"{PLAGE} (largeur × hauteur) : le moteur et les guides sont "
                "dimensionnés pour cette plage")
        if self.cote_rangement not in COTES_DE_RANGEMENT:
            raise ParametreHorsLimites(
                f"côté de rangement {self.cote_rangement!r} : gauche ou droite")
        if self.epaisseur_vantail <= 0:
            raise ParametreHorsLimites(
                f"épaisseur du vantail de {self.epaisseur_vantail} mm : elle doit être positive")


# Les préréglages, nommés par leurs cotes : un .glb par préréglage.
PREREGLAGES = {
    f"{p.largeur} × {p.hauteur}": p
    for p in (
        Parametres(350, 450, epaisseur_vantail=4),
        Parametres(400, 500, epaisseur_vantail=3),
    )
}

# Place libre (mm) gardée dans le boîtier autour du moteur et des modules, et
# entre eux. La boîte retenue est la taille de la série Gewiss 44 au-dessus de
# la plus petite qui les loge avec cette marge : la place en plus accueille un
# autre moteur ou d’autres modules.
MARGE_BOITIER = 5
