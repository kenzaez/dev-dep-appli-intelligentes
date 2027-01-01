"""Client Python de l'API : l'interface passe toujours par lui, jamais directement par le modèle."""
import math

import httpx

from deliverywatch.api.schemas import Commande

CHAMPS = list(Commande.model_fields)


class ErreurAPI(Exception):
    """L'API a répondu, mais elle refuse : on garde le code et le message."""

    def __init__(self, code: int, detail):
        super().__init__(f"Erreur {code} : {detail}")
        self.code, self.detail = code, detail


def vers_json(ligne: dict) -> dict:
    """Une ligne de tableau devient une commande : dates en texte, cases vides à None, colonnes en trop retirées."""
    commande = {}
    for champ in CHAMPS:
        v = ligne.get(champ)
        if v is None or v != v or (isinstance(v, float) and math.isnan(v)):
            v = None
        elif champ.startswith(("date_", "limite_")):
            v = str(v)[:10]
        elif hasattr(v, "item"):
            v = v.item()
        commande[champ] = v
    return commande


class Client:
    def __init__(self, url: str = "http://localhost:8000", cle: str | None = None, http: httpx.Client | None = None):
        self.http = http or httpx.Client(base_url=url, timeout=180.0)    # un LLM sans carte graphique est lent
        self.entetes = {"X-API-Key": cle} if cle else {}

    def _appel(self, methode: str, chemin: str, corps: dict | None = None) -> dict:
        r = self.http.request(methode, chemin, json=corps, headers=self.entetes)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text
            raise ErreurAPI(r.status_code, detail)
        return r.json()

    def sante(self) -> dict:
        return self._appel("GET", "/health")

    def predire(self, commande: dict) -> dict:
        return self._appel("POST", "/v1/predict", commande)

    def predire_lot(self, commandes: list[dict]) -> list[dict]:
        """Découpe en paquets de 500, la limite de l'API."""
        return [p for i in range(0, len(commandes), 500)
                for p in self._appel("POST", "/v1/predict/lot", {"commandes": commandes[i:i + 500]})["predictions"]]

    def expliquer(self, commande: dict) -> dict:
        return self._appel("POST", "/v1/explain", commande)

    def retour(self, commande: str, action: str, alerte_utile: bool) -> dict:
        return self._appel("POST", "/v1/retour", {"commande": commande, "action": action, "alerte_utile": alerte_utile})

    def question(self, question: str) -> dict:
        return self._appel("POST", "/v1/question", {"question": question})

    def incident(self, message: str) -> dict:
        return self._appel("POST", "/v1/incident", {"message": message})
