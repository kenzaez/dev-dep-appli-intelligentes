# DeliveryWatch

Prédire les commandes qui risquent d'arriver en retard, expliquer pourquoi, et aider le responsable logistique à agir.
Groupe : Kenza Ezzahed, Oumnia El Fatimi, Aymane Ameur El Idrissi, Adnane Belayachi.

**Nouveau dans le projet ? Commencez par le [guide](docs/guide.md).**

## Installer
Il faut Python 3.11 ou plus. Docker et [Ollama](https://ollama.com) sont nécessaires seulement pour les conteneurs et l'assistant.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
copy .env.example .env      # puis changez les deux clés
```

## Préparer les données et les modèles
Téléchargez [Olist sur Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) et décompressez les 9 CSV dans `data/raw/`.

```powershell
python -m deliverywatch.data          # environ 1 min
python -m deliverywatch.train         # quelques minutes
ollama pull qwen2.5:1.5b
ollama pull qwen3-embedding:0.6b
python -m deliverywatch.rag.index     # l'index des procédures
```

Sans Olist, `python -m deliverywatch.data --synthetique` crée de petites données inventées pour essayer.

## Lancer
```powershell
docker compose up --build
```
- Tableau de bord : http://localhost:8501 (entrez la valeur de `DW_API_KEY`)
- Documentation de l'API : http://localhost:8000/docs

Si un port est déjà pris, changez `DW_PORT` ou `DW_UI_PORT` dans `.env`.

Sans Docker, dans deux terminaux :
```powershell
uvicorn deliverywatch.api.main:app --env-file .env
python -m streamlit run ui/app.py
```

## Vérifier
```powershell
ruff check .
python -m pytest                                      # 1 à 4 min, sans Internet ni Ollama
python -m deliverywatch.simulate --key VOTRE_CLE      # durée des réponses
python -m deliverywatch.drift                         # dérive des données
python -m deliverywatch.rag.evaluate                  # qualité de l'assistant, 10 min environ
mlflow ui --backend-store-uri sqlite:///mlflow.db     # les entraînements
```

## Documents
| Document | Contenu |
|---|---|
| [Guide](docs/guide.md) | Comprendre et présenter le projet |
| [Cahier des charges](docs/cahier-des-charges.md) | Ce qui était demandé |
| [Étude de conception](docs/etude-de-conception.md) | Les choix et l'architecture |
| [Fiche du modèle](docs/model_card.md) | Usage, performances, limites |
| [Rapport](docs/rapport.md) | Résultats face aux critères |
| [Audit de sécurité](docs/securite.md) | Ce qui a été vérifié |
| [ADR](docs/adr) | Les douze décisions importantes |

Données : Olist, licence CC BY-NC-SA 4.0, usage non commercial. Elles ne doivent pas être mises dans Git.
