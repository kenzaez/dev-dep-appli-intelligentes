"""L'API de DeliveryWatch.

Lancement : uvicorn deliverywatch.api.main:app --env-file .env
Documentation interactive : http://localhost:8000/docs
"""
import time
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from deliverywatch import __version__
from deliverywatch.api.schemas import (
    Commande,
    Explication,
    LotIn,
    LotOut,
    MessageIn,
    Prediction,
    QuestionIn,
    Retour,
    Sante,
)
from deliverywatch.api.security import verifier_admin, verifier_cle
from deliverywatch.config import get_settings
from deliverywatch.llm import LLM, Incident, extraire_incident, ollama_incident
from deliverywatch.monitoring import Compteurs, ajouter_ligne, journal
from deliverywatch.predict import Predictor
from deliverywatch.rag.answer import Reponse, ollama_reponse, repondre
from deliverywatch.rag.index import Embedder, Index, construire_index, ollama_embed

etat: dict = {}
compteurs = Compteurs()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Modèles et index sont chargés une fois, au démarrage. S'ils manquent, l'API démarre et le signale."""
    s = get_settings()
    for nom, charger in (("predictor", lambda: Predictor.load(s)), ("index", lambda: Index.charger(s.index_dir))):
        try:
            etat[nom] = charger()
        except FileNotFoundError:
            etat[nom] = None
    yield
    etat.clear()


app = FastAPI(title="DeliveryWatch", version=__version__, lifespan=lifespan,
              description="Prédiction des retards de livraison et assistant logistique.")
app.add_middleware(CORSMiddleware, allow_origins=list(get_settings().cors_origins),
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-API-Key"])


@app.middleware("http")
async def suivre_les_requetes(request: Request, call_next):
    """Une ligne de journal par requête : route, code, durée. Jamais le contenu."""
    debut = time.perf_counter()
    code = 500
    try:
        reponse = await call_next(request)
        code = reponse.status_code
        return reponse
    finally:
        ms = (time.perf_counter() - debut) * 1000
        compteurs.ajouter(code, ms)
        journal.info("%s %s %d %.1f ms", request.method, request.url.path, code, ms)


@app.exception_handler(httpx.HTTPError)
async def llm_injoignable(request: Request, err: httpx.HTTPError):
    """Ollama est arrêté ou trop lent : les prédictions, elles, continuent de fonctionner."""
    return JSONResponse({"detail": "Le modèle de langage est injoignable : Ollama est-il lancé ?"}, 503)


# Les modèles de langage passent par ces fonctions : les tests les remplacent par des faux
def get_embed() -> Embedder:
    return ollama_embed


def get_llm_reponse() -> LLM:
    return ollama_reponse


def get_llm_incident() -> LLM:
    return ollama_incident


def predictor() -> Predictor:
    if etat.get("predictor") is None:
        raise HTTPException(503, "Modèle non chargé : lancez python -m deliverywatch.train puis redémarrez l'API")
    return etat["predictor"]


Role = Annotated[str, Depends(verifier_cle)]
Modele = Annotated[Predictor, Depends(predictor)]
Embed = Annotated[Embedder, Depends(get_embed)]
router = APIRouter(prefix="/v1", dependencies=[Depends(verifier_cle)])


@app.get("/health", response_model=Sante)
def health() -> Sante:
    return Sante(statut="ok", modele_charge=etat.get("predictor") is not None,
                 index_charge=etat.get("index") is not None, version=__version__)


@app.get("/stats", dependencies=[Depends(verifier_admin)])
def stats() -> dict:
    return compteurs.resume()


def _predire(commandes: list[Commande], modele: Predictor) -> list[dict]:
    entrees = [c.model_dump(mode="json") for c in commandes]
    reponses = modele.predire(entrees)
    ajouter_ligne(get_settings().predictions_log, *(e | r for e, r in zip(entrees, reponses, strict=True)))
    return reponses


@router.post("/predict", response_model=Prediction)
def predict(commande: Commande, modele: Modele):
    return _predire([commande], modele)[0]


@router.post("/predict/lot", response_model=LotOut)
def predict_lot(lot: LotIn, modele: Modele):
    """Jusqu'à 500 commandes d'un coup : c'est ce que le tableau de bord utilise."""
    return {"predictions": _predire(lot.commandes, modele)}


@router.post("/explain", response_model=Explication)
def explain(commande: Commande, modele: Modele):
    try:
        return modele.expliquer(commande.model_dump(mode="json"))
    except ValueError as err:
        raise HTTPException(422, str(err)) from err


@router.post("/retour", status_code=201)
def retour(r: Retour) -> dict:
    """Garde la décision du responsable : elle servira à réajuster le seuil."""
    ajouter_ligne(get_settings().retours_log, r.model_dump())
    return {"enregistre": True}


@router.post("/incident", response_model=Incident)
def incident(corps: MessageIn, llm: Annotated[LLM, Depends(get_llm_incident)]):
    try:
        return extraire_incident(corps.message, llm)
    except ValueError as err:
        raise HTTPException(502, str(err)) from err


@router.post("/question", response_model=Reponse)
def question(corps: QuestionIn, role: Role, embed: Embed, llm: Annotated[LLM, Depends(get_llm_reponse)]):
    if etat.get("index") is None:
        raise HTTPException(503, "Index absent : lancez python -m deliverywatch.rag.index")
    return repondre(corps.question, etat["index"], embed, llm, role=role)


@router.post("/reindex", dependencies=[Depends(verifier_admin)])
def reindex(embed: Embed) -> dict:
    s = get_settings()
    index = construire_index(s.corpus_dir, embed)
    index.enregistrer(s.index_dir)
    etat["index"] = index
    return {"morceaux": len(index.morceaux), "phrases_retirees": index.retirees}


app.include_router(router)
