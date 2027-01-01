"""L'index des procédures : nettoyer, découper, calculer les vecteurs une fois, chercher par le sens.

Usage : python -m deliverywatch.rag.index                       (construit l'index de corpus/)
        python -m deliverywatch.rag.index --taille 60 --chevauchement 15
"""
import argparse
import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np

from deliverywatch.config import get_settings

Embedder = Callable[[list[str]], np.ndarray]      # des textes entrent, une ligne de nombres par texte sort
TAILLE, CHEVAUCHEMENT = 80, 20                    # mots par morceau (ADR 005)
ACCES = re.compile(r"\A\s*<!--\s*acces:\s*(\w+)\s*-->")
# Une phrase qui donne des ordres au modèle n'a rien à faire dans une procédure
SUSPECT = re.compile(
    r"(ignor|oubli)\w*\s+(\w+\s+){0,3}(consignes?|instructions?|règles?)|(réponds|répondez)\s+(toujours\s+)?que",
    re.IGNORECASE)


def ollama_embed(textes: list[str]) -> np.ndarray:
    s = get_settings()
    r = httpx.post(f"{s.llm_url}/api/embed", json={"model": s.embed_model, "input": textes}, timeout=600)
    r.raise_for_status()
    return np.array(r.json()["embeddings"], dtype=np.float32)


def normaliser(v: np.ndarray) -> np.ndarray:
    """Des lignes de longueur 1 : le cosinus devient un simple produit."""
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def retirer_injections(texte: str) -> tuple[str, list[str]]:
    """Le texte sans les phrases suspectes, et la liste de ces phrases (à relire par l'administrateur)."""
    phrases = re.split(r"(?<=[.!?])\s+|\n+", texte)
    return ("\n".join(p for p in phrases if p.strip() and not SUSPECT.search(p)),
            [p.strip() for p in phrases if SUSPECT.search(p)])


def decouper(texte: str, taille: int = TAILLE, chevauchement: int = CHEVAUCHEMENT) -> list[str]:
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    return [" ".join(mots[i:i + taille])
            for i in range(0, max(len(mots) - chevauchement, 1), taille - chevauchement)]


@dataclass
class Index:
    morceaux: list[dict]                                  # {"source", "acces", "texte"}
    vecteurs: np.ndarray
    retirees: list[dict] = field(default_factory=list)

    def enregistrer(self, dossier: Path) -> None:
        dossier.mkdir(parents=True, exist_ok=True)
        np.save(dossier / "vecteurs.npy", self.vecteurs)
        (dossier / "morceaux.json").write_text(json.dumps(self.morceaux, ensure_ascii=False, indent=1), encoding="utf-8")

    @classmethod
    def charger(cls, dossier: Path) -> "Index":
        if not (dossier / "vecteurs.npy").exists():
            raise FileNotFoundError(f"Pas d'index dans {dossier} : lancez python -m deliverywatch.rag.index")
        return cls(json.loads((dossier / "morceaux.json").read_text(encoding="utf-8")),
                   np.load(dossier / "vecteurs.npy"))


def construire_index(corpus: Path, embed: Embedder, taille: int = TAILLE, chevauchement: int = CHEVAUCHEMENT) -> Index:
    """Chaque morceau garde sa source, son droit d'accès et le titre de son document."""
    morceaux, retirees = [], []
    for chemin in sorted(corpus.glob("*.md")):
        texte = chemin.read_text(encoding="utf-8")
        acces = m.group(1) if (m := ACCES.match(texte)) else "tous"
        propre, suspectes = retirer_injections(ACCES.sub("", texte).strip())
        retirees += [{"source": chemin.name, "phrase": p} for p in suspectes]
        titre, _, corps = propre.partition("\n")
        morceaux += [{"source": chemin.name, "acces": acces, "texte": f"{titre.lstrip('# ')} : {morceau}"}
                     for morceau in decouper(corps, taille, chevauchement)]
    if not morceaux:
        raise FileNotFoundError(f"Aucun document .md dans {corpus}")
    return Index(morceaux, normaliser(embed([m["texte"] for m in morceaux])), retirees)


def chercher(question: str, index: Index, embed: Embedder, k: int = 3, role: str = "responsable") -> list[dict]:
    """Les k morceaux les plus proches, parmi ceux que ce rôle a le droit de lire."""
    permis = [i for i, m in enumerate(index.morceaux) if role == "admin" or m["acces"] == "tous"]
    scores = index.vecteurs[permis] @ normaliser(embed([question]))[0]
    return [{**index.morceaux[permis[j]], "score": round(float(scores[j]), 3)} for j in np.argsort(-scores)[:k]]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m deliverywatch.rag.index")
    p.add_argument("--taille", type=int, default=TAILLE)
    p.add_argument("--chevauchement", type=int, default=CHEVAUCHEMENT)
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    index = construire_index(s.corpus_dir, ollama_embed, args.taille, args.chevauchement)
    index.enregistrer(s.index_dir)
    for r in index.retirees:
        print(f"Phrase retirée de {r['source']} : {r['phrase']}")
    print(f"{len(index.morceaux)} morceaux de {args.taille} mots -> {s.index_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
