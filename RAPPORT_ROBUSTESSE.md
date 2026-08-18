# Rapport de robustesse — dépendance à *Grocery* et décision sur `Order_Rating`

Suite de `RAPPORT_AMELIORATIONS.md`. Aucune reconstruction du projet : le pipeline audité précédemment est
conservé, seules deux décisions sont tranchées ici. Aucun fichier Power BI / `.pbix` n'a été touché.

Toutes les valeurs proviennent de l'exécution de `notebooks/03_ML.ipynb` (section 12bis) et sont exportées dans
`models/robustesse_grocery.csv`, `models/comparaison_modeles_test.csv` et `models/importance_features.csv`.

---

## 1. État du projet avant cette analyse

- Modèle final : `XGBoost + scale_pos_weight` (one-hot), sérialisé en `Pipeline` complet.
- 13 features, dont `Order_Rating`, conservée « avec réserve ».
- Test : accuracy 90,27 % · ROC-AUC 96,40 % · PR-AUC classe 0 83,13 % · rappel 91,2 % (retard) / 82,6 % (à l'heure).
- Deux réserves explicitement laissées ouvertes : la dominance de `Category` et l'ambiguïté de `Order_Rating`.

---

## 2. Méthodologie de l'expérience de robustesse

Même méthodologie que le pipeline principal, sans aucune adaptation favorable : mêmes features hors fuite, one-hot
dans un `ColumnTransformer` + `Pipeline`, `XGBClassifier(n_estimators=300, learning_rate=0.1, max_depth=6)` avec
`scale_pos_weight` recalculé sur *chaque* jeu d'entraînement, `random_state=42`, cible inchangée
(`Delivery_Time > 60`).

Chaque expérience a **son propre découpage stratifié 70/15/15 et son propre jeu de test** : le jeu de test du
dataset complet n'est jamais réutilisé pour le sous-ensemble hors *Grocery*.

| Expérience | Données | Features |
|---|---|---|
| A | dataset complet (43 648) | toutes, `Category` incluse — c'est le modèle final |
| B | hors *Grocery* (40 960) | toutes, `Category` incluse |
| B2 | hors *Grocery* (40 960) | sans `Category` |
| C | dataset complet | sans `Category` (ablation de la section 7, réévaluée sur le test) |
| D | dataset complet | `Category` remplacée par un booléen *Grocery / non-Grocery* |

### Point de départ : pourquoi `Category` domine

| Catégorie | n | Durée moyenne | Durée **max** | Taux de dépassement 60 min |
|---|---|---|---|---|
| **Grocery** | 2 688 | **26,5 min** | **54 min** | **0,00 %** |
| Jewelry … Sports (15 autres) | 2 661 – 2 843 chacune | 129 – 133 min | 270 min | 94,3 % – 95,5 % |

*Grocery* est la **seule** catégorie qui ne franchit jamais le seuil, et les 15 autres sont **statistiquement
indiscernables entre elles**. `Category` n'est donc pas une variable riche : c'est un détecteur de *Grocery*.

---

## 3 à 6. Résultats et tableau de comparaison

Chaque ligne est évaluée **sur son propre jeu de test**. Valeurs en %.

| Expérience | Taux de retard | Accuracy | Préc. 0 | Rappel 0 | F1 0 | Rappel 1 | F1 macro | ROC-AUC | PR-AUC 0 |
|---|---|---|---|---|---|---|---|---|---|
| **A. Complet, avec `Category`** (modèle final) | 89,19 | 89,03 | 49,57 | 82,06 | 61,81 | 89,88 | 77,70 | **95,99** | **82,40** |
| **B. Hors *Grocery*, avec `Category`** | 95,04 | 83,58 | 20,96 | 83,28 | 33,49 | 83,59 | 62,06 | 91,36 | 27,47 |
| B2. Hors *Grocery*, sans `Category` | 95,04 | 82,99 | 20,68 | 85,57 | 33,31 | 82,86 | 61,78 | 91,19 | 26,99 |
| **C. Complet, sans `Category`** | 89,19 | 75,03 | 20,94 | 47,18 | 29,01 | 78,41 | 56,93 | **66,58** | **22,07** |
| D. Complet, `Category` → booléen *Grocery* | 89,19 | 88,90 | 49,21 | 83,33 | 61,88 | 89,57 | 77,69 | 96,01 | 82,31 |

Matrices de confusion (test) — `[TN, FP, FN, TP]` :

| Expérience | TN | FP | FN | TP |
|---|---|---|---|---|
| A | 581 | 127 | 591 | 5 249 |
| B | 254 | 51 | 958 | 4 881 |
| B2 | 261 | 44 | 1 001 | 4 838 |
| C | 334 | 374 | 1 261 | 4 579 |
| D | 590 | 118 | 609 | 5 231 |

Importance par permutation (perte de ROC-AUC en points, validation) :

| Dataset complet | pts | | Hors *Grocery*  | pts |
|---|---|---|---|---|
| `Category` | **30,9** | | `Agent_Age` | **23,3** |
| `Agent_Age` | 9,5 | | `Weather` | 9,5 |
| `Weather` | 4,4 | | `Distance_KM` | 6,5 |
| `Traffic` | 3,2 | | `Traffic` | 6,3 |
| `Distance_KM` | 2,9 | | `Area` / `Vehicle` | 1,6 / 1,5 |
| … | | | **`Category`** | **−0,1** |

---

## 7. Interprétation de la dépendance à *Grocery*

- **Dépendance forte sur les métriques globales.** Hors *Grocery* : ROC-AUC 96,0 % → **91,4 %**, PR-AUC classe 0
  82,4 % → **27,5 %**, précision classe 0 49,6 % → **21,0 %**. Une partie de cette chute est mécanique : hors
  *Grocery*, la classe minoritaire ne pèse plus que 4,96 % au lieu de 10,81 % — le sous-ensemble est à la fois plus
  difficile et plus déséquilibré.
- **`Category` ≈ « est-ce du Grocery ? »** : l'expérience D (16 modalités remplacées par un booléen) donne des
  résultats identiques à A (ROC-AUC 96,01 % vs 95,99 %). Et hors *Grocery*, `Category` a une importance par
  permutation **nulle voire négative** (−0,1 pt), et B2 (sans `Category`) fait aussi bien que B. Les 15 autres
  catégories n'apportent donc **aucune** information.
- **Oui, le modèle conserve un pouvoir prédictif réel sans *Grocery***, mais nettement plus modeste : ROC-AUC
  91,4 % ; PR-AUC classe 0 de 27,5 % contre 4,96 % attendus au hasard, soit un **gain d'environ 5,5×**. Concrètement
  il détecte 83 % des livraisons tenues dans le délai, mais avec seulement 21 % de précision : c'est un outil de
  **hiérarchisation / alerte**, pas une décision automatisable.
- **Retirer *Grocery* est bien moins destructeur que retirer `Category`.** Hors *Grocery* : ROC-AUC 91,4 %. Sans
  `Category` sur le dataset complet : **66,6 %** seulement. La différence s'explique : dans le second cas, 2 688
  commandes *Grocery* restent présentes mais deviennent inexplicables et bruitent tout le modèle. C'est donc bien
  l'identification de *Grocery* — pas la variable `Category` en tant que telle — qui porte la performance.
- **Le signal résiduel est plausible.** Hors *Grocery*, les moteurs du modèle deviennent `Agent_Age` (23,3 pts),
  `Weather` (9,5), `Distance_KM` (6,5) et `Traffic` (6,3) : des variables opérationnelles cohérentes, pas des
  artefacts. Le modèle ne se réduit donc pas à l'astuce *Grocery*.

## 8. Généralisation

Les métriques du dataset complet **surestiment** la performance attendue sur des données opérationnelles réelles,
qui ne contiendront probablement pas un segment aussi parfaitement séparable (une catégorie dont **aucune**
livraison ne dépasse le seuil). L'ordre de grandeur honnête à annoncer devant un jury ou au métier est celui de
l'expérience B : **ROC-AUC ≈ 91 %, PR-AUC classe 0 ≈ 27 %**, et non 96 % / 82 %.

Deux réserves supplémentaires jouent dans le même sens : le seuil de 60 minutes est arbitraire (POC), et le dataset
est un proxy e-commerce indien de février-avril 2022, sans aucune contrainte propre au transport chimique.

---

## 9. Enquête sur `Order_Rating`

**Sources inspectées** : `data/raw/deliverytime.csv` (aucun dictionnaire de données, aucun README source ni licence
dans le dépôt), les trois notebooks, les versions d'origine dans `notebooks/legacy/`, le `README.md` initial (vide)
et le rapport d'audit précédent. **Aucune documentation du sens de la colonne n'existe dans le projet.**

**Évidence empirique mesurée**

| Observation | Valeur | Ce que cela suggère |
|---|---|---|
| Plage et granularité | 2,5 → 5,0, pas de 0,1, 26 valeurs distinctes, 0 manquante | Une **moyenne cumulée**, pas une note unitaire (une note client par commande serait entière de 1 à 5) → plutôt un attribut du **livreur** |
| Moyenne par catégorie de produit | 4,63 ± 0,01 pour **les 16 catégories** | Indépendante de la commande → plutôt un attribut du livreur |
| Corrélation avec `Agent_Age` | −0,12 | Cohérent avec un attribut du livreur |
| Corrélation avec `Delivery_Time` | **−0,31** (taux de retard 88,1 % à 5,0 contre 93,8 % à 2,5) | **Ambigu** : compatible avec « un bon livreur livre vite » *comme* avec « une livraison lente est mal notée » |
| Identifiant de livreur dans le dataset | **absent** | La vérification décisive (note constante par livreur) est **impossible** |

**Tableau de décision**

| Champ | Contenu |
|---|---|
| Colonne | `Order_Rating` |
| Signification | Note continue 2,5–5,0 ; faisceau d'indices en faveur d'une **note moyenne du livreur** (`Agent_Rating` dans les jeux de données de livraison comparables), mais **rien ne le documente dans ce projet** |
| Disponible quand | Inconnu — avant l'affectation si c'est la note du livreur ; après la livraison si c'est la note client |
| Disponible avant la prédiction ? | **Incertain** |
| Risque de fuite | Modéré mais **non écartable** : corrélation −0,31 avec la variable qui définit la cible |
| **Décision** | **Retirée du modèle final** |
| Justification | Application de la règle : une variable dont la disponibilité au moment de la prédiction ne peut pas être **vérifiée** est écartée. Le nom `Order_Rating` (note de la *commande*) pointe même plutôt vers une note client post-livraison. Le coût mesuré est faible (−0,4 pt de ROC-AUC) et ne justifie pas de conserver une variable indéfendable. |

## 10. Décision finale sur `Order_Rating` : retirée

Impact mesuré, dataset complet, jeu de test :

| | Accuracy | Rappel 0 | Rappel 1 | F1 macro | ROC-AUC | PR-AUC 0 |
|---|---|---|---|---|---|---|
| Avec `Order_Rating` (ancien modèle final) | 90,27 | 82,63 | 91,20 | 79,55 | 96,40 | 83,13 |
| **Sans `Order_Rating` (nouveau modèle final)** | 89,03 | 82,06 | 89,88 | 77,70 | 95,99 | 82,40 |
| Écart | −1,24 | −0,57 | −1,32 | −1,85 | **−0,41** | −0,73 |

Le coût est réel mais marginal, et la variable reste réintégrable si le métier lève l'ambiguïté (l'ablation
« Avec `Order_Rating` » est conservée dans la section 7 du notebook pour documenter le gain).

