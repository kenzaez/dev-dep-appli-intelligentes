# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** g1  ·  **Membres :** Kenza Ezzahed  ·  **Date :** 10/12/2026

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
(non relevé : le code a été écrit avant le premier pytest ; attendu par le polycopié : 16 failed, 57 passed)
```

Après le code des deux sprints :

```
73 passed, 4 warnings in 146.92s (0:02:26)
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 2  ·  Avec : 5

Sans schéma, je pense que le modèle va parfois ajouter du texte autour du JSON ou mal nommer
les champs, donc seulement 2 réponses sur 5 passeront Pydantic. Avec le schéma imposé par
`format`, le modèle ne peut écrire que du JSON qui respecte le formulaire : 5 sur 5.

Mesuré ensuite (Ollama, `qwen2.5:1.5b`, température 0) : **sans schéma 0/5 valides**, **avec schéma 5/5 valides**.
Sans schéma, le modèle encadre toujours sa réponse par ```` ```json ... ``` ```` (Pydantic refuse : « Invalid JSON: expected value at line 1 column 1 »),
écrit souvent `symptom` / `urgency` en anglais, et met une phrase libre dans le symptôme (« chauffe, 85 °C, et vibre fort… »).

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
- Ce qui est faux : le symptôme décrit est une **surchauffe** (légère), pas « autre » ; et l'urgence 2 est
  surestimée pour une machine qui « tourne normalement » (on attendrait 1). Pydantic accepte, car « autre »
  fait partie des six valeurs et 2 est entre 1 et 3 : le formulaire vérifie la **forme**, pas le **sens**.
- Autre cas : « la presse 3 chauffe, 85 °C, et vibre fort » donne `symptome: "vibration"` ; la surchauffe
  (85 °C, le seuil de la procédure) est perdue, car le formulaire n'a qu'une case symptôme.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

Je pense que les morceaux de 150 mots auront le meilleur hit@3, parce qu'un long morceau a plus
de chances de contenir la réponse attendue avec son contexte (nom de la machine + chiffre).
Pour le hit@1, je pense que les morceaux de 30 mots seront meilleurs, parce qu'un petit morceau
parle d'un seul sujet : son vecteur est plus précis et se rapproche plus de la question.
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

« Le moteur de la presse est brûlant, faut-il l'arrêter ? » (attendu : `procedure_surchauffe.md`, « 85 °C »).
Avec des morceaux de 60 mots, le top 3 est :

```
0.599  rapport_incident_2024_03.md      # Rapport d'incident : presse 3, mars 2024 ## Faits Le 12 mars, la pre...
0.586  notice_compresseur.md            d'air supérieure à 100 °C déclenche l'arrêt automatique : vérifier le ...
0.558  notice_convoyeur.md              glissé. Si le moteur ne tourne pas, vérifier d'abord l'arrêt d'urgence...
```

La question emploie « presse », « moteur » et « arrêter » : le rapport d'incident de la presse 3 parle
justement de la presse, et les notices du compresseur et du convoyeur de « moteur » et d'« arrêt ».
La procédure de surchauffe, elle, dit « température », « 85 °C », « surchauffe » : le mot « brûlant »
n'y apparaît pas, et le petit modèle d'embedding (0,6 milliard de paramètres) ne rapproche pas assez
« brûlant » de « surchauffe » pour battre des morceaux qui partagent le nom de la machine.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` : morceaux de **150 mots, chevauchement 30**.

## 5. Questions de compréhension

1. **Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?**
   Pour pouvoir changer de LLM sans toucher au code : en service on passe `ollama_incident`, dans les tests
   un faux LLM qui rend des réponses écrites d'avance (valides, invalides). Sans ce paramètre, la fonction
   appellerait Ollama en dur : la machine Linux de GitHub n'a pas Ollama, les tests échoueraient (ConnectError),
   et même avec Ollama ils seraient lents (≈ 7 s par appel) et non reproductibles. Passer à une API payante
   ne changera qu'une fonction.

2. **Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?**
   Non. Il prouve que **notre code** renvoie la consigne une seconde fois avec « Réponse invalide : … »,
   et qu'il accepte une seconde réponse valide. C'est le faux LLM qui « corrige » : la seconde réponse
   est écrite dans le test. Que `qwen2.5:1.5b` corrige vraiment son erreur reste à mesurer sur de vrais messages.

3. **Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?**
   Chaque modèle range les textes dans son propre espace : les 1024 nombres d'un modèle n'ont pas le même
   sens que ceux d'un autre (et les tailles peuvent même différer). Le cosinus entre un vecteur de question
   d'un modèle et un vecteur de morceau d'un autre ne mesurerait rien. Changer de modèle oblige à reconstruire l'index.

4. **Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?**
   Non, avec ce modèle. Ici les bons morceaux obtiennent environ 0,58 à 0,67, et une phrase sans rapport
   donne déjà environ 0,38 (polycopié). 0,40 est au niveau du « bruit » : le score ne vaut que comparé
   aux autres scores du même modèle, pas dans l'absolu.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :
Branche : tp8, créée depuis main.
Commit : « TP8 : rendu Kenza Ezzahed », dans le dossier TP/TP8/Kenza ezzahed
(COMPTE_RENDU.md, maintai/llm.py, maintai/rag/index.py, docs/adr/007-taille-des-morceaux.md).
Pull request : pas encore ouverte.
CI : pas de run, car le ci.yml du TP8 n'est pas à la racine du dépôt.
Tests en local : 73 passed, ruff check sans erreur.

## 7. Ce qui reste flou

- Comment vérifier qu'un incident est juste, et pas seulement valide : Pydantic vérifie la forme,
  mais rien ne détecte que « pompe un peu chaude » devient « autre », urgence 2.
- Le formulaire n'a qu'une case symptôme : que faire quand le message en décrit deux
  (surchauffe ET vibration) ?
- À partir de quel score de cosinus peut-on dire qu'un morceau est vraiment pertinent ?
  0,58 est-il bon ou pas avec ce modèle ?
- Avec seulement 15 questions de test, une question vaut 0,07 de hit@k : est-ce assez
  pour choisir une taille de morceaux ?
- Comment le LLM va lire les morceaux trouvés en séance 11, et si 450 mots de contexte
  seront trop lents sur un portable sans carte graphique.
