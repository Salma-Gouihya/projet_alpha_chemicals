# Guide de construction du dashboard Power BI

Document de référence pour reconstruire le dashboard en cohérence avec la V2 du pipeline.
**Aucun fichier `.pbix` n'est modifié par le projet : tout ce qui suit est à appliquer manuellement.**

Principe directeur : le dashboard est le **frontend du projet**, il doit raconter la même histoire que les
notebooks — *des données nettoyées, un seuil assumé comme expérimental, un modèle performant mais dont on connaît
la limite*. Un dashboard qui afficherait « 89 % de retard » sans nuance contredirait tout le travail de rigueur.

---

## 0. Sources de données à importer

| Table | Fichier | Rôle |
|---|---|---|
| `livraisons` | `data/processed/deliverytime_clean.csv` | table de faits principale (43 648 lignes) |
| `seuils` | `powerbi/sensibilite_seuil.csv` | sensibilité au seuil (30 → 180 min) |
| `categories` | `powerbi/profil_categorie.csv` | profil des 16 catégories |
| `distance_fix` | `powerbi/distance_avant_apres.csv` | distance avant / après correction |
| `qualite` | `powerbi/bilan_qualite.csv` | bilan ETL en cartes |
| `modeles` | `powerbi/comparaison_modeles_long.csv` | comparaison des 7 modèles (format long) |
| `robustesse` | `powerbi/robustesse_long.csv` | expériences A → D (format long) |
| `importance` | `powerbi/importance_long.csv` | gain XGBoost + importance par permutation |
| `confusion` | `powerbi/matrice_confusion.csv` | matrice de confusion du modèle final |
| `kpi_modele` | `powerbi/kpi_modele_final.csv` | 11 métriques de test du modèle final |
| `zones` | `powerbi/carte_zones.csv` | agrégat géographique pour la carte |
| `combinaisons` | `powerbi/risque_combinaisons.csv` | risque historique par combinaison (simulateur) |

Ces fichiers sont régénérables par `python scripts/export_powerbi.py`.

Relations : lie `livraisons[Category]` ↔ `categories[Category]` et `livraisons[Order_ID]` ↔
`distance_fix[Order_ID]`. Les autres tables restent **indépendantes** (aucune relation) : elles alimentent leurs
propres visuels.

---

## ⚠️ Le piège de format à ne pas refaire

Ne jamais écrire `... * 100` dans une mesure destinée à être formatée en pourcentage : Power BI multiplie déjà
par 100. C'est ce qui produit les `9550 %`. Règle unique pour tout le dashboard :

```DAX
Taux_Retard = AVERAGE(livraisons[Delay])
```
→ puis **Outils de mesure ▸ Format ▸ Pourcentage ▸ 1 décimale**. Résultat : `89,2 %`.

---

## 1. Mesures DAX à créer (une seule fois, dans une table `_Mesures`)

```DAX
Nb_Livraisons        = COUNTROWS(livraisons)
Taux_Retard          = AVERAGE(livraisons[Delay])                      -- format %
Duree_Moyenne        = AVERAGE(livraisons[Delivery_Time])              -- format nombre, 1 déc.
Duree_Mediane        = MEDIAN(livraisons[Delivery_Time])
Distance_Moyenne     = AVERAGE(livraisons[Distance_KM])                -- format nombre, 2 déc. (≈ 9,73)
Nb_A_Lheure          = CALCULATE([Nb_Livraisons], livraisons[Delay] = 0)

Taux_Retard_Hors_Grocery =
    CALCULATE([Taux_Retard], livraisons[Category] <> "Grocery")

Ecart_Grocery = [Taux_Retard_Hors_Grocery] - [Taux_Retard]

-- Paramètre what-if : Modélisation ▸ Nouveau paramètre ▸ Plage numérique
-- Nom : SeuilRetard, de 30 à 180, pas de 10, valeur par défaut 60
Taux_Retard_Dynamique =
VAR s = SELECTEDVALUE(SeuilRetard[SeuilRetard], 60)
RETURN DIVIDE(
    CALCULATE([Nb_Livraisons], livraisons[Delivery_Time] > s),
    [Nb_Livraisons]
)

Nb_Corrections_Signe = SUM(livraisons[Coord_Sign_Fixed])               -- 156
Nb_Coord_Invalides   = SUM(livraisons[Coord_Invalid])                  -- 3 495
Distance_Max_Brute   = MAX(distance_fix[Distance_KM_Brute])            -- 6 884,73
Distance_Max_Corr    = MAX(livraisons[Distance_KM])                    -- 20,97
```

---

## Page 1 — Vue d'ensemble

**Titre** : « Analyse des retards de livraison — vue d'ensemble »
**Sous-titre** (zone de texte, petite police grise) : *Dataset proxy Amazon Delivery, 43 648 livraisons,
févr.–avr. 2022. Seuil de retard : 60 min — hypothèse expérimentale (POC), aucun SLA disponible.*

**Bandeau de 5 cartes**

