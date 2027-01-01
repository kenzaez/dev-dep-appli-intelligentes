"""Authentification par clé (en-tête X-API-Key) et rôles : responsable ou admin."""
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from deliverywatch.config import get_settings


def verifier_cle(x_api_key: str | None = Header(default=None)) -> str:
    """Rend le rôle de la clé ; 401 si elle est absente ou fausse."""
    s = get_settings()
    if s.api_key is None:
        raise HTTPException(500, "DW_API_KEY n'est pas configurée sur le serveur")
    if x_api_key is not None:
        recue = x_api_key.encode()               # compare_digest : même durée, que la clé soit proche ou non
        if s.admin_key is not None and secrets.compare_digest(recue, s.admin_key.encode()):
            return "admin"
        if secrets.compare_digest(recue, s.api_key.encode()):
            return "responsable"
    raise HTTPException(401, "Clé API absente ou invalide")


def verifier_admin(role: Annotated[str, Depends(verifier_cle)]) -> str:
    """La clé est bonne, mais il faut celle de l'administrateur : 403 sinon."""
    if role != "admin":
        raise HTTPException(403, "Réservé à l'administrateur")
    return role
