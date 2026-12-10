"""L’OpenAPI 3.1 du transport HTTP local, tirée du contrat.

Chaque élément à valeur devient une propriété d’un schéma (``Etat`` pour l’état
principal et le suivi, ``Mesures``, ``Reglages``) ; chaque commande, une route
``POST /commandes/<nom>``. S’y ajoutent ce qui est propre au transport : la clé
exigée sur toute requête, le flux SSE ``GET /evenements``, le webhook facultatif
signé et sa configuration ``/webhook``.
"""

from __future__ import annotations

import contrat

SCHEMA_DE_CATEGORIE = {"etat_principal": "Etat", "suivi": "Etat", "mesures": "Mesures", "reglages": "Reglages"}
ENTETE_CLE = "X-Thyra-Cle"
ENTETE_SIGNATURE = "X-Thyra-Signature"


def _ref(nom: str) -> dict:
    return {"$ref": f"#/components/schemas/{nom}"}


def _json(schema: dict) -> dict:
    return {"application/json": {"schema": schema}}


def _description(e: dict) -> str:
    texte = e["description"].strip()
    if e.get("unite"):
        texte += f" Unité : {e['unite']}."
    if e["type"] == "enumeration":
        texte += " Valeurs : " + " ; ".join(
            f"« {v['nom']} » ({v['titre']}{', exige des coordonnées' if v.get('exige_coordonnees') else ''})"
            for v in e["valeurs"]) + "."
    if e.get("exige_coordonnees"):
        texte += " Refusé sans coordonnées."
    return texte


def propriete(c: dict, e: dict) -> dict:
    """Le schéma JSON d’un élément à valeur."""
    t = e["type"]
    noms_defauts = [d["nom"] for d in c["defauts"]]
    if t == "enumeration":
        s = {"type": "string", "enum": [v["nom"] for v in e["valeurs"]]}
    elif t == "booleen":
        s = {"type": "boolean"}
    elif t == "entier":
        s = {"type": "integer", "minimum": e["min"], "maximum": e["max"]}
    elif t == "decimal":
        s = {"type": "number", "minimum": e["min"], "maximum": e["max"]}
    elif t == "horodatage":
        s = {"type": "string", "format": "date-time"}
    elif t == "defauts":
        s = {"type": "array", "uniqueItems": True, "items": {"type": "string", "enum": noms_defauts}}
    elif t == "defaut":
        s = {"type": ["string", "null"], "enum": noms_defauts + [None]}
    else:  # pragma: no cover — contrat.valider refuse un type inconnu
        raise ValueError(t)
    if e.get("facultatif") and isinstance(s["type"], str):
        s["type"] = [s["type"], "null"]
        if "enum" in s:
            s["enum"] = s["enum"] + [None]
    s = {"title": e["titre"], "description": _description(e), **s}
    if e.get("lecture_seule"):
        s["readOnly"] = True
    if "usine" in e:
        s["default"] = e["usine"]
    return s


def _schemas(c: dict) -> dict:
    proprietes: dict[str, dict] = {"Etat": {}, "Mesures": {}, "Reglages": {}}
    for categorie, e in contrat.elements_a_valeur(c):
        proprietes[SCHEMA_DE_CATEGORIE[categorie]][e["nom"]] = propriete(c, e)
    schemas = {
        "Identite": {
            "type": "object",
            "required": ["nom", "version_contrat"],
            "properties": {
                "nom": {"type": "string", "const": c["nom"]},
                "version_contrat": {"type": "string", "const": c["version"]},
            },
        },
        "Etat": {
            "type": "object",
            "description": "L’état principal, puis le détail des défauts et le suivi des événements.",
            "required": list(proprietes["Etat"]),
            "properties": proprietes["Etat"],
        },
        "Mesures": {"type": "object", "required": list(proprietes["Mesures"]), "properties": proprietes["Mesures"]},
        "Reglages": {
            "type": "object",
            "description": (
                "Les réglages et leur valeur d’usine (« default »). En lecture, tous sont présents ; "
                "une modification (PATCH) n’envoie que ceux qui changent."),
            "properties": proprietes["Reglages"],
        },
        "Evenement": {
            "type": "object",
            "required": ["type", "compteur", "date", "etat"],
            "properties": {
                "type": {"type": "string", "enum": [ev["nom"] for ev in c["evenements"]],
                         "description": " ; ".join(f"« {ev['nom']} » : {ev['description']}" for ev in c["evenements"])},
                "compteur": {"type": "integer", "minimum": 0, "maximum": 65535,
                             "description": "La valeur du compteur d’événements après cet événement."},
                "date": {"type": "string", "format": "date-time"},
                "etat": _ref("Etat"),
            },
        },
        "Webhook": {
            "type": "object",
            "required": ["adresse"],
            "properties": {
                "adresse": {"type": ["string", "null"], "format": "uri", "default": None,
                            "description": "L’adresse qui reçoit chaque événement ; null pour aucun webhook."},
            },
        },
        "Erreur": {
            "type": "object",
            "required": ["erreur"],
            "properties": {
                "erreur": {"type": "string", "description": "La raison, en français."},
                "defauts": {"type": "array", "items": {"type": "string"},
                            "description": "Pour une commande refusée : les défauts qui la bloquent."},
            },
        },
    }
    return schemas