| Carte | Mesure | Valeur attendue | Format |
|---|---|---|---|
| Livraisons analysées | `Nb_Livraisons` | 43 648 | nombre entier, séparateur de milliers |
| Durée moyenne | `Duree_Moyenne` | 124,9 min | 1 décimale + « min » dans le titre |
| Durée médiane | `Duree_Mediane` | 125 min | à côté de la moyenne : montre que la distribution est bimodale |
| Distance moyenne | `Distance_Moyenne` | 9,73 km | 2 décimales, « km » dans le titre |
| Taux de retard | `Taux_Retard` | 89,2 % | **pourcentage**, sous-titre « seuil expérimental 60 min » |

> Ne renomme plus « Délai moyen » : c'est une **durée** de livraison, pas un retard. C'est exactement le type de
> détail qu'un jury relève.

**Visuels**
1. **Barres horizontales — taux de retard par catégorie**, les **16** catégories affichées, triées par valeur
   croissante. *Grocery* (0 %) doit être visible en premier, dans une couleur distincte. C'est le visuel le plus
   important du dashboard : 1 barre à 0 face à 15 barres à ~95 %.
2. **Courbe + colonnes — activité horaire** : colonnes = `Nb_Livraisons` par `Order_Hour`, courbe sur axe
   secondaire = `Taux_Retard`. **Force le minimum de l'axe secondaire à 0** (sinon la variation est visuellement
   exagérée).
3. **Barres groupées — taux de retard par `Weather` et par `Traffic`** (deux petits visuels côte à côte).
4. **Donut — répartition par `Time_Slot`** en **nombre de commandes** (Soir 23 231, Après-midi 10 291, Matin
   5 724, Midi 4 402), étiquettes « valeur + pourcentage du total ».

**Slicers** (barre latérale) : `Weather`, `Traffic`, `Area`, `Vehicle`, `Time_Slot`, `Category`, `Order_Date`.
Applique-les à **toutes** les pages descriptives via *Synchroniser les segments*.

---

## Page 2 — Le seuil de 60 minutes : analyse de sensibilité

C'est la page qui prouve que tu **critiques** tes propres chiffres. Elle vaut beaucoup de points.

1. **Curseur du paramètre `SeuilRetard`** (segment) + une grande carte `Taux_Retard_Dynamique`.
   Effet de démonstration : à 60 min → 89,2 % ; à 150 min → 27,9 %. Le jury voit en direct que le chiffre est un
   choix méthodologique.
2. **Courbe de sensibilité** depuis la table `seuils` : `Taux_retard` en fonction de `Seuil_minutes`, avec la
   deuxième série `Taux_retard_hors_Grocery`. Ajoute une ligne de référence verticale à 60 min.
3. **Histogramme de `Delivery_Time`** (bins de 10 min) avec ligne de référence à 60 min : on voit la distribution
   bimodale (le paquet Grocery à gauche, le reste à droite).
4. **Zone de texte** :
   > Le dataset ne contient ni SLA ni heure de livraison promise. Le seuil de 60 min est une hypothèse de POC :
   > le taux de retard de 89,2 % en découle directement et ne mesure **pas** une sous-performance opérationnelle
   > réelle.

---

## Page 3 — L'artefact *Grocery* (robustesse du modèle)

1. **Deux cartes côte à côte** : `Taux_Retard` (89,2 %) et `Taux_Retard_Hors_Grocery` (95,0 %).
2. **Nuage de points** depuis `categories` : X = `Duree_moyenne`, Y = `Taux_retard`, taille = `Nb_livraisons`,
   légende = `Est_Grocery`. *Grocery* se détache complètement en bas à gauche ; les 15 autres forment un amas.
3. **Table** depuis `categories` : Catégorie / Nb livraisons / Durée moyenne / **Durée max** / Taux de retard.
   La colonne `Duree_max` est la preuve : **Grocery = 54 min**, toutes les autres = 270 min.
4. **Barres groupées** depuis `robustesse` : ROC-AUC et PR-AUC classe 0 pour les expériences A, B, C, D.
   Message visuel : 96 % (complet) → 91 % (hors Grocery) → 67 % (sans `Category`).
5. **Zone de texte** :
   > `Category` n'est pas une variable riche : c'est un **détecteur de Grocery**. La remplacer par un simple
   > booléen Grocery/non-Grocery donne le même résultat (ROC-AUC 96,0 %). Hors Grocery, le modèle conserve un
   > pouvoir prédictif réel (ROC-AUC 91,4 %) mais bien plus modeste : les métriques globales **surestiment** la
   > généralisation.

---

## Page 4 — Qualité des données (le travail ETL rendu visible)

1. **Cartes** depuis `qualite` / les mesures : 43 648 lignes conservées · **0** doublon · **156** latitudes
   corrigées · **3 495** lignes à coordonnées nulles signalées · **0** valeur cappée.
2. **Avant / après** depuis `distance_fix` : deux histogrammes de `Distance_KM_Brute` et `Distance_KM_Corrigee`,
   ou deux cartes `Distance_Max_Brute` (6 884,73 km) vs `Distance_Max_Corr` (20,97 km). L'écart est spectaculaire
   et se raconte en une phrase.
