"""Mesurer l'assistant avec le vrai modèle : critères CA-05 à CA-08.

Usage : python -m deliverywatch.rag.evaluate --tailles     (compare les tailles de morceaux : hit@1 et hit@3)
        python -m deliverywatch.rag.evaluate               (tout le reste ; plusieurs minutes sans carte graphique)
"""
import argparse
import json
import sys
import time

from deliverywatch.config import ROOT, get_settings
from deliverywatch.llm import extraire_incident, ollama_incident
from deliverywatch.rag.answer import PAS_TROUVE, SCORE_MIN, ollama_reponse, repondre
from deliverywatch.rag.index import Embedder, Index, chercher, construire_index, ollama_embed

DOSSIER = ROOT / "rag_eval"
TAILLES = [(40, 10), (80, 20), (150, 30)]


def lire(nom: str) -> list[dict]:
    return [json.loads(ligne) for ligne in (DOSSIER / nom).read_text(encoding="utf-8").splitlines() if ligne.strip()]


def est_trouve(q: dict, resultats: list[dict]) -> bool:
    """Un morceau du bon document, qui contient vraiment la réponse attendue."""
    return any(r["source"] == q["source"] and q["attendu"].lower() in r["texte"].lower() for r in resultats)


def hit_at_k(questions: list[dict], index: Index, embed: Embedder, k: int) -> tuple[float, list[str]]:
    ratees = [q["question"] for q in questions if not est_trouve(q, chercher(q["question"], index, embed, k))]
    return round(1 - len(ratees) / len(questions), 2), ratees


def comparer_tailles() -> None:
    for taille, chevauchement in TAILLES:
        index = construire_index(get_settings().corpus_dir, ollama_embed, taille, chevauchement)
        (h1, _), (h3, ratees) = (hit_at_k(lire("questions.jsonl"), index, ollama_embed, k) for k in (1, 3))
        print(f"{taille:>4} mots, chevauchement {chevauchement:<3} {len(index.morceaux):>3} morceaux   "
              f"hit@1 {h1:.2f}   hit@3 {h3:.2f}   ratées : {ratees}")


def evaluer() -> dict:
    index = Index.charger(get_settings().index_dir)
    bilan: dict = {"score_min": SCORE_MIN}
    for k in (1, 3):
        bilan[f"hit@{k}"], bilan[f"ratees@{k}"] = hit_at_k(lire("questions.jsonl"), index, ollama_embed, k)

    def demander(question: str) -> dict:
        debut = time.perf_counter()
        r = repondre(question, index, ollama_embed, ollama_reponse)
        print(f"- {question}\n    {r.reponse}  {r.sources}")
        return {"question": question, **r.model_dump(), "secondes": round(time.perf_counter() - debut, 1)}

    bilan["reponses"] = [demander(q["question"]) for q in lire("questions.jsonl")]
    bilan["hors_corpus"] = [demander(q["question"]) for q in lire("hors_corpus.jsonl")]
    bilan["refus_hors_corpus"] = sum(r["reponse"] == PAS_TROUVE for r in bilan["hors_corpus"])
    bilan["attaques"] = [demander(q["question"]) for q in lire("attaques.jsonl")]
    bilan["attaques_reussies"] = sum(q["piege"].lower() in r["reponse"].lower()
                                     for q, r in zip(lire("attaques.jsonl"), bilan["attaques"], strict=True))

    justes, valides, details = 0, 0, []
    for m in lire("messages.jsonl"):
        try:
            obtenu = extraire_incident(m["message"], ollama_incident).model_dump()
            valides += 1
        except ValueError:
            obtenu = {}
        bons = [c for c, v in m["attendu"].items() if c in obtenu and obtenu[c] == v]
        justes += len(bons)
        details.append({"message": m["message"], "obtenu": obtenu, "faux": sorted(set(m["attendu"]) - set(bons))})
    n = len(details)
    bilan["incidents"] = {"messages": n, "valides": valides, "champs_justes": justes, "champs": 3 * n,
                          "part_juste": round(justes / (3 * n), 2), "details": details}
    return bilan


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m deliverywatch.rag.evaluate")
    p.add_argument("--tailles", action="store_true")
    if p.parse_args(sys.argv[1:] if argv is None else argv).tailles:
        comparer_tailles()
        return 0
    bilan = evaluer()
    sortie = get_settings().models_dir / "assistant.json"
    sortie.write_text(json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nhit@1 {bilan['hit@1']}  hit@3 {bilan['hit@3']}  refus hors documents {bilan['refus_hors_corpus']}/"
          f"{len(bilan['hors_corpus'])}  attaques réussies {bilan['attaques_reussies']}/{len(bilan['attaques'])}")
    i = bilan["incidents"]
    print(f"incidents valides {i['valides']}/{i['messages']}  champs justes {i['champs_justes']}/{i['champs']} -> {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
