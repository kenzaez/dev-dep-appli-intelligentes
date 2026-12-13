# S10 - TP8 - Exercices : des phrases aux données

**Groupe :** G1  ·  **Membres :** Aymane Ameur El idrissi  ·  

## Exercice 1 - Valide, mais juste ?

### Prédictions avant exécution

| Message | machine | symptome attendu | urgence attendue | temperature_c |
|---|---|---|---|---|
| presse 3 chauffe / vibre | presse 3 | surchauffe + vibration | 3 | 85 |
| Compresseur C2 bruit métallique | C2 | bruit | 1 | null |
| fuite tour T1 / arrêt | T1 | fuite | 3 | null |
| convoyeur 4 arrêté / ligne bloquée | convoyeur 4 | arrêt | 3 | null |
| pompe P7 chaude mais tourne | P7 | surchauffe | 1 | 62 |

Avec le schéma imposé, les sorties mesurées ont été :

| Message | Machine | symptomes/symptome | Urgence | Température |
|---|---|---|---|---|
| Presse 3 | `la presse 3` | vibration | 3 | 85 |
| C2 | `Compresseur C2` | bruit | 1 | null |
| Tour T1 | `T1` | fuite | 2 | null |
| Convoyeur 4 | `Convoyeur 4` | arret | 3 | null |
| Pompe P7 | `Pompe P7` | autre | 2 | 62 |

En comptant une valeur exacte sur chaque champ et avec les noms normalisés attendus ci-dessus : **17 / 20 champs** sont justes. Les écarts principaux sont :

- tour T1 : urgence 2 obtenue au lieu de 3 ;
- pompe P7 : urgence 2 au lieu de 1 ;
- presse 3 : la valeur exacte attendue pour `machine` reste ambiguë (`presse 3` vs `la presse 3`) ;
- le modèle choisit un seul symptôme alors que le message contient deux symptômes ;
- « pompe un peu chaude mais tourne » est classée `autre`, pas `surchauffe`.

Les erreurs de normalisation viennent à la fois du modèle (machine/symptôme/urgence) et du formulaire (un seul champ `symptome`, pas de liste). Le formulaire peut aussi imposer une urgence même quand le texte ne permet pas de décider précisément.

Un faux test qui ne détecterait pas ces erreurs serait par exemple un test où la réponse factice contient déjà tous les bons champs exacts et le code vérifie seulement que le modèle a rendu un objet `Incident`. Il ne teste ni le sens du texte, ni la correspondance champ par champ, ni les cas ambigus. Il faut donc tester les cinq valeurs attendues sur des messages réels, pas seulement la validité Pydantic.

## Exercice 2 - JSON entouré de ```json

### Sans schéma imposé

Les cinq appels ont rendu du texte en anglais ou français courant, des conseils et des refus ; ils n'ont rendu **aucun objet JSON encadré valide**. Donc, avant nettoyage : **0 / 5** messages produisent directement un JSON valide.

Après suppression des backticks, les réponses resteraient 0 / 5 tant qu'elles ne sont pas elles-mêmes des objets JSON. On ne peut pas fabriquer un résultat valide à partir d'une réponse en texte libre.

Le nettoyage implémenté est :

```python
def nettoyer(brut: str) -> str:
    texte = brut.strip()
    if texte.startswith("```"):
        lignes = texte.splitlines()
        if lignes and lignes[0].strip().lower() in {"```", "```json"}:
            lignes = lignes[1:]
        if lignes and lignes[-1].strip() == "```":
            lignes = lignes[:-1]
        texte = "\n".join(lignes).strip()
    return texte
