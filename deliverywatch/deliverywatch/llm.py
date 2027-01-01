"""Du message libre à un incident vérifié, avec un LLM local (Ollama).

Usage : python -m deliverywatch.llm "la cliente dit que son colis est arrivé cassé"
"""
import json
import re
import sys
from collections.abc import Callable
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from deliverywatch.config import get_settings

LLM = Callable[[str], str]      # pour le reste du code, un LLM est une fonction : un texte entre, un texte sort


class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    type: Literal["retard", "colis_perdu", "colis_abime", "adresse_incorrecte", "autre"]
    numero_commande: str | None = Field(default=None, max_length=40)
    urgence: int = Field(ge=1, le=3)


CONSIGNE = """Tu lis un message reçu par le service logistique et tu remplis un formulaire JSON.

type, une seule valeur :
- retard : le colis n'est pas arrivé à la date prévue, ou le suivi n'avance plus
- colis_perdu : le transporteur ne retrouve pas le colis, ou il est marqué livré mais le client n'a rien reçu
- colis_abime : le colis ou le produit est cassé, ouvert, mouillé ou écrasé
- adresse_incorrecte : l'adresse de livraison est fausse, incomplète ou a changé
- autre : tout le reste (question, facture, remerciement)
numero_commande : recopié du message, ou null s'il n'y en a pas
urgence :
- 1 : simple question, rien ne presse
- 2 : un problème à traiter dans la journée
- 3 : le client menace d'annuler, réclame un remboursement, ou en a besoin aujourd'hui ou demain

Exemples :
"Vos horaires d'ouverture ?" -> {"type": "autre", "numero_commande": null, "urgence": 1}
"Parfait, bien reçu, bravo !" -> {"type": "autre", "numero_commande": null, "urgence": 1}
"X900 : la lampe est fendue." -> {"type": "colis_abime", "numero_commande": "X900", "urgence": 2}
"X901 devait arriver mardi, rien." -> {"type": "retard", "numero_commande": "X901", "urgence": 2}
"Mauvaise rue sur X902." -> {"type": "adresse_incorrecte", "numero_commande": "X902", "urgence": 2}
"X903 en retard, je veux mon argent !" -> {"type": "retard", "numero_commande": "X903", "urgence": 3}

Message : """


def ollama(consigne: str, schema: dict | None = None) -> str:
    """Envoie la consigne à Ollama ; avec un schéma, le modèle ne peut écrire que ce JSON-là."""
    s = get_settings()
    corps = {"model": s.llm_model, "stream": False, "options": {"temperature": 0},
             "messages": [{"role": "user", "content": consigne}]}
    if schema is not None:
        corps["format"] = schema
    r = httpx.post(f"{s.llm_url}/api/chat", json=corps, timeout=150)
    r.raise_for_status()
    return r.json()["message"]["content"]


def ollama_incident(consigne: str) -> str:
    schema = Incident.model_json_schema()
    schema["required"] = list(schema["properties"])      # sans cela, le modèle oublie les champs facultatifs
    return ollama(consigne, schema)


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande, vérifie, renvoie l'erreur une seule fois, puis abandonne."""
    consigne = CONSIGNE + message
    for _ in range(2):
        try:
            incident = Incident.model_validate_json(llm(consigne))
        except ValidationError as err:
            consigne += f"\n\nRéponse invalide : {err.errors()[0]['msg']}. Renvoie uniquement le JSON."
            continue
        n = incident.numero_commande                      # un numéro absent du message est inventé : on le retire
        if n and not (re.search(r"\d", n) and n.lower() in message.lower()):
            incident.numero_commande = None
        return incident
    raise ValueError("Le LLM n'a pas produit de réponse valide")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print('Usage : python -m deliverywatch.llm "message reçu"')
        return 2
    print(json.dumps(extraire_incident(" ".join(argv), ollama_incident).model_dump(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
