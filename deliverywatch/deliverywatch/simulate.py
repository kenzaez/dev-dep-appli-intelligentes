"""Envoyer de vraies commandes à l'API, pour essayer la surveillance et mesurer les durées (CA-04).

Usage : python -m deliverywatch.simulate --key CLE [--n 100] [--plus-loin 1500]
"""
import argparse
import sys
import time

import pandas as pd

from deliverywatch.client import Client, vers_json
from deliverywatch.config import get_settings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m deliverywatch.simulate")
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--key", required=True)
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--plus-loin", type=float, default=0, help="km ajoutés à chaque commande, pour créer une dérive")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    df = pd.read_csv(get_settings().en_cours_path)
    df = df.sample(min(args.n, len(df)), random_state=0)
    df["distance_km"] = (df.distance_km + args.plus_loin).clip(upper=5000)
    client, durees, alertes = Client(args.url, args.key), [], 0
    for ligne in df.to_dict("records"):
        debut = time.perf_counter()
        alertes += client.predire(vers_json(ligne))["alerte"]
        durees.append((time.perf_counter() - debut) * 1000)
    durees.sort()
    p95 = durees[max(0, -(-95 * len(durees) // 100) - 1)]
    print(f"{len(durees)} commandes envoyées : {alertes} alertes ; p95 {p95:.0f} ms, maximum {durees[-1]:.0f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