---

## 11. Recommandation sur le modèle final

**Option retenue : B — le modèle final est réentraîné sans `Order_Rating`, sans autre changement.**

| Critère | Verdict |
|---|---|
| Absence de fuite | `Delivery_Time`, `Pickup_Delay` et désormais `Order_Rating` exclues |
| Features disponibles à la prédiction | Oui — toutes connues à la commande / affectation |
| Robustesse | Mesurée et documentée : dépendance forte à *Grocery*, mais signal résiduel réel et plausible |
| Généralisation | Annoncée honnêtement à ROC-AUC ≈ 91 % hors *Grocery* |
| Performance sur le test | ROC-AUC 95,99 %, seul candidat avec un rappel ≥ 80 % sur les deux classes |
| Défendabilité | Meilleure qu'avant : plus aucune variable au statut incertain |

**`Category` et *Grocery* sont conservés.** *Grocery* est une catégorie de produits parfaitement légitime, qui
existerait dans de vraies données ; la retirer reviendrait à jeter de l'information réelle et à masquer un
comportement observé. Sa forte influence et la limite de généralisation associée sont documentées (section 12bis du
notebook, limites 3 et 4, README).

## 12. Métriques finales du modèle recommandé

`XGBoost + scale_pos_weight` (one-hot), 12 features, seuil 0,5 — jeu de test de 6 548 livraisons utilisé une seule
fois :

