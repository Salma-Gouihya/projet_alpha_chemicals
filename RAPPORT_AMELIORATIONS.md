# Rapport d'audit et d'amélioration — pipeline Python / Data / ML

Périmètre : `01_EDA.ipynb`, `02_ETL.ipynb`, `03_ML.ipynb`, datasets, modèle et encodeurs.
**Le dashboard Power BI et les fichiers `.pbix` n'ont pas été touchés** (aucun `.pbix` n'est d'ailleurs versionné
dans le dépôt). Les recommandations Power BI, à appliquer manuellement, sont en section L.

> **Mise à jour ultérieure** — une analyse de robustesse a depuis été menée (`RAPPORT_ROBUSTESSE.md`) : `Order_Rating`
> a été **retirée** du modèle final (disponibilité au moment de la prédiction non vérifiable) et le modèle a été
> réentraîné. Les métriques finales de référence sont désormais celles de ce second rapport (test : accuracy 89,03 %,
> ROC-AUC 95,99 %, PR-AUC classe 0 82,40 %). Les chiffres ci-dessous restent ceux de la version incluant
> `Order_Rating` et sont conservés à titre d'historique de l'audit.

Toutes les métriques citées proviennent de l'exécution complète des notebooks (sorties conservées dans les
fichiers `.ipynb`) et des exports `models/comparaison_modeles_validation.csv` et
`models/comparaison_modeles_test.csv`.

---

## A. Problèmes trouvés

### Audit du pipeline existant (Tâche 1)

| Question | Constat sur le code d'origine |
|---|---|
| A. Ce que faisait le pipeline | EDA descriptive → ETL (dates, cible, label encoding, 3 features dérivées, export de 13 colonnes) → ML (XGBoost sur 10 features) |
| B. Features du modèle | `Weather_Encoded`, `Traffic_Encoded`, `Vehicle_Encoded`, `Area_Encoded`, `Order_DayOfWeek`, `Order_Month`, `Order_Quarter`, `Risque_Zone_Trafic`, `Meteo_Risque`, `Congestion` |
| C. Création de la cible | `Delay = (Delivery_Time > 60)`, dans l'ETL |
| D. Découpage | 70 / 15 / 15 stratifié, `random_state=42` — correct, mais le **jeu de test n'était jamais évalué** |
| E. Prétraitement / encodage | Label Encoding uniquement, appliqué **hors** pipeline, non réutilisé à l'inférence |
| F. Modèles entraînés | XGBoost, XGBoost + `scale_pos_weight`, Random Forest `class_weight='balanced'` |
| G. Modèle sauvegardé | `models/model.pkl` = **XGBoost de base** (`scale_pos_weight=None`, vérifié en rechargeant l'objet) |
| H. Cohérence | **Non** : la dernière cellule déclare `best_model = model_balanced`, mais la sauvegarde a lieu **avant**, avec `best_model = model` |

### Problèmes identifiés

1. **Incohérence d'artefact (critique)** — le `model.pkl` livré était le modèle non rééquilibré, alors que le
   notebook déclarait le modèle rééquilibré comme final.
2. **Jeu de test jamais utilisé** — toutes les métriques rapportées étaient des métriques de validation.
3. **Aucun ROC-AUC ni PR-AUC** malgré un déséquilibre de 8,2 : 1 ; interprétation centrée sur l'accuracy.
4. **Modèle sans valeur opérationnelle** — rappel de **0 %** sur la classe « à l'heure » (matrice de confusion :
   0 vrai négatif sur 708) et accuracy (89,12 %) **inférieure** à la baseline naïve (89,19 %).
5. **Features très pauvres** — `Category`, `Distance_KM`, `Agent_Age`, `Order_Rating`, l'heure de commande étaient
   simplement **absentes** du dataset exporté. `Order_Quarter` est constant (un seul trimestre dans les données).
