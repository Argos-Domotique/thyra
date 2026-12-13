"""Écrit les livrables du modèle dans un dossier, par préréglage : une vue 3D
.glb, vantail fermé, la liste des pièces chiffrée en CSV, les six plans A3
de fabrication en PDF et leurs aperçus SVG, la fiche d’intégration en JSON et la notice de montage
(JSON, une image SVG par sous-étape, le dessin coté du mur percé et la notice
à imprimer en PDF A4) ; une fois
pour tous, le catalogue de quincaillerie (catalogue.glb et catalogue.json).

Pour les cartes électroniques commandées toutes faites : leur liste d’achat et
leurs sous-étapes dans la notice, par préréglage ; une fois pour tous, leur vue
3D (cartes-commandees.glb) et la comparaison avec les cartes câblées à la main
(cartes-comparees.json)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from parametres import PREREGLAGES, Parametres
from porte import catalogue
from porte.chiffrage import chiffrer, chiffrer_commandee, csv_chiffrage
from porte.commandee import PLAQUES_COMMANDEES
from porte.comparaison import comparer, json_comparaison
from porte.export import glb
from porte.fiche import fiche, json_fiche, lire_modules
from porte.modele import Modele, construire
from porte.notice import (COMMANDEE, Commandee, image, image_mur, json_notice, nom_image, nom_image_mur,
                          notice, ouverture, poser, poser_commandee)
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


def nom_csv_commandee(prereglage: str) -> str:
    """« 350 × 450 » → « pieces-350x450-commandee.csv » : la liste d’achat
    avec les cartes électroniques commandées toutes faites."""
    return f"pieces-{_suffixe(prereglage)}-commandee.csv"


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
# Les cartes commandées sont les mêmes pour tous les préréglages.
NOM_CARTES_GLB = "cartes-commandees.glb"
NOM_COMPARAISON = "cartes-comparees.json"


def glb_cartes(modele: Modele) -> bytes:
    """L’électronique d’un modèle à cartes commandées, seule : le site y prend
    la vue de chaque pièce que la vue 3D de la porte n’a pas."""
    return glb(replace(modele, pieces=modele.groupe("Électronique")), "cartes commandées")


def ecrire_livrables(dossier: Path,
                     prereglages: dict[str, Parametres] | None = None) -> list[Path]:
    prereglages = PREREGLAGES if prereglages is None else prereglages
    prix = table_versionnee()
    modules = lire_modules()
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = [dossier / NOM_CATALOGUE_GLB, dossier / NOM_CATALOGUE_JSON]
    ecrits[0].write_bytes(catalogue.glb(prix))
    ecrits[1].write_text(catalogue.json_catalogue(prix), "utf-8")
    toutes_faites = {nom: construire(p, plaques=PLAQUES_COMMANDEES) for nom, p in prereglages.items()}
    a_la_main = {nom: construire(p) for nom, p in prereglages.items()}
    for nom_unique, octets in (
            (NOM_CARTES_GLB, glb_cartes(next(iter(toutes_faites.values())))),
            (NOM_COMPARAISON, json_comparaison(comparer(a_la_main, toutes_faites, prix)).encode("utf-8"))):
        (dossier / nom_unique).write_bytes(octets)
        ecrits.append(dossier / nom_unique)
    for nom, parametres in prereglages.items():
        modele, modele_commandee = a_la_main[nom], toutes_faites[nom]
        chemin = dossier / nom_fichier(nom)
        chemin.write_bytes(glb(modele, nom))
        ecrits.append(chemin)
        chemin = dossier / nom_csv(nom)
        chiffrage = chiffrer(modele.pieces, prix)
        chemin.write_text(csv_chiffrage(chiffrage), "utf-8")
        ecrits.append(chemin)
        chiffrage_commandee = chiffrer_commandee(modele_commandee.pieces, prix)
        chemin = dossier / nom_csv_commandee(nom)
        chemin.write_text(csv_chiffrage(chiffrage_commandee), "utf-8")
        ecrits.append(chemin)
        chemin = dossier / nom_fiche(nom)
        ouvert = construire(parametres, "ouverte")
        chemin.write_text(json_fiche(fiche(nom, modele, ouvert, chiffrage, modules)), "utf-8")
        ecrits.append(chemin)
        posees = poser(modele)
        commandee = Commandee(modele_commandee, chiffrage_commandee, poser_commandee(modele_commandee, modules))
        contenu = notice(nom, modele, chiffrage, modules, posees, commandee)
        chemin = dossier / nom_notice(nom)
        chemin.write_text(json_notice(contenu), "utf-8")
        ecrits.append(chemin)
        images = {nom_image_mur(nom): image_mur(nom, ouverture(modele))}
        images.update({nom_image(nom, x.numero, x.sous): image(x) for x in posees})
        images.update({nom_image(nom, x.numero, x.sous, COMMANDEE): image(x) for x in commandee.posees})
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