| Métrique | Classe 0 (« à l'heure ») | Classe 1 (« en retard ») | Global |
|---|---|---|---|
| Precision | 49,57 % | 97,64 % | — |
| Recall | 82,06 % | 89,88 % | — |
| F1 | 61,81 % | 93,60 % | F1 macro 77,70 % |
| PR-AUC | 82,40 % | 99,49 % | — |
| Accuracy | — | — | 89,03 % |
| ROC-AUC | — | — | 95,99 % |

Matrice de confusion : TN 581 · FP 127 · FN 591 · TP 5 249.
Référence de généralisation (hors *Grocery*, modèle réentraîné, test dédié) : ROC-AUC 91,36 %, PR-AUC classe 0
27,47 %.

## 13. Fichiers modifiés

| Fichier | Modification |
|---|---|
| `notebooks/03_ML.ipynb` | `Order_Rating` déplacée dans les variables exclues + encadré de décision (section 2) ; ablation « Avec `Order_Rating` » (section 7) ; **nouvelle section 12bis « Analyse de robustesse et de généralisation »** ; chiffres de justification et d'importance actualisés ; limites 3, 4 et 6 et perspectives mises à jour ; exemple d'inférence sans `Order_Rating` |
| `models/final_model_pipeline.pkl`, `models/model.pkl`, `models/model_metadata.json` | Réentraînés / régénérés sans `Order_Rating` (12 features) |
| `models/comparaison_modeles_*.csv`, `models/importance_features.csv` | Régénérés |
| `models/robustesse_grocery.csv` | **Nouveau** — résultats des expériences A à D |
| `README.md` | Métriques finales actualisées, avertissement de généralisation, exclusion de `Order_Rating`, exemple d'inférence |
| `RAPPORT_ROBUSTESSE.md` | **Nouveau** — ce document |

Inchangés : `01_EDA.ipynb`, `02_ETL.ipynb`, le dataset traité (`Order_Rating` y reste disponible pour Power BI et
pour une réintégration éventuelle), les encodeurs, les données brutes, et bien sûr le dashboard Power BI.

**Cohérence des artefacts vérifiée dans le notebook** (assertion exécutée) : le pipeline rechargé depuis le disque
reproduit exactement les prédictions du modèle déclaré final, `model_metadata.json` liste les 12 features dans
l'ordre d'entraînement, et l'exemple d'inférence tourne avec ces seules 12 colonnes.

## 14. Limites finales

1. Seuil de 60 minutes **expérimental** (aucun SLA dans le dataset) ; le taux de retard de 89,19 % en découle
   directement.
2. **Performance très dépendante de `Category`, en réalité de *Grocery*** : hors *Grocery*, ROC-AUC 91,4 % et
   PR-AUC classe 0 27,5 %.
3. Les métriques globales **surestiment** la généralisation à des données opérationnelles réelles.
4. Précision faible sur la classe minoritaire (49,6 % sur le dataset complet, 21,0 % hors *Grocery*) : usage
   d'alerte, pas de décision automatique.
5. `Order_Rating` écartée faute de pouvoir vérifier sa disponibilité — réintégrable si le métier tranche.
6. `Weather` / `Traffic` sont des relevés, pas des prévisions.
7. Dataset proxy e-commerce, un seul trimestre, pas de validation temporelle, 8 % de coordonnées absolues perdues.
8. L'importance des features n'est **pas** une preuve de causalité.

## 15. Points à mentionner pendant la soutenance

- **Annoncer les deux chiffres** : ROC-AUC 96,0 % sur le dataset complet **et** 91,4 % hors *Grocery*. Présenter
  seulement le premier serait critiquable ; présenter les deux montre la maîtrise de la limite.
- **Anticiper la question « pourquoi `Category` pèse 74 % du gain ? »** : réponse en une phrase — ce n'est pas
  `Category`, c'est *Grocery* (max 54 min, 0 % de dépassement), et l'expérience D le prouve puisqu'un simple booléen
  donne le même résultat.
- **Assumer le retrait de `Order_Rating`** : c'est un choix de rigueur méthodologique, chiffré (−0,4 pt de ROC-AUC),
  pas une perte subie. Montrer le tableau de décision.
- **Ne jamais présenter l'accuracy seule** : la baseline naïve atteint 89,19 %, et l'ancien `model.pkl` du projet
  faisait moins bien qu'elle tout en ayant 0 % de rappel sur la classe « à l'heure ».
- **Distinguer importance et causalité**, notamment pour `Agent_Age` : le modèle l'utilise, cela ne prouve pas que
  l'âge cause les retards (probable variable indirecte : expérience, type de tournée…).
- **Positionner l'usage** : outil d'alerte et de priorisation des commandes à risque, pas de décision automatisée —
  la précision sur la classe minoritaire ne le permet pas.
- **Rappeler le périmètre** : POC sur données proxy ; la prochaine étape est la validation sur des données réelles
  Alpha Chemicals avec un SLA réel.
