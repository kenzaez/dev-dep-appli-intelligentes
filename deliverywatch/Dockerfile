# DeliveryWatch : le code et ses bibliothèques. Ni données, ni modèle, ni secret.
FROM python:3.11-slim

# LightGBM a besoin de la bibliothèque OpenMP
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Les bibliothèques d'abord : cette étape lente reste en cache tant que la liste ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# Le code ensuite, il change plus souvent
COPY deliverywatch ./deliverywatch
COPY ui ./ui
COPY corpus ./corpus

# L'application n'a pas besoin des droits d'administrateur
RUN useradd --create-home app && mkdir -p logs index && chown app logs index
USER app
ENV PYTHONPATH=/app PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["uvicorn", "deliverywatch.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