6. **Interprétation de la feature importance fausse** — le texte affirmait que « les features les plus influentes
   sont liées au trafic et à la météo » alors que la sortie affichée juste au-dessus donnait
   `Area_Encoded` 37,5 % en tête.
7. **ETL avec du code mort et des affirmations inexactes** — traitements conditionnés à des colonnes inexistantes
   (`Delivery_Date`, `Is_Weekend`, `Is_Holiday`), bilan annonçant « valeurs manquantes traitées / doublons
   supprimés » alors qu'il n'y en avait aucun, `Meteo_Risque` construit sur des modalités absentes du dataset
   (`Rainy`, `Snowy`) — la feature valait donc 0 pour Fog, Windy, Sandstorms.
8. **Espaces parasites non nettoyés** (`'motorcycle '`, `'scooter '`) et colonne d'index `Unnamed: 0` conservée.
9. **`Order_Time` exporté en texte** avec une date factice (`2025-08-20`), sans extraction de l'heure.
10. **Encodeurs non reproductibles** — `models/encoder_*.pkl` existaient mais n'étaient ni sauvegardés par le
    notebook ETL versionné, ni rechargés à l'inférence.
11. **Prémisses du brief non vérifiées** : `Distance_KM`, `Order_Hour`, `Time_Slot`, `Pickup_Delay`,
    `Category_Encoded`, `Is_Weekend` n'existaient **pas** dans le code versionné, et la feature importance citée
    (Category 41,2 %) ne correspond à aucune sortie du dépôt. L'audit s'appuie donc sur le code réel.

---

## B. Changements effectués

