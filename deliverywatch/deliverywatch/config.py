"""Configuration du projet : variables du modèle, chemins et réglages lus dans l'environnement."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 42
TARGET = "retard"

# Les variables connues à la validation de la commande : noms et ordre attendus par le modèle
VARIABLES_COMMANDE = [
    "delai_estime_jours", "delai_expedition_jours", "jour_semaine",
    "prix_total", "frais_port", "nb_articles", "nb_vendeurs",
    "poids_g", "volume_cm3", "categorie",
    "distance_km", "etat_client", "etat_vendeur",
    "vendeur_taux_retard", "vendeur_nb_commandes",
]
# Calculées puis écartées : elles apprennent l'époque, pas le retard (ADR 003, python -m deliverywatch.backtest)
VARIABLES_ECARTEES = ["mois", "trajet_taux_retard", "taux_retard_recent"]
# Celles qui s'ajoutent chaque jour, tant que le colis n'est pas livré
VARIABLES_SUIVI = ["jours_ecoules", "jours_restants", "expediee", "jours_depuis_expedition"]
CATEGORIELLES = ["categorie", "etat_client", "etat_vendeur"]

# Un seul modèle : le suivi quotidien. Celui du jour de la commande a été essayé puis retiré (ADR 011)
VARIABLES = {"suivi": VARIABLES_COMMANDE + VARIABLES_SUIVI}

# Seuils décidés par le groupe  : plus haut que le moins cher (ADR 009)
SEUILS_FIXES = {"suivi": 0.20}

# Deux niveaux (ADR 010) : au-dessus du seuil, « à surveiller » ; la vraie alerte attend les derniers jours
ALERTE = {"jours": 5, "seuil": 0.29}

# La liste du jour : les plus risquées, avec assez de temps pour agir (ADR 008)
LISTE_TAILLE = 50
LISTE_JOURS_MIN = 3


@dataclass(frozen=True)
class Settings:
    raw_dir: Path
    data_dir: Path
    models_dir: Path
    log_dir: Path
    corpus_dir: Path
    index_dir: Path
    cout_retard: float                    # ce que coûte un retard manqué
    cout_alerte: float                    # ce que coûte une fausse alerte
    api_key: str | None
    admin_key: str | None
    cors_origins: tuple[str, ...]
    llm_url: str
    llm_model: str
    embed_model: str

    @property
    def commandes_path(self) -> Path:
        """Une ligne par commande livrée, avec ses variables et la cible."""
        return self.data_dir / "commandes.csv"

    @property
    def en_cours_path(self) -> Path:
        """Les commandes non livrées à la date de démonstration, pour le tableau de bord."""
        return self.data_dir / "commandes_en_cours.csv"

    @property
    def predictions_log(self) -> Path:
        return self.log_dir / "predictions.jsonl"

    @property
    def retours_log(self) -> Path:
        return self.log_dir / "retours.jsonl"


def get_settings() -> Settings:
    """Lit la configuration à chaque appel, pour que les tests puissent la modifier."""
    env = os.getenv
    data_dir = Path(env("DW_DATA_DIR", str(ROOT / "data")))
    return Settings(
        raw_dir=Path(env("DW_RAW_DIR", str(data_dir / "raw"))),
        data_dir=data_dir,
        models_dir=Path(env("DW_MODELS_DIR", str(ROOT / "models"))),
        log_dir=Path(env("DW_LOG_DIR", str(ROOT / "logs"))),
        corpus_dir=Path(env("DW_CORPUS_DIR", str(ROOT / "corpus"))),
        index_dir=Path(env("DW_INDEX_DIR", str(ROOT / "index"))),
        cout_retard=float(env("DW_COUT_RETARD", "8")),
        cout_alerte=float(env("DW_COUT_ALERTE", "1")),
        api_key=env("DW_API_KEY") or None,
        admin_key=env("DW_ADMIN_KEY") or None,
        cors_origins=tuple(
            o.strip()
            for o in env("DW_CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500").split(",")
            if o.strip()
        ),
        llm_url=env("DW_LLM_URL", "http://localhost:11434"),
        llm_model=env("DW_LLM_MODEL", "qwen2.5:1.5b"),
        embed_model=env("DW_EMBED_MODEL", "qwen3-embedding:0.6b"),
    )