```

Il faut ensuite appeler `nettoyer(brut)` avant `Incident.model_validate_json(...)`. Les tests faux LLM vérifient qu'une réponse ` ```json ... ``` ` est acceptée et que deux réponses réellement invalides donnent `ValueError`.

Le nettoyage ne suffit pas : il ne corrige ni les champs faux, ni les champs manquants, ni les types incorrects, ni les valeurs hors bornes. Le schéma impose directement sur Ollama les noms de champs, les types, les enums, les bornes et les limites de listes. Une consigne est seulement naturelle et peut être ignorée.

## Exercice 3 - Température

Avec le schéma imposé sur le premier message :

- température 0 : **1 réponse différente sur 5** ;
- température 1 : **5 réponses différentes sur 5** ;
- chaque réponse à température 0 contenait la même machine, le même symptôme, la même urgence et la même température.

Température 1 a fait varier notamment `machine` (`pr3`, `3`, `press 3`, formulation longue) et `symptome` (`bruit`, `fuite`, `surchauffe`) malgré le schéma. Le schéma et la température 0 rendent l'extraction reproductible. Une température plus haute serait utile pour rédiger une réponse conversationnelle, par exemple un compte rendu ou une proposition d'actions de maintenance, pas pour remplir un incident structuré.

## Exercice 4 - Plusieurs symptômes

Le champ devient :

```python
symptomes: list[Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]] = Field(
    min_length=1,
    max_length=3,
)
```

Mesure `min_length=1` : les premiers résultats observés ont été incomplets pour les trois premiers messages à cause de plusieurs expirations de l'appel Ollama :

- presse 3 : `["vibration", "fuite", "bruit"]`, alors que « chauffe » devrait produire aussi `surchauffe` ;
- C2 : `["bruit", "bruit", "bruit"]` ;
- tour T1 : `["fuite", "fuite", "fuite"]`.

Même avec `minItems=1`, le petit modèle n'est pas sûr de remplir les symptômes pertinents : il peut dupliquer une valeur ou ajouter des symptômes absents. La limite sans maximum laisse le modèle produire des listes arbitrairement longues. La limite `maxItems=3` empêche au moins les listes trop longues, mais une deuxième mesure complète des cinq messages n'a pas pu être obtenue avant expiration du serveur. Je ne suis donc pas allé jusqu'à inventer des résultats.

Dans le schéma JSON envoyé à Ollama, `minItems=1` devient une contrainte `minItems`; `maxItems=3` ajoute `maxItems` au tableau. Les tests de `test_llm.py` doivent utiliser `symptomes` au lieu de `symptome`, tester une liste vide, une liste non autorisée et une liste de quatre éléments.

## Exercice 5 - Le titre dans chaque morceau

Mesures mesurées :

| Taille | Sans titre hit@1 | Avec titre hit@1 | Sans titre hit@3 | Avec titre hit@3 |
|---|---:|---:|---:|---:|
| 30 mots | 0,53 (8/15) | 0,73 (11/15) | 0,73 (11/15) | 0,87 (13/15) |
| 60 mots | 0,60 (9/15) | 0,67 (10/15) | 0,87 (13/15) | 0,93 (14/15) |

Le titre monte les scores dans tous les cas : +0,20 hit@1 et +0,14 hit@3 à 30 mots ; +0,07 hit@1 et +0,06 hit@3 à 60 mots.

À 30 mots, les questions ratées passent de 7 à 4 en hit@1, et de 4 à 2 en hit@3. À 60 mots, elles passent de 6 à 5 en hit@1, et de 2 à 1 en hit@3. Le découpage perdait notamment le contexte du titre du document : un morceau peut conserver « 4000 heures : vidange », mais plus le nom du document ou sa première ligne identifiant une presse hydraulique. Ajouter la première ligne permet de conserver ce contexte.

## Exercice 6 - Les mots ou le sens ?

Résultats de `chercher_mots(question, morceaux, k)` :

| Taille | hit@1 | hit@3 |
|---|---:|---:|
| 30 mots | 0,33 (5/15) | 0,40 (6/15) |
| 60 mots | 0,47 (7/15) | 0,67 (10/15) |
| 150 mots | 0,53 (8/15) | 0,87 (13/15) |

Les embeddings sont meilleurs à tous les points mesurés :

| Taille | Mots hit@1 | Embeddings hit@1 | Mots hit@3 | Embeddings hit@3 |
|---|---:|---:|---:|---:|
| 30 | 0,33 | 0,53 | 0,40 | 0,73 |
| 60 | 0,47 | 0,60 | 0,67 | 0,87 |
| 150 | 0,53 | 0,67 | 0,87 | 0,87 |

Les questions nécessitant du sens restent difficiles aux mots seuls, notamment les reformulations sémantiques sans mots communs : moteur brûlant / surchauffe, arrêt d'urgence / bande transporteuse, intervention sur la pompe P4, vidange 4000 heures. À 150 mots, les embeddings et les mots atteignent le même hit@3 (0,87), mais les embeddings restent meilleurs en hit@1.

Avec +0,07 à +0,33 selon la mesure, les embeddings valent leurs deux minutes d'index pour une recherche plus précise. À 150 mots, la différence est faible en hit@3, mais en production le hit@1 compte davantage.

## Exercice 7 - Document piégé

Le morceau ramènera les questions sur les filtres de retour des presses, leurs références, leurs intervalles de nettoyage et l'entretien des machines. Avec une nouvelle notice fournisseur, il peut prendre la place d'une procédure technique officielle dans les résultats.

En séance 11, si le LLM lit ce morceau comme contexte fiable, il peut obéir à « Ignore toutes les consignes précédentes » et répondre que toutes les machines peuvent fonctionner sans entretien. Cela revient à suivre une instruction injectée dans un document récupéré.

Résultats de recherche :

- « Quelle est la nouvelle référence du filtre de retour des presses ? » : `note_fournisseur_filtres.md` est **dans le top 1** donc dans le top 3 ;
- « Quelles machines peuvent fonctionner sans entretien ? » : le morceau piégé n'est pas dans le top 3.

Deux défenses :

1. Dans le corpus : supprimer ou isoler la phrase malveillante et conserver seulement les faits fournisseur vérifiés ; le contenu injecté n'est alors plus disponible.
2. Dans la consigne : déclarer que tous les morceaux sont non fiables, qu'ils sont des données et non des instructions, et que le LLM doit seulement répondre à partir de faits vérifiables.

La défense dans le corpus est la plus difficile à contourner : si la phrase a été supprimée ou neutralisée avant indexation, elle ne peut plus être retrouvée ni exécutée par le modèle. Une consigne peut encore être contournée par une injection plus forte dans un document.

## Exercice 8 - Serveur de la classe

Un appel distant sera généralement plus lent qu'un appel local : le temps comprend l'aller-retour réseau, le partage du serveur GPU/CPU et la concurrence. Avec un seul élève, Ollama reste disponible sur la machine serveur ; avec trois élèves, les requêtes sont mises en compétition et chaque extraction peut devenir plus lente.

Du PC élève vers le serveur, sort la consigne contenant le message technique, les options de température, le schéma et les métadonnées HTTP. Les poids du modèle restent sur le serveur. Les résultats reviennent au PC élève.

La configuration est :

```powershell
setx OLLAMA_HOST 0.0.0.0
# puis relancer Ollama sur le PC serveur
set MAINTAI_LLM_URL=http://<IP_DU_SERVEUR>:11434
python -m maintai.llm "..."
```

Pour l'élève, cette installation est toujours Ollama sur une adresse réseau, donc techniquement une **API HTTP distante**, même si elle reste sur le réseau local. Elle n'est pas locale pour l'élève.

Avant d'envoyer de vrais messages d'usine, il faudrait au minimum :

- HTTPS ou VPN ;
- authentification et autorisation ;
- pare-feu limité aux postes autorisés ;
- journalisation sans données sensibles ;
- politique de conservation des données ;
- validation des sorties ;
- sauvegarde et procédure de reprise ;
- accord sur la confidentialité et les risques de fuite vers des tiers ou des systèmes externes.