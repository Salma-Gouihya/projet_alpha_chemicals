# Alpha Chemicals — Prédiction des retards de livraison

Projet de stage (Ingénierie IA & Data) : chaîne complète **EDA → ETL → Machine Learning → Dashboard Power BI**
sur un jeu de données public de livraison (*Amazon Delivery*, Kaggle) utilisé comme **proxy** faute de données
réelles de logistique chimique.

## Structure du projet

```
data/
  raw/deliverytime.csv              # 43 648 livraisons, 17 colonnes (source)
  processed/deliverytime_clean.csv  # dataset nettoyé (31 colonnes) — lu par Power BI et par 03_ML
models/
  final_model_pipeline.pkl          # ARTEFACT FINAL : pipeline complet (encodage + modèle)
  model.pkl                         # copie du pipeline final (nom historique conservé)
  model_metadata.json               # modèle, features + ordre, seuil, métriques de test
  encoder_*.pkl                     # LabelEncoders de l'ETL (rétro-compatibilité)
  comparaison_modeles_*.csv         # comparaison des modèles (validation / test)
  importance_features.csv           # importance des features du modèle final
  robustesse_grocery.csv            # expériences de robustesse (dépendance à la catégorie Grocery)
powerbi/                            # tables auxiliaires exportées pour le dashboard (scripts/export_powerbi.py)
notebooks/
  01_EDA.ipynb                      # exploration et diagnostic qualité
  02_ETL.ipynb                      # nettoyage, corrections, feature engineering, export
  03_ML.ipynb                       # fuite de données, modélisation, sélection, artefacts
  legacy/                           # versions initiales des notebooks (sauvegarde)
RAPPORT_AMELIORATIONS.md            # audit, décisions, résultats, recommandations Power BI
GUIDE_POWERBI.md                    # plan détaillé du dashboard (mesures DAX, pages, visuels)
RAPPORT_ROBUSTESSE.md               # robustesse Grocery, décision Order_Rating, modèle final
```

## Installation

```bash
python -m venv .venv && source .venv/bin/activate    # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

## Exécution du pipeline

Dans l'ordre, depuis le dossier `notebooks/` :

1. `01_EDA.ipynb` — analyse exploratoire (lecture seule, aucun export)
2. `02_ETL.ipynb` — produit `data/processed/deliverytime_clean.csv` et les encodeurs
3. `03_ML.ipynb` — produit les artefacts de `models/`

Ou en ligne de commande :

```bash
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 01_EDA.ipynb 02_ETL.ipynb 03_ML.ipynb
```

## Cible et moment de la prédiction

- **Cible** : `Delay = 1` si `Delivery_Time > 60 minutes`.
  ⚠️ Le seuil de 60 minutes est une **hypothèse expérimentale de POC** : le dataset ne contient ni SLA ni heure de
  livraison promise. Le taux de retard qui en découle (89,19 %) dépend entièrement de ce seuil (27,9 % à 150 min)
  et ne doit pas être présenté comme une performance opérationnelle réelle.
- **Moment de prédiction** : à la commande / planification, **avant l'exécution de la livraison**. Les variables
  connues seulement pendant ou après la livraison (`Delivery_Time`, `Pickup_Delay`) sont exclues des features.
  `Order_Rating` est également exclue : sa disponibilité au moment de la prédiction n'a pas pu être vérifiée
  (voir `RAPPORT_ROBUSTESSE.md`).

## Modèle final

`XGBoost + scale_pos_weight` avec One-Hot Encoding, sérialisé sous forme de `Pipeline` scikit-learn
(prétraitement + modèle dans un seul artefact).

Métriques sur le **jeu de test** (6 548 livraisons, jamais utilisé pour les décisions de modélisation) :

| Métrique | Valeur |
|---|---|
| Accuracy | 89,0 % |
| Recall classe 1 « en retard » | 89,9 % |
| Recall classe 0 « à l'heure » | 82,1 % |
| F1 classe 1 / classe 0 | 93,6 % / 61,8 % |
| ROC-AUC | 96,0 % |
| PR-AUC classe 1 / classe 0 | 99,5 % / 82,4 % |

Baseline naïve (« toujours en retard ») : 89,19 % d'accuracy, mais 0 % de rappel sur la classe 0 — d'où le choix
de ne pas sélectionner le modèle sur l'accuracy.

⚠️ **Ces chiffres surestiment la généralisation.** Ils dépendent fortement de la catégorie *Grocery*, seule
catégorie qui ne dépasse jamais 60 minutes dans ce dataset. Sur le sous-ensemble hors *Grocery* (modèle réentraîné,
jeu de test dédié) : ROC-AUC 91,4 % et PR-AUC classe 0 27,5 %. Détails en section 12bis de `03_ML.ipynb` et dans
`RAPPORT_ROBUSTESSE.md`.

## Utilisation du modèle

```python
import joblib, json, pandas as pd

pipeline = joblib.load('models/final_model_pipeline.pkl')
meta = json.load(open('models/model_metadata.json', encoding='utf-8'))

commande = pd.DataFrame([{
    'Weather': 'Stormy', 'Traffic': 'Jam', 'Vehicle': 'motorcycle', 'Area': 'Metropolitian',
    'Category': 'Electronics', 'Time_Slot': 'Soir', 'Distance_KM': 14.2, 'Order_Hour': 20,
    'Agent_Age': 34, 'Order_DayOfWeek': 4, 'Is_Weekend': 0, 'Coord_Invalid': 0,
}])[meta['features_ordre']]

pipeline.predict_proba(commande)[:, 1]   # probabilité de retard
```

Le pipeline prend les variables **brutes** : l'encodage est appliqué en interne, dans le même ordre qu'à
l'entraînement.

## Power BI

Le dashboard n'est pas versionné ici et n'est pas modifié par ce pipeline. Le fichier
`data/processed/deliverytime_clean.csv` conserve **toutes** les colonnes de la version précédente (mêmes noms,
mêmes valeurs) ; les nouvelles colonnes sont ajoutées.

**`GUIDE_POWERBI.md`** décrit le dashboard cible page par page (mesures DAX, visuels, formulations à employer).
Les tables auxiliaires qu'il utilise sont dans `powerbi/` et se régénèrent avec :

```bash
python scripts/export_powerbi.py
```
