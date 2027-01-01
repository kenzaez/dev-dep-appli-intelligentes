"""La commande deliverywatch-predict : prédire depuis un terminal, sans lancer l'API.

Usage : deliverywatch-predict commande.json
"""
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from deliverywatch.api.schemas import Commande
from deliverywatch.config import get_settings
from deliverywatch.predict import Predictor


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Usage : deliverywatch-predict commande.json")
        return 2
    try:
        commande = Commande.model_validate_json(Path(argv[0]).read_text(encoding="utf-8"))
        r = Predictor.load(get_settings()).predire([commande.model_dump(mode="json")])[0]
    except (ValidationError, FileNotFoundError) as err:
        print(err)
        return 1
    niveau = {"alerte": "ALERTE", "a_surveiller": "à surveiller", "aucun": "pas d’alerte"}[r["niveau"]]
    print(f"Probabilité de retard : {r['probabilite_retard']:.0%} ({niveau})")
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
