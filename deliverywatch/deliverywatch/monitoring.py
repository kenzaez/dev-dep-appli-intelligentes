"""Surveiller l'application : journal des requêtes, compteurs, journal des prédictions et des retours."""
import json
import logging
from collections import Counter, deque
from datetime import UTC, datetime
from pathlib import Path

journal = logging.getLogger("deliverywatch")
if not journal.handlers:
    sortie = logging.StreamHandler()                # docker compose logs récupère cette sortie
    sortie.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    journal.addHandler(sortie)
    journal.setLevel(logging.INFO)


class Compteurs:
    """Depuis le démarrage de l'API ; les durées portent sur les 1 000 dernières requêtes."""

    def __init__(self) -> None:
        self.codes: Counter[int] = Counter()
        self.durees: deque[float] = deque(maxlen=1000)

    def ajouter(self, code: int, ms: float) -> None:
        self.codes[code] += 1
        self.durees.append(ms)

    def resume(self) -> dict:
        d = sorted(self.durees)
        return {
            "requetes": sum(self.codes.values()),
            "erreurs": sum(n for c, n in self.codes.items() if c >= 500),
            "duree_moyenne_ms": round(sum(d) / len(d), 1) if d else 0.0,
            "duree_p95_ms": round(d[max(0, -(-95 * len(d) // 100) - 1)], 1) if d else 0.0,
            "duree_max_ms": round(d[-1], 1) if d else 0.0,
            "par_code": {str(c): n for c, n in sorted(self.codes.items())},
        }


def ajouter_ligne(chemin: Path, *lignes: dict) -> None:
    """Une ligne JSON par élément, avec l'heure."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    heure = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with chemin.open("a", encoding="utf-8") as f:
        f.writelines(json.dumps({"heure": heure} | ligne, ensure_ascii=False) + "\n" for ligne in lignes)
