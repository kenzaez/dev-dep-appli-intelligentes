"""Ce que l'API accepte et rend, vérifié par Pydantic."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Etat = Literal["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE",
               "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
EXEMPLE = {
    "date_achat": "2018-07-10", "date_estimee": "2018-08-03", "limite_expedition": "2018-07-16",
    "prix_total": 129.9, "frais_port": 22.5, "nb_articles": 1, "nb_vendeurs": 1, "poids_g": 1200,
    "volume_cm3": 8000, "categorie": "moveis_decoracao", "distance_km": 850, "etat_client": "BA",
    "etat_vendeur": "SP", "vendeur_taux_retard": 0.08, "vendeur_nb_commandes": 120,
    "date_du_jour": "2018-07-27", "date_expedition": None,
}


class Commande(BaseModel):
    """Une commande non livrée, vue le matin de date_du_jour."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, json_schema_extra={"examples": [EXEMPLE]})

    date_achat: date
    date_estimee: date = Field(description="La date de livraison promise au client")
    limite_expedition: date = Field(description="La date limite donnée au vendeur pour expédier")
    prix_total: float = Field(ge=0, le=20_000, description="Prix des articles (BRL)")
    frais_port: float = Field(ge=0, le=5_000)
    nb_articles: int = Field(ge=1, le=100)
    nb_vendeurs: int = Field(default=1, ge=1, le=20)
    poids_g: float | None = Field(default=None, ge=0, le=500_000)
    volume_cm3: float | None = Field(default=None, ge=0, le=5_000_000)
    categorie: str = Field(default="inconnue", max_length=60)
    distance_km: float | None = Field(default=None, ge=0, le=5_000)
    etat_client: Etat
    etat_vendeur: Etat
    vendeur_taux_retard: float = Field(ge=0, le=1, description="Part des commandes passées du vendeur livrées en retard")
    vendeur_nb_commandes: int = Field(ge=0, le=1_000_000)
    date_du_jour: date = Field(description="Le jour du score")
    date_expedition: date | None = Field(default=None, description="Vide tant que le colis n'est pas parti")

    @model_validator(mode="after")
    def dates_coherentes(self):
        if not 0 <= (self.date_estimee - self.date_achat).days <= 365:
            raise ValueError("date_estimee doit être entre 0 et 365 jours après date_achat")
        if self.limite_expedition < self.date_achat:
            raise ValueError("limite_expedition ne peut pas précéder date_achat")
        if self.date_du_jour < self.date_achat:
            raise ValueError("date_du_jour ne peut pas précéder date_achat")
        if self.date_expedition and self.date_expedition > self.date_du_jour:
            raise ValueError("date_expedition est dans le futur")
        return self


class Prediction(BaseModel):
    probabilite_retard: float
    niveau: Literal["aucun", "a_surveiller", "alerte"]
    alerte: bool = Field(description="Vrai seulement au niveau « alerte »")
    seuil: float | None = Field(description="Vide quand la date promise est déjà dépassée : c'est une règle")
    moment: Literal["suivi", "date_depassee"]
    version_modele: str


class LotIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commandes: list[Commande] = Field(min_length=1, max_length=500)


class LotOut(BaseModel):
    predictions: list[Prediction]


class Explication(BaseModel):
    """Valeurs SHAP sur l'échelle du logit : base + somme des contributions = logit."""

    probabilite: float
    base: float
    logit: float
    contributions: dict[str, float]
    valeurs: dict[str, float | str | None]
    moment: str


class Retour(BaseModel):
    """Ce que le responsable a fait d'une alerte."""

    model_config = ConfigDict(extra="forbid")
    commande: str = Field(min_length=1, max_length=64, pattern=r"^[\w-]+$")
    action: Literal["contacter_client", "relancer_transporteur", "ne_rien_faire"]
    alerte_utile: bool


class Sante(BaseModel):
    statut: str
    modele_charge: bool
    index_charge: bool
    version: str


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500)


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=3, max_length=1000)
