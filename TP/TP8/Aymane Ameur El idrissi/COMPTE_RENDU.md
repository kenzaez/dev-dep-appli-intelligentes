# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** G1  ·  **Membres :** Aymane Ameur El idrissi  ·  **Date :** 10/12/2026 11:15

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP8.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    23 minutes ago
qwen2.5:1.5b            65ec06548149    986 MB    25 minutes ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
======================================================= 16 failed, 57 passed, 6 warnings in 9.49s =======================================================
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 0/5  ·  Avec : 5/5

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)

def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for tentative in range(2):
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)
        except ValidationError as erreur:
            if tentative == 0:
                consigne += f"\n\nRéponse invalide : {erreur}"

    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin : 1.48s
    {"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}

Compresseur C2 : bruit métallique au démarrage, rien d'urgent : 1.39s
    {"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

Message "pompe P7 un peu chaude (62 degrés) mais tourne normalement", reponse {"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}. Pydantic l'accepte mais l'urgence devrait etre 1 vu que la pompe tourne normalement .

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

...

Vos fonctions `decouper` et `chercher` :

```python
def normaliser(vecteurs: np.ndarray) -> np.ndarray:
    """Ramène chaque ligne à la longueur 1 : le cosinus devient un simple produit scalaire."""
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement
    return [" ".join(mots[i:i + taille]) for i in range(0, len(mots), pas)]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

```
python -m maintai.rag.index : 
61 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 54 s -> C:\Users\ayman\Desktop\DevAppInt\Session10-tp8\maintai-starter-tp8\index

python -m maintai.rag.evaluate : 
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?


```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 26 | 0.53 | 0.80 |
| 150, 30 | 22 | 17 | 0.67 | 0.87 |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

Pour "Tous les combien faut-il vidanger l'huile de la presse hydraulique ?" (60 mots), le 1er resultat est bien notice_presse_hydraulique.md (0.571) mais le morceau s'arrete juste avant la ligne "Toutes les 4 000 heures", la reponse est coupee. Les deux suivants sont le rapport d'incident de la presse 3 et la notice du tour, qui parlent aussi d'huile et de presse.

## 4. Décision : l'ADR 007 « taille des morceaux »

Copiez `docs/adr/000-modele.md` en `docs/adr/007-taille-des-morceaux.md` et remplissez-le avec **vos** mesures.

## 5. Questions de compréhension

1. Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?

Comme ca dans les tests on peut lui passer un faux LLM qui repond ce qu'on veut, sans Ollama ni reseau. Sinon les tests appelleraient Ollama qui n'est pas installe sur le runner GitHub, donc ConnectError et la CI serait rouge.

2. Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?

Non, il prouve juste que notre code renvoie l'erreur au LLM une seule fois, car c'est le faux LLM qui donne la bonne reponse au 2e essai. Le vrai modele peut tres bien refaire la meme erreur.

3. Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?

Chaque modele range le sens a sa facon dans ses propres dimensions, donc les vecteurs de deux modeles differents ne sont pas comparables. Le cosinus ne voudrait plus rien dire et la recherche rendrait n'importe quel morceau.

4. Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?

Pas vraiment, dans le cours une phrase sans rapport donne deja 0,38 alors que deux phrases proches donnent 0,63. Un score seul ne veut pas dire grand chose, il faut surtout le comparer aux scores des autres morceaux.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :

…

## 7. Ce qui reste flou

…
