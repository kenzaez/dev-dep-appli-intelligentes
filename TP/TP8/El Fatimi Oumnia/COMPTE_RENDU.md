# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :**   ·  **Membres :** Oumnia El Fatimi  ·  **Date :** 10/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP8.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    Less than a second ago
qwen2.5:1.5b            65ec06548149    986 MB    About a minute ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
(non relevé : j'ai écrit le code avant de lancer pytest. Le polycopié annonce : 16 failed, 57 passed)
```

Après le code des deux sprints :

```
73 passed, 4 warnings in 146.92s (0:02:26)
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 1/5  ·  Avec : 5/5

Résultat mesuré (`qwen2.5:1.5b`, température 0) : **sans schéma 0/5**, **avec schéma 5/5**.
Sans schéma, le modèle ajoute toujours ```` ```json ```` autour de sa réponse, donc Pydantic la refuse.
Il écrit aussi souvent les champs en anglais (`symptom`, `urgency`) et met une phrase libre dans le symptôme.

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
    for essai in range(2):                      # au plus deux essais
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)   # lit ET vérifie
        except ValidationError as err:
            if essai == 0:                      # seconde chance : le modèle voit son erreur
                consigne += f"\n\nRéponse invalide : {err.errors()[0]['msg']}. Corrige et réponds en JSON."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour les cinq messages, et le temps de réponse (portable sans carte graphique, modèle déjà chargé) :

```
> la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}      7.7 s
> Compresseur C2 : bruit métallique au démarrage, rien d'urgent
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}       7.7 s
> fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine
{"machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null}                   5.4 s
> convoyeur 4 à l'arrêt complet, la ligne est bloquée
{"machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null}          6.5 s
> pompe P7 un peu chaude (62 degrés) mais tourne normalement
{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}             7.3 s
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

- Message : « pompe P7 un peu chaude (62 degrés) mais tourne normalement »
- Réponse : `{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}`
- Ce qui est faux : c'est une petite surchauffe, pas « autre ». L'urgence devrait être 1, car la pompe tourne normalement.
  Pydantic accepte quand même : il vérifie la forme, pas le sens.
- Autre cas : pour la presse 3, le modèle garde « vibration » et oublie la surchauffe, car il n'y a qu'une case symptôme.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

Meilleur hit@1 : 30 mots, car un petit morceau parle d'une seule idée.
Meilleur hit@3 : 150 mots, car un grand morceau a plus de chances de contenir la réponse.

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement
    morceaux = []
    for debut in range(0, max(len(mots), 1), pas):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):         # le dernier morceau atteint la fin : aucun mot perdu
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]        # le vecteur de la question, longueur 1
    scores = index.vecteurs @ q                 # tous les cosinus d'un coup
    meilleurs = np.argsort(scores)[::-1][:k]    # du plus grand au plus petit
    return [
        {"source": index.morceaux[i]["source"], "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in meilleurs
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) :

```
===== taille 60, chevauchement 15 (par défaut)
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 115 s -> ...\index
> python -m maintai.rag.index --question "Que faire si la vibration dépasse 15 mm/s ?"
0.666  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.635  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.577  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
hit@1 = 0.60 (9/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : La bande transporteuse ne bouge plus, que vérifier en premier ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?

===== taille 30, chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 137 s -> ...\index
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?

===== taille 150, chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 125 s -> ...\index
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 137 | 0.53 (8/15) | 0.80 (12/15) |
| 60, 15 | 55 | 115 | 0.60 (9/15) | 0.87 (13/15) |
| 150, 30 | 22 | 125 | 0.67 (10/15) | 0.87 (13/15) |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

Question : « Le moteur de la presse est brûlant, faut-il l'arrêter ? » (attendu : `procedure_surchauffe.md`).
Avec des morceaux de 60 mots, la recherche a rendu :

```
0.599  rapport_incident_2024_03.md      # Rapport d'incident : presse 3, mars 2024 ## Faits Le 12 mars, la pre...
0.586  notice_compresseur.md            d'air supérieure à 100 °C déclenche l'arrêt automatique : vérifier le ...
0.558  notice_convoyeur.md              glissé. Si le moteur ne tourne pas, vérifier d'abord l'arrêt d'urgence...
```

Ces morceaux contiennent les mêmes mots que la question (« presse », « moteur », « arrêt »).
La procédure de surchauffe ne dit pas « brûlant ». Le petit modèle ne fait pas assez le lien entre « brûlant » et « surchauffe ».

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` : morceaux de **150 mots, chevauchement 30**.

## 5. Questions de compréhension

1. **Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?**
   Pour pouvoir changer de LLM facilement. Dans les tests, on utilise un faux LLM. Sinon, la CI échouerait, car la machine de GitHub n'a pas Ollama.

2. **Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?**
   Non. Il prouve seulement que notre code renvoie l'erreur une fois. La réponse corrigée vient du faux LLM, elle est écrite dans le test.

3. **Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?**
   Chaque modèle a sa propre façon de représenter un texte. Les vecteurs de deux modèles différents ne sont pas comparables. Si on change de modèle, il faut reconstruire l'index.

4. **Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?**
   Non, pas avec ce modèle. Les bons morceaux ont entre 0,58 et 0,67 environ, et une phrase sans rapport a déjà environ 0,38.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI 
## 7. Ce qui reste flou

- Comment éviter les réponses valides mais fausses ? Peut-être avec des exemples dans la consigne.
- Que faire quand un message contient deux symptômes ?
- Est-ce que 15 questions suffisent pour choisir la taille des morceaux ?