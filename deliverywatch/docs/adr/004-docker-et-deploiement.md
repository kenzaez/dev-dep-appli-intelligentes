# ADR 004 : modèle hors de l'image, version choisie dans .env
**Statut :** acceptée

**Contexte.** Il faut livrer la même application partout, et pouvoir revenir en arrière vite.

**Options.** 1) Modèle dans l'image. 2) Modèle monté par un volume.

**Décision.** L'image contient le code, les bibliothèques et les procédures fictives. Le modèle, l'index et les données sont montés par des volumes, le modèle en
lecture seule. Une seule image sert à l'API et à l'interface. Un tag `v*` la publie sur ghcr.io ; pour changer de version ou revenir en arrière,
on modifie `DW_IMAGE` dans `.env`.

**Conséquences.** On change de modèle sans reconstruire l'image. En échange, il faut copier `models/` sur le serveur et noter quelle version du modèle va avec
quelle version du code (`/v1/predict` renvoie `version_modele`). L'image pèse 1,1 Go.