def _reponses(ok: dict, **autres: str) -> dict:
    reponses = {**ok, "401": {"description": "Clé absente ou fausse.", "content": _json(_ref("Erreur"))}}
    for code, description in autres.items():
        reponses[code.removeprefix("r")] = {"description": description, "content": _json(_ref("Erreur"))}
    return reponses


def _paths(c: dict) -> dict:
    paths = {
        "/": {"get": {
            "operationId": "lireIdentite", "summary": "Le nom de la porte et la version du contrat.",
            "responses": _reponses({"200": {"description": "Identité.", "content": _json(_ref("Identite"))}}),
        }},
        "/etat": {"get": {
            "operationId": "lireEtat", "summary": "L’état principal, les défauts et le suivi.",
            "responses": _reponses({"200": {"description": "État.", "content": _json(_ref("Etat"))}}),
        }},
        "/mesures": {"get": {
            "operationId": "lireMesures", "summary": "Les mesures.",
            "responses": _reponses({"200": {"description": "Mesures.", "content": _json(_ref("Mesures"))}}),
        }},
        "/reglages": {
            "get": {
                "operationId": "lireReglages", "summary": "Tous les réglages.",
                "responses": _reponses({"200": {"description": "Réglages.", "content": _json(_ref("Reglages"))}}),
            },
            "patch": {
                "operationId": "modifierReglages",
                "summary": "Modifie les réglages envoyés ; les autres ne changent pas.",
                "requestBody": {"required": True, "content": _json(_ref("Reglages"))},
                "responses": _reponses(
                    {"200": {"description": "Tous les réglages, après modification.", "content": _json(_ref("Reglages"))}},
                    r422=("Réglage refusé : hors bornes, en lecture seule, ou choix lié au soleil sans "
                          "coordonnées. Rien n’est modifié.")),
            },
        },
    }
    for e in c["commandes"]:
        paths[f"/commandes/{e['nom']}"] = {"post": {
            "operationId": f"commande_{e['nom']}", "summary": e["titre"], "description": e["description"].strip(),
            "responses": _reponses(
                {"202": {"description": "Commande acceptée ; l’état suivant arrive par /evenements.",
                         "content": _json(_ref("Etat"))}},
                r409="Commande refusée (défaut verrouillé, porte débrayée…)."),
        }}
    http = c["transports"]["http"]
    paths["/evenements"] = {"get": {
        "operationId": "suivreEvenements",
        "summary": "Flux SSE des événements (changements d’état, défauts).",
        "description": (
            f"Server-Sent Events : chaque événement est envoyé sous la forme « event: <type> » puis "
            f"« data: <Evenement en JSON> ». {http['sse_clients_max']} clients au plus en même temps."),
        "responses": _reponses(
            {"200": {"description": "Le flux, ouvert tant que le client reste connecté.",
                     "content": {"text/event-stream": {"schema": {"type": "string"},
                                                       "x-evenement": _ref("Evenement")}}}},
            r503=f"Déjà {http['sse_clients_max']} clients connectés au flux."),
    }}
    paths["/webhook"] = {
        "get": {
            "operationId": "lireWebhook", "summary": "L’adresse du webhook.",
            "responses": _reponses({"200": {"description": "Webhook.", "content": _json(_ref("Webhook"))}}),
        },
        "put": {
            "operationId": "ecrireWebhook", "summary": "Écrit l’adresse du webhook (null pour l’arrêter).",
            "requestBody": {"required": True, "content": _json(_ref("Webhook"))},
            "responses": _reponses({"200": {"description": "Webhook.", "content": _json(_ref("Webhook"))}},
                                   r422="Adresse invalide."),
        },
    }
    return paths


def document(c: dict) -> dict:
    http = c["transports"]["http"]
    return {
        "openapi": "3.1.0",
        "info": {
            "title": f"{c['nom']} — HTTP local",
            "version": c["version"],
            "description": (
                "Le transport HTTP local du contrat de la porte, généré depuis api/contrat.yaml. "
                "Wi-Fi coupé par défaut, porte trouvée par mDNS, aucun cloud. Toute requête porte la clé "
                f"dans l’en-tête {ENTETE_CLE} ; toute requête authentifiée remet à zéro le délai de perte "
                "de contact."),
        },
        "servers": [{"url": "http://{hote}", "variables": {"hote": {"default": "thyra.local"}}}],
        "security": [{"cle": []}],
        "paths": _paths(c),
        "webhooks": {"evenement": {"post": {
            "operationId": "recevoirEvenement",
            "summary": "Envoyé à l’adresse du webhook à chaque événement.",
            "description": (
                f"Signé avec la clé : l’en-tête {ENTETE_SIGNATURE} vaut « sha256= » suivi du HMAC-SHA256 "
                f"du corps, en hexadécimal. Sans réponse 2xx, nouvel essai toutes les "
                f"{http['webhook_intervalle_s']} s, {http['webhook_essais']} essais au plus."),
            "security": [],
            "parameters": [{"name": ENTETE_SIGNATURE, "in": "header", "required": True,
                            "schema": {"type": "string", "pattern": "^sha256=[0-9a-f]{64}$"}}],
            "requestBody": {"required": True, "content": _json(_ref("Evenement"))},
            "responses": {"200": {"description": "Reçu."}},
        }}},
        "components": {
            "securitySchemes": {"cle": {"type": "apiKey", "in": "header", "name": ENTETE_CLE,
                                        "description": "La clé écrite à l’installation."}},
            "schemas": _schemas(c),
        },
    }
