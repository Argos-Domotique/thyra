"""Écrit les livrables du modèle dans un dossier, par préréglage : une vue 3D
.glb, vantail fermé, la liste des pièces chiffrée en CSV, les cinq plans A3
de fabrication en PDF et leurs aperçus SVG, la fiche d’intégration en JSON et la notice de montage
(JSON, une image SVG par sous-étape, le dessin coté du mur percé et la notice
à imprimer en PDF A4) ; une fois
pour tous, le catalogue de quincaillerie (catalogue.glb et catalogue.json)."""

from __future__ import annotations

from pathlib import Path

from parametres import PREREGLAGES, Parametres
from porte import catalogue
from porte.chiffrage import chiffrer, csv_chiffrage
from porte.export import glb
from porte.fiche import fiche, json_fiche, lire_modules
from porte.modele import construire
from porte.notice import (image, image_mur, json_notice, nom_image, nom_image_mur, notice,
                          ouverture, poser)
from porte.notice_pdf import notice_pdf
from porte.planches import dessiner_planches
from porte.prix import table_versionnee


def _suffixe(prereglage: str) -> str:
    return prereglage.replace(" × ", "x")


def nom_fichier(prereglage: str) -> str:
    """« 350 × 450 » → « porte-350x450.glb »."""
    return f"porte-{_suffixe(prereglage)}.glb"


def nom_csv(prereglage: str) -> str:
    """« 350 × 450 » → « pieces-350x450.csv »."""
    return f"pieces-{_suffixe(prereglage)}.csv"


def nom_plan(prereglage: str, planche: str) -> str:
    """(« 350 × 450 », « 1-ensemble ») → « plan-350x450-1-ensemble.pdf »."""
    return f"plan-{_suffixe(prereglage)}-{planche}.pdf"


def nom_apercu_plan(prereglage: str, planche: str) -> str:
    """(« 350 × 450 », « 1-ensemble ») → « plan-350x450-1-ensemble.svg » :
    l’aperçu du plan que montre la page Plans, la même page que le PDF."""
    return f"plan-{_suffixe(prereglage)}-{planche}.svg"


def nom_fiche(prereglage: str) -> str:
    """« 350 × 450 » → « integration-350x450.json »."""
    return f"integration-{_suffixe(prereglage)}.json"


def nom_notice_pdf(prereglage: str) -> str:
    """« 350 × 450 » → « notice-350x450.pdf » : la notice à imprimer (A4)."""
    return f"notice-{_suffixe(prereglage)}.pdf"


def nom_notice(prereglage: str) -> str:
    """« 350 × 450 » → « notice-350x450.json » (ses images : notice.nom_image)."""
    return f"notice-{_suffixe(prereglage)}.json"


NOM_CATALOGUE_GLB = "catalogue.glb"
NOM_CATALOGUE_JSON = "catalogue.json"


def ecrire_livrables(dossier: Path,
                     prereglages: dict[str, Parametres] | None = None) -> list[Path]:
    prereglages = PREREGLAGES if prereglages is None else prereglages
    prix = table_versionnee()
    modules = lire_modules()
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = [dossier / NOM_CATALOGUE_GLB, dossier / NOM_CATALOGUE_JSON]
    ecrits[0].write_bytes(catalogue.glb(prix))
    ecrits[1].write_text(catalogue.json_catalogue(prix), "utf-8")
    for nom, parametres in prereglages.items():
        modele = construire(parametres)
        chemin = dossier / nom_fichier(nom)
        chemin.write_bytes(glb(modele, nom))
        ecrits.append(chemin)
        chemin = dossier / nom_csv(nom)
        chiffrage = chiffrer(modele.pieces, prix)
        chemin.write_text(csv_chiffrage(chiffrage), "utf-8")
        ecrits.append(chemin)
        chemin = dossier / nom_fiche(nom)
        ouvert = construire(parametres, "ouverte")
        chemin.write_text(json_fiche(fiche(nom, modele, ouvert, chiffrage, modules)), "utf-8")
        ecrits.append(chemin)
        posees = poser(modele)
        contenu = notice(nom, modele, chiffrage, modules, posees)
        chemin = dossier / nom_notice(nom)
        chemin.write_text(json_notice(contenu), "utf-8")
        ecrits.append(chemin)
        images = {nom_image_mur(nom): image_mur(nom, ouverture(modele))}
        images.update({nom_image(nom, x.numero, x.sous): image(x) for x in posees})
        for fichier, svg in images.items():
            chemin = dossier / fichier
            chemin.write_text(svg, "utf-8")
            ecrits.append(chemin)
        chemin = dossier / nom_notice_pdf(nom)
        chemin.write_bytes(notice_pdf(contenu, images).octets())
        ecrits.append(chemin)
        for cle, planche in dessiner_planches(modele, nom).items():
            chemin = dossier / nom_plan(nom, cle)
            chemin.write_bytes(planche.octets())
            ecrits.append(chemin)
            chemin = dossier / nom_apercu_plan(nom, cle)
            chemin.write_text(planche.svg(), "utf-8")
            ecrits.append(chemin)
    return ecrits
