"""Écrit les livrables du modèle dans un dossier, par préréglage : une vue 3D
.glb, vantail fermé, la liste des pièces chiffrée en CSV, les six plans A3
de fabrication en PDF et leurs aperçus SVG, la fiche d’intégration en JSON et la notice de montage
(JSON, une image SVG par sous-étape, le dessin coté du mur percé et la notice
à imprimer en PDF A4) ; une fois
pour tous, le catalogue de quincaillerie (catalogue.glb et catalogue.json).

Pour les circuits nus à souder et les cartes commandées toutes faites : leur
liste d’achat et leurs sous-étapes dans la notice, par préréglage ; une fois
pour tous, leur vue 3D (cartes-nues.glb, cartes-commandees.glb) et la
comparaison des trois façons (cartes-comparees.json)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from parametres import PREREGLAGES, Parametres
from porte import catalogue, commande
from porte.chiffrage import chiffrer, chiffrer_circuits, csv_chiffrage
from porte.commandee import PLAQUES_COMMANDEES
from porte.comparaison import comparer, json_comparaison
from porte.export import glb
from porte.fiche import fiche, json_fiche, lire_modules
from porte.modele import Modele, construire
from porte.notice import (A_LA_MAIN, COMMANDEE, FACONS, NUE, AutreFacon, image, image_mur, json_notice, nom_image,
                          nom_image_mur, notice, ouverture, poser, poser_facon)
from porte.notice_pdf import notice_pdf
from porte.nue import PLAQUES_NUES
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


def nom_csv_facon(prereglage: str, facon: str) -> str:
    """« 350 × 450 », « commandee » → « pieces-350x450-commandee.csv » : la
    liste d’achat avec les circuits nus, ou les cartes toutes faites."""
    return f"pieces-{_suffixe(prereglage)}-{facon}.csv"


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
# Les circuits imprimés sont les mêmes pour tous les préréglages.
NOMS_CARTES_GLB = {NUE: "cartes-nues.glb", COMMANDEE: "cartes-commandees.glb"}
PLAQUES_PAR_FACON = {NUE: PLAQUES_NUES, COMMANDEE: PLAQUES_COMMANDEES}
NOM_COMPARAISON = "cartes-comparees.json"


def glb_cartes(modele: Modele, facon: str) -> bytes:
    """L’électronique d’un modèle à circuits imprimés, seule : le site y prend
    la vue de chaque pièce que la vue 3D de la porte n’a pas."""
    return glb(replace(modele, pieces=modele.groupe("Électronique")), FACONS[facon].lower())


def ecrire_livrables(dossier: Path,
                     prereglages: dict[str, Parametres] | None = None) -> list[Path]:
    prereglages = PREREGLAGES if prereglages is None else prereglages
    prix = table_versionnee()
    modules = lire_modules()
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = [dossier / NOM_CATALOGUE_GLB, dossier / NOM_CATALOGUE_JSON]
    ecrits[0].write_bytes(catalogue.glb(prix))
    ecrits[1].write_text(catalogue.json_catalogue(prix), "utf-8")
    modeles = {A_LA_MAIN: {nom: construire(p) for nom, p in prereglages.items()},
               **{facon: {nom: construire(p, plaques=plaques) for nom, p in prereglages.items()}
                  for facon, plaques in PLAQUES_PAR_FACON.items()}}
    for nom_unique, octets in (
            *((n, glb_cartes(next(iter(modeles[f].values())), f)) for f, n in NOMS_CARTES_GLB.items()),
            (NOM_COMPARAISON, json_comparaison(comparer(modeles, prix)).encode("utf-8"))):
        (dossier / nom_unique).write_bytes(octets)
        ecrits.append(dossier / nom_unique)
    for nom, parametres in prereglages.items():
        modele = modeles[A_LA_MAIN][nom]
        chemin = dossier / nom_fichier(nom)
        chemin.write_bytes(glb(modele, nom))
        ecrits.append(chemin)
        chemin = dossier / nom_csv(nom)
        chiffrage = chiffrer(modele.pieces, prix)
        chemin.write_text(csv_chiffrage(chiffrage), "utf-8")
        ecrits.append(chemin)
        autres = {}
        for facon in PLAQUES_PAR_FACON:
            autre = modeles[facon][nom]
            liste = chiffrer_circuits(autre.pieces, prix, commande.devis(1, nues=facon == NUE))
            autres[facon] = AutreFacon(autre, liste, poser_facon(facon, autre, modules))
            chemin = dossier / nom_csv_facon(nom, facon)
            chemin.write_text(csv_chiffrage(liste), "utf-8")
            ecrits.append(chemin)
        chemin = dossier / nom_fiche(nom)
        ouvert = construire(parametres, "ouverte")
        chemin.write_text(json_fiche(fiche(nom, modele, ouvert, chiffrage, modules)), "utf-8")
        ecrits.append(chemin)
        posees = poser(modele)
        contenu = notice(nom, modele, chiffrage, modules, posees, autres)
        chemin = dossier / nom_notice(nom)
        chemin.write_text(json_notice(contenu), "utf-8")
        ecrits.append(chemin)
        images = {nom_image_mur(nom): image_mur(nom, ouverture(modele))}
        images.update({nom_image(nom, x.numero, x.sous): image(x) for x in posees})
        images.update({nom_image(nom, x.numero, x.sous, facon): image(x)
                       for facon, autre in autres.items() for x in autre.posees})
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