| Fichier | Changement |
|---|---|
| `notebooks/01_EDA.ipynb` | EDA restructurée : structure, contrôles qualité chiffrés, diagnostic des distances, sensibilité du seuil, facteurs associés à la durée, constats explicites |
| `notebooks/02_ETL.ipynb` | Pipeline réorganisé en 10 étapes (chargement → contrôles → manquants → doublons → nettoyage → transformations → feature engineering → distance → validation → export + bilan) ; suppression du code mort ; correction des coordonnées ; `Order_Hour`, `Time_Slot`, `Is_Weekend`, `Distance_KM`, `Pickup_Delay`, `Category_Encoded`, `Coord_Invalid` ; sauvegarde des 5 encodeurs ; export de 31 colonnes |
| `notebooks/03_ML.ipynb` | Réécriture : table de fuite de données, moment de prédiction documenté, prétraitement dans un `Pipeline`, comparaison de 7 modèles, comparaison des encodages, 7 ablations, critère de sélection explicite, évaluation unique sur le test, ROC-AUC / PR-AUC, double lecture de l'importance, sauvegarde + vérification des artefacts, limites et perspectives |
| `notebooks/legacy/` | Sauvegarde des trois notebooks d'origine |
| `data/processed/deliverytime_clean.csv` | 13 → 31 colonnes ; **les 13 colonnes d'origine sont conservées à l'identique** (compatibilité Power BI vérifiée par assertion dans l'ETL) |
| `models/` | `final_model_pipeline.pkl` (pipeline complet), `model.pkl` (même objet), `model_metadata.json`, `encoder_Category.pkl`, tableaux `comparaison_modeles_*.csv` et `importance_features.csv` |
| `requirements.txt`, `README.md`, `.gitignore` | `xgboost` ajouté (utilisé mais non déclaré), documentation d'exécution et d'inférence |

---

## C. Changements NON effectués (et pourquoi)

- **Seuil de 60 minutes conservé** — aucune raison technique de le modifier ; il est désormais explicitement
  documenté comme hypothèse de POC, avec analyse de sensibilité (30 → 150 min).
- **Aucun cap / winsorisation de `Distance_KM`** — après correction de l'erreur de signe, il ne reste aucune valeur
  aberrante (max ≈ 21 km). Un cap au P99 aurait masqué la vraie cause au lieu de la corriger.
- **Aucune ligne supprimée** — pas de doublon, pas de valeur manquante ; les 3 495 lignes à coordonnées absolues
  perdues restent exploitables (écart magasin → client cohérent) et sont tracées par `Coord_Invalid`.
- **Pas de SMOTE / suréchantillonnage** — `scale_pos_weight` suffit et évite de générer des observations
  synthétiques ; ajouter SMOTE aurait alourdi le projet sans gain démontré.
- **Pas d'optimisation d'hyperparamètres poussée (GridSearch/Optuna)** — l'écart entre candidats vient des features,
  pas du réglage fin ; hors périmètre d'un POC de 6 semaines.
- **Pas de découpage temporel** — le dataset ne couvre qu'un trimestre (février → avril 2022).
- **`models/encoder_*.pkl` conservés** bien que le modèle final n'en dépende plus (encodage intégré au pipeline) :
  ils restent utiles pour la rétro-compatibilité et pour Power BI.
- **Aucune modification du dashboard Power BI / des `.pbix`.**

---

## D. Fuite de données (Tâche 2)

Le tableau complet feature par feature (source, disponibilité opérationnelle, risque, explication) est dans la
**section 2 de `03_ML.ipynb`**. Synthèse :

| Feature | Disponibilité | Risque de fuite | Décision |
|---|---|---|---|
| `Delivery_Time` | après la livraison | **Oui — la cible en est déduite** | exclue (déjà exclue dans la v1) |
| `Pickup_Delay` | après l'enlèvement | **Oui** au moment de prédiction retenu (la commande) | exclue |
| `Order_Rating` | ambigu : note du livreur (avant) ou note client (après) | **À clarifier** | conservée, avec ablation chiffrée |
| `Weather`, `Traffic` | relevé au moment de la commande | Non dans le dataset ; en production, exiger des **prévisions** | conservées |
| `Category`, `Area`, `Vehicle`, `Distance_KM`, `Agent_Age`, variables calendaires, `Coord_Invalid` | à la commande / affectation | Non | conservées |

**Moment de prédiction retenu** : *la prédiction est effectuée à la commande / planification, avant l'exécution de
la livraison.* Cette formulation est cohérente avec les features retenues (aucune n'est postérieure à
l'affectation).

**Constats**
- Le pipeline d'origine ne présentait **pas de fuite** : `Delivery_Time` était déjà exclu. Il n'y avait donc rien à
  corriger sur ce point, contrairement à ce que laissait supposer le brief.
- `Pickup_Delay` (nouvellement calculé) a été **écarté par principe**. Mesure de son apport si on l'incluait :
  ROC-AUC 96,74 % vs 96,70 % — **+0,04 point**, négligeable ; l'exclusion ne coûte rien.
- `Order_Rating`, en cas de doute levé dans le mauvais sens, peut être retiré : ROC-AUC 96,24 % au lieu de
  96,70 %, rappel classe 0 83,8 % au lieu de 85,3 %. **Le modèle reste pleinement exploitable sans cette variable.**

---

## E. Outliers de `Distance_KM` — décision et preuves (Tâche 4)

`Distance_KM` n'existait pas dans le projet : elle est calculée par haversine dans l'ETL.

**Distribution avant correction** : min 1,47 / Q1 4,66 / médiane 9,22 / moyenne 27,26 / Q3 13,68 / P95 20,07 /
P99 20,85 / **max 6 884,73 km**.
Comptages : **156** observations > 100 km, > 500 km et > 1 000 km — soit exactement le même sous-ensemble.

**Diagnostic** : ces 156 lignes sont **toutes** celles où `Store_Latitude` est négative alors que `Drop_Latitude`
est positive et de même valeur absolue (ex. −27,163 / +27,233 → écart réel de ~10 km, distance calculée
6 048 km). L'écart médian entre `|lat_magasin|` et `lat_client` y est de 0,060° (≈ 6,7 km), conforme au reste du
dataset. Il s'agit donc d'une **erreur de signe**, pas de livraisons longue distance.

**Décision** : corriger le signe (`abs()`) sur ces 156 lignes ; **ne rien supprimer, ne rien capper**.
Après correction : max **20,97 km**, médiane 9,22 km, aucune observation > 100 km.

Les 3 495 lignes à coordonnées quasi nulles (valeur absolue perdue, écart magasin → client préservé, distances de
1,5 à 20 km) sont **conservées** et signalées par `Coord_Invalid`.

**Impact mesuré sur le modèle** (XGBoost rééquilibré, validation) :

| Variante | Accuracy | Recall 0 | F1 macro | ROC-AUC |
|---|---|---|---|---|
| Distance non corrigée (signe conservé) | 90,33 % | 82,63 % | 79,64 % | 96,52 % |
| **Distance corrigée** | 90,42 % | 83,62 % | 79,91 % | 96,57 % |
| Sans `Distance_KM` du tout | 89,67 % | 84,04 % | 78,88 % | 95,89 % |

La correction apporte un gain **réel mais faible** (+0,05 pt de ROC-AUC) : XGBoost isolait déjà les valeurs
extrêmes. Elle est retenue pour la **justesse de la donnée** (la distance est aussi une mesure du dashboard), pas
pour un gain de performance qu'il serait malhonnête de survendre.

---

## F. Encodage — comparaison et décision (Tâche 5)

Le Label Encoding de la v1 impose un ordre artificiel entre modalités nominales (`Cloudy < Fog < Sandstorms…`).
Comparaison à modèle et hyperparamètres identiques (validation) :

| Modèle | F1 macro | ROC-AUC | PR-AUC classe 0 | Recall 0 | Recall 1 |
|---|---|---|---|---|---|
| XGBoost, label enc. | 85,22 % | 96,57 % | 84,02 % | 61,30 % | 99,23 % |
| XGBoost, one-hot | 85,40 % | 96,63 % | 83,97 % | 61,30 % | 99,31 % |
| XGBoost + `scale_pos_weight`, label enc. | 79,91 % | 96,57 % | 84,07 % | 83,62 % | 91,25 % |
| **XGBoost + `scale_pos_weight`, one-hot** | 79,64 % | **96,70 %** | **84,18 %** | **85,31 %** | 90,67 % |

**Décision : One-Hot Encoding**, intégré au `ColumnTransformer` du pipeline. L'écart est faible (les arbres
absorbent partiellement l'ordre artificiel), mais il est favorable sur les deux critères retenus (ROC-AUC et PR-AUC
classe 0) et supprime une hypothèse ordinale injustifiée. Coût : 44 colonnes au lieu de 13, négligeable ici.
Le prétraitement étant **dans** le pipeline sérialisé, l'inférence applique exactement le même encodage et le même
ordre de colonnes que l'entraînement.

---

## G. Comparaison finale des modèles

Validation (6 547 lignes) — valeurs en %, classe 1 = « en retard », classe 0 = « à l'heure » :

| Modèle | Accuracy | Prec. 1 | Rappel 1 | F1 1 | Prec. 0 | Rappel 0 | F1 0 | F1 macro | ROC-AUC | PR-AUC 1 | PR-AUC 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline « toujours retard » | 89,19 | 89,19 | 100,00 | 94,28 | 0,00 | 0,00 | 0,00 | 47,14 | 50,00 | 89,19 | 10,81 |
| Régression logistique (balanced) | 87,32 | 97,70 | 87,86 | 92,52 | 45,29 | 82,91 | 58,58 | 75,55 | 94,39 | 99,22 | 80,51 |
| Random Forest (balanced) | 92,41 | 96,88 | 94,54 | 95,69 | 62,43 | 74,86 | 68,08 | 81,89 | 96,23 | 99,52 | 83,12 |
| XGBoost (label enc.) | 95,13 | 95,48 | 99,23 | 97,32 | 90,61 | 61,30 | 73,13 | 85,22 | 96,57 | 99,56 | 84,02 |
| XGBoost (one-hot) | 95,20 | 95,49 | 99,31 | 97,36 | 91,56 | 61,30 | 73,43 | 85,40 | 96,63 | 99,57 | 83,97 |
| XGBoost + `scale_pos_weight` (label enc.) | 90,42 | 97,87 | 91,25 | 94,44 | 53,67 | 83,62 | 65,38 | 79,91 | 96,57 | 99,56 | 84,07 |
| **XGBoost + `scale_pos_weight` (one-hot)** | 90,09 | 98,07 | 90,67 | 94,22 | 52,57 | **85,31** | 65,05 | 79,64 | **96,70** | **99,58** | **84,18** |

*(les mêmes tableaux, validation et test, sont exportés dans `models/comparaison_modeles_*.csv`)*

**Étude d'ablation (validation, XGBoost rééquilibré one-hot)** — c'est l'enrichissement des features, et non le
choix d'algorithme, qui explique l'essentiel du progrès :

| Jeu de features | Accuracy | Rappel 0 | F1 macro | ROC-AUC | PR-AUC 0 |
|---|---|---|---|---|---|
| Toutes les features retenues | 90,09 | 85,31 | 79,64 | 96,70 | 84,18 |
| Sans `Order_Rating` | 89,16 | 83,76 | 78,11 | 96,24 | 83,29 |
| Sans `Order_Rating` ni `Agent_Age` | 87,70 | 73,87 | 74,67 | 92,02 | 76,95 |
| Sans `Distance_KM` | 89,67 | 84,04 | 78,88 | 95,89 | 82,63 |
| Sans `Category` | 75,47 | 48,73 | 57,59 | 66,31 | 23,37 |
| **Features de la v1 du pipeline** | 64,64 | 48,87 | 50,03 | **60,39** | **16,25** |
| Avec `Pickup_Delay` (écartée pour fuite) | 90,03 | 84,89 | 79,49 | 96,74 | 84,28 |

---

## H. Modèle final retenu et justification

**Modèle retenu : `XGBoost + scale_pos_weight`, encodage one-hot, seuil de décision 0,5**
(`models/final_model_pipeline.pkl`).

Critère de sélection, documenté dans le notebook, **excluant l'accuracy** :
1. ROC-AUC et PR-AUC de la classe minoritaire (discrimination indépendante du seuil) ;
2. rappel ≥ 80 % sur **les deux** classes au seuil retenu ;
3. utilité opérationnelle (un modèle qui prédit « retard » partout n'apporte rien) ;
4. à performances comparables, préférer le plus simple et le plus stable.

Justification :
- **meilleure ROC-AUC (96,70 %) et meilleure PR-AUC classe 0 (84,18 %)** de tous les candidats ;
- **seul modèle avec un rappel ≥ 80 % sur les deux classes** (85,3 % / 90,7 % en validation) ;
- le XGBoost non rééquilibré a un meilleur F1 macro (85,4 %), mais ne détecte que **61 %** des livraisons tenues
  dans le délai : son F1 macro est tiré par la classe majoritaire, il échoue au critère n° 2 ;
- la régression logistique et le Random Forest sont nettement en retrait sur la PR-AUC de la classe 0 ;
- l'écart train/validation reste maîtrisé (F1 macro 85,6 % vs 79,6 %, ROC-AUC 99,3 % vs 96,7 %) ;
- la courbe seuil / rappel (section 8 du notebook) documente les autres points de fonctionnement possibles si
  l'entreprise privilégie une classe.

---

## I. Métriques finales sur le jeu de test

Test = 6 548 livraisons, **utilisé une seule fois**, après la sélection du modèle.

| Métrique | Classe 0 (« à l'heure ») | Classe 1 (« en retard ») | Global |
|---|---|---|---|
| Precision | 53,23 % | 97,74 % | — |
| Recall | 82,63 % | 91,20 % | — |
| F1-score | 64,75 % | 94,36 % | F1 macro 79,55 % |
| PR-AUC (Average Precision) | 83,13 % | 99,54 % | — |
| Accuracy | — | — | 90,27 % |
| ROC-AUC | — | — | 96,40 % |

Matrice de confusion (test) : 585 vrais négatifs / 123 faux positifs / 514 faux négatifs / 5 326 vrais positifs.

Lecture : le modèle détecte **91,2 % des retards** et **82,6 % des livraisons tenues dans le délai**, contre
respectivement 100 % et **0 %** pour la baseline naïve et pour le modèle sauvegardé dans la version précédente.
La précision de 53,2 % sur la classe 0 signifie qu'environ une prédiction « à l'heure » sur deux est correcte :
c'est le prix du rééquilibrage, acceptable pour un usage d'alerte / priorisation, à réexaminer si l'usage
opérationnel exige une confiance élevée sur cette classe.

---

## J. Fichiers modifiés

**Modifiés** : `notebooks/01_EDA.ipynb`, `notebooks/02_ETL.ipynb`, `notebooks/03_ML.ipynb`,
`data/processed/deliverytime_clean.csv`, `models/model.pkl`, `models/encoder_{Weather,Traffic,Vehicle,Area}.pkl`
(régénérés par l'ETL ; seul `encoder_Vehicle.pkl` change réellement, les modalités étant désormais nettoyées de
leurs espaces parasites), `requirements.txt`, `README.md`, `.gitignore`.

**Ajoutés** : `notebooks/legacy/0{1,2,3}_*_original.ipynb` (sauvegardes), `models/final_model_pipeline.pkl`,
`models/model_metadata.json`, `models/encoder_Category.pkl`, `models/comparaison_modeles_validation.csv`,
`models/comparaison_modeles_test.csv`, `models/importance_features.csv`, `RAPPORT_AMELIORATIONS.md`.

**Non touchés** : `data/raw/deliverytime.csv`, `notebooks/test.ipynb`, dashboard Power BI et fichiers `.pbix`.

Les trois notebooks ont été exécutés de bout en bout dans l'ordre 01 → 02 → 03, sans erreur, et les sorties sont
enregistrées dans les fichiers. La cohérence de l'artefact final est vérifiée **par une assertion dans le
notebook** : le modèle rechargé depuis le disque reproduit exactement les prédictions du modèle déclaré final.

---

## K. Limites restantes

1. Seuil de 60 minutes **expérimental** (aucun SLA dans les données) : le taux de retard de 89,19 % est un artefact
   du seuil (27,9 % à 150 minutes).
2. **Effet `Category` / Grocery** : la catégorie *Grocery* (26,5 min de moyenne contre ~130 min ailleurs, 0 % de
   dépassement) porte à elle seule 72 % du gain XGBoost et 31 points de ROC-AUC en importance par permutation.
   C'est très probablement un **artefact de construction du dataset public**, non transposable à Alpha Chemicals :
   sans cette variable, la ROC-AUC tombe à 66,3 %. C'est la limite la plus importante du POC.
3. **Dataset proxy** (e-commerce indien, février-avril 2022) : aucune contrainte propre au transport de produits
   chimiques (ADR, créneaux réglementaires, matières dangereuses).
4. `Order_Rating` reste **ambigu** (note du livreur ou note client post-livraison) — à clarifier avec le métier.
5. `Weather` et `Traffic` sont des **relevés**, pas des prévisions : en production, la qualité des prévisions
   dégradera probablement les performances.
6. 3 495 lignes (8 %) ont des **coordonnées absolues perdues** : distances exploitables mais géolocalisation
   inutilisable pour une analyse spatiale.
7. **Pas de validation temporelle** (un seul trimestre de données), donc pas de garantie de stabilité dans le temps.
8. Précision modeste (53 %) sur la classe « à l'heure ».
9. L'importance des features mesure l'**utilité pour le modèle**, jamais une causalité.

---

## L. Recommandations Power BI (à appliquer manuellement)

Le dashboard n'a **pas** été modifié. Le fichier `data/processed/deliverytime_clean.csv` conserve les 13 colonnes
d'origine : un simple *Actualiser* suffit, aucune visualisation existante ne devrait casser.

### Renommages / cohérence
1. « Délai Moyen » → **« Durée moyenne de livraison (min) »** : la mesure est une durée totale, pas un retard.
2. « Performance par … » → **« Taux de dépassement > 60 min par … »** (ou « Taux de retard (seuil POC) par … »).
3. Afficher **tous les taux en pourcentage** avec le même format (1 décimale) et un même ordre de tri.
4. Renommer « Taux de retard » en **« Taux de dépassement du seuil POC (60 min) »** partout où le KPI apparaît.

### Note méthodologique (indispensable)
5. Ajouter une zone de texte visible sur la page d'accueil :
   *« Le “retard” est défini comme une durée de livraison supérieure à 60 minutes. Ce seuil est une hypothèse
   expérimentale de POC : le jeu de données ne contient ni SLA ni heure de livraison promise. Le taux de 89,2 % est
   donc un indicateur méthodologique et non une mesure de contre-performance opérationnelle. »*
6. Ajouter un visuel « sensibilité du seuil » (30 / 45 / 60 / 75 / 90 / 120 / 150 min → 95,8 / 94,1 / 89,2 / 82,5 /
   71,9 / 51,2 / 27,9 %) pour rendre l'hypothèse lisible. *(Option : un paramètre « What if » sur le seuil, avec la
   mesure `DIVIDE(CALCULATE(COUNTROWS(...), Delivery_Time > [Seuil]), COUNTROWS(...))`.)*

### Nouvelle page « Analyse prédictive (ML) »
7. Créer une page dédiée contenant :
   - le **tableau de comparaison des modèles** (importer `models/comparaison_modeles_test.csv`) ;
   - une carte indiquant le **modèle retenu** : XGBoost + `scale_pos_weight` (one-hot) ;
   - les **KPI de test** (modèle actuel, sans `Order_Rating`) : ROC-AUC 96,0 % · PR-AUC classe 0 82,4 % · rappel
     retard 89,9 % · rappel à l'heure 82,1 % ;
   - la **matrice de confusion** (581 / 127 / 591 / 5 249) sous forme de matrice ou de visuel 2×2 ;
   - une note de généralisation : *hors Grocery, ROC-AUC 91,4 %* (voir `RAPPORT_ROBUSTESSE.md`) ;
   - le **top 10 des importances** (importer `models/importance_features.csv`), avec la mention
     *« importance pour le modèle — ne démontre pas de causalité »* ;
   - une note sur le **moment de prédiction** (à la commande, avant exécution) et sur les variables exclues pour
     fuite (`Delivery_Time`, `Pickup_Delay`).

### Nouvelles colonnes exploitables (déjà présentes dans le CSV)
8. Slicers / axes utiles désormais disponibles : `Category`, `Time_Slot`, `Order_Hour`, `Is_Weekend`,
   `Distance_KM` (tranches), `Weather`, `Traffic`, `Area`, `Vehicle`, `Agent_Age`.
9. Ajouter un visuel **durée moyenne par tranche de distance** (0-5 / 5-10 / 10-15 / 15-21 km) et un visuel
   **durée moyenne par heure de commande** (pic 19 h-21 h à ~147 min contre ~93 min le matin).
10. Signaler la particularité *Grocery* (26,5 min contre ~130 min ailleurs) par une note ou un filtre dédié : sans
    cette précision, les comparaisons par catégorie sont trompeuses.
11. Utiliser l'indicateur **`Coord_Invalid`** pour exclure les 8 % de lignes sans géolocalisation absolue de toute
    carte, tout en les gardant dans les KPI de durée.