3. **Table filtrée** `Coord_Sign_Fixed = 1` : quelques lignes avec distance brute vs corrigée — la preuve du
   diagnostic (latitude magasin négative alors que la livraison est positive).
4. **Carte géographique** depuis `zones` : bulles positionnées par `lat`/`lon`, taille = `Nb_livraisons`,
   couleur = `Taux_retard`. Visuellement fort et lisible pour un jury non technique.
5. **Zone de texte** : *Les 156 distances aberrantes (jusqu'à 6 884 km) venaient toutes d'une erreur de signe de
   latitude. La cause ayant été identifiée, les valeurs ont été **corrigées** — aucun capping, aucune suppression.*

---

## Page 5 — Modélisation et résultats ML

1. **Barres groupées** depuis `modeles` (filtre `Metrique` ∈ Accuracy, F1_macro, ROC_AUC, PR_AUC_classe0) pour les
   7 modèles. Message clé : la **baseline naïve** a 89,2 % d'accuracy mais un F1 macro de 47 % et un ROC-AUC de
   50 % → l'accuracy seule est trompeuse.
2. **Cartes du modèle retenu** : XGBoost + `scale_pos_weight` (one-hot), 12 features — ROC-AUC 96,0 %,
   rappel « en retard » 89,9 %, rappel « à l'heure » 82,1 %, PR-AUC classe 0 82,4 %.
3. **Matrice de confusion** depuis `confusion` : matrice `Reel` × `Predit`, valeurs = `Nb_livraisons`, mise en
   forme conditionnelle. (581 / 127 / 591 / 5 249)
4. **Barres horizontales — importance des features** depuis `importance`, les deux mesures côte à côte (gain
   XGBoost % et perte de ROC-AUC si permutée). À afficher avec la mention obligatoire :
   *« importance pour le modèle — ne démontre pas de causalité »*.
5. **Zone de texte — variables exclues pour fuite de données** :
   > `Delivery_Time` (définit la cible), `Pickup_Delay` (connu après le retrait), `Order_Rating` (disponibilité au
   > moment de la prédiction invérifiable → écartée par précaution, coût mesuré : −0,4 pt de ROC-AUC).
   > Moment de prédiction : **à la commande, avant l'exécution de la livraison**.

---

## Page 6 (optionnelle) — Simulateur de risque

Sur la table `combinaisons` : quatre slicers (`Weather`, `Traffic`, `Category`, `Time_Slot`) et une grande carte
affichant `Taux_retard` + `Nb_livraisons` de la combinaison sélectionnée.

**À annoncer honnêtement** : ce n'est pas le modèle XGBoost (Power BI ne l'exécute pas), c'est le **taux historique
observé** pour cette combinaison. Les combinaisons de moins de 10 livraisons sont exclues du fichier pour éviter
d'afficher un taux calculé sur 2 lignes. Si tu veux le vrai modèle, la voie propre est une API Python
(`final_model_pipeline.pkl` derrière FastAPI) — à mentionner en perspective, pas à implémenter pour la soutenance.

---

## Colonnes supplémentaires utiles (facultatif)

Elles n'existent pas encore ; si tu les veux, elles s'ajoutent en **colonne calculée Power BI**, sans retoucher
l'ETL :

```DAX
Est_Grocery      = IF(livraisons[Category] = "Grocery", "Grocery", "Autres catégories")
Tranche_Distance = SWITCH(TRUE(),
                       livraisons[Distance_KM] < 5,  "0-5 km",
                       livraisons[Distance_KM] < 10, "5-10 km",
                       livraisons[Distance_KM] < 15, "10-15 km", "15 km et +")
Tranche_Age      = SWITCH(TRUE(),
                       livraisons[Agent_Age] < 25, "< 25 ans",
                       livraisons[Agent_Age] < 32, "25-31 ans",
                       livraisons[Agent_Age] < 38, "32-37 ans", "38 ans et +")
Statut           = IF(livraisons[Delay] = 1, "En retard (> 60 min)", "Dans les délais")
```

`Tranche_Age` est intéressante à croiser avec le taux de retard : hors Grocery, `Agent_Age` est la variable la plus
importante du modèle (23,3 pts de ROC-AUC).

---

## Cohérence de vocabulaire (à appliquer partout)

| À éviter | À utiliser |
|---|---|
| Délai moyen | Durée moyenne de livraison |
| Performance par zone | Taux de retard par zone |
| 89,19 (nombre nu) | 89,2 % *(seuil expérimental 60 min)* |
| « Le modèle prédit à 96 % » | « ROC-AUC 96,0 % sur le dataset complet, 91,4 % hors Grocery » |
| « La météo cause les retards » | « La météo est la 2ᵉ variable la plus utilisée par le modèle » |

---

## Ce qu'il ne faut pas faire

- Afficher le taux de retard sans rappeler le seuil expérimental, **sur aucun visuel**.
- Présenter l'accuracy comme métrique principale (la baseline naïve la bat).
- Laisser un visuel « taux de retard par catégorie » qui masque *Grocery*.
- Écrire que le modèle « prédit les retards à 96 % » : c'est un ROC-AUC, pas un taux de bonnes réponses, et il
  tombe à 91 % hors Grocery.
