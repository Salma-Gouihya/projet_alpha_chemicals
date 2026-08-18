"""Exporte les tables auxiliaires consommées par le dashboard Power BI.

Toutes les tables sont écrites dans powerbi/ et sont indépendantes du dataset principal
(data/processed/deliverytime_clean.csv), qui reste inchangé.

Usage : python scripts/export_powerbi.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
OUT = RACINE / 'powerbi'
OUT.mkdir(exist_ok=True)

df = pd.read_csv(RACINE / 'data/processed/deliverytime_clean.csv')
brut = pd.read_csv(RACINE / 'data/raw/deliverytime.csv', index_col=0)


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


# --- 1. Sensibilité au seuil de retard (page « Méthodologie ») ---------------
seuils = list(range(30, 181, 10))
pd.DataFrame({
    'Seuil_minutes': seuils,
    'Taux_retard': [(df['Delivery_Time'] > s).mean() for s in seuils],
    'Taux_retard_hors_Grocery': [
        (df.loc[df['Category'] != 'Grocery', 'Delivery_Time'] > s).mean() for s in seuils
    ],
}).to_csv(OUT / 'sensibilite_seuil.csv', index=False)

# --- 2. Profil par catégorie (page « Méthodologie ») -------------------------
profil = df.groupby('Category').agg(
    Nb_livraisons=('Delivery_Time', 'size'),
    Duree_moyenne=('Delivery_Time', 'mean'),
    Duree_max=('Delivery_Time', 'max'),
    Taux_retard=('Delay', 'mean'),
    Distance_moyenne=('Distance_KM', 'mean'),
).reset_index()
profil['Est_Grocery'] = np.where(profil['Category'] == 'Grocery', 'Grocery', 'Autres catégories')
profil.sort_values('Taux_retard').to_csv(OUT / 'profil_categorie.csv', index=False)

# --- 3. Distance avant / après correction du signe de latitude (page ETL) ----
dist_brute = haversine(
    brut['Store_Latitude'], brut['Store_Longitude'],
    brut['Drop_Latitude'], brut['Drop_Longitude'],
).round(2)
pd.DataFrame({
    'Order_ID': brut['Order_ID'],
    'Distance_KM_Brute': dist_brute,
    'Distance_KM_Corrigee': df['Distance_KM'].values,
    'Coord_Sign_Fixed': df['Coord_Sign_Fixed'].values,
    'Coord_Invalid': df['Coord_Invalid'].values,
}).to_csv(OUT / 'distance_avant_apres.csv', index=False)

# --- 4. Bilan qualité des données (page ETL) --------------------------------
pd.DataFrame([
    ('Lignes en entrée', len(brut), ''),
    ('Lignes en sortie', len(df), 'aucune suppression'),
    ('Doublons détectés', int(brut.duplicated().sum()), ''),
    ('Latitudes magasin de signe inversé corrigées', int(df['Coord_Sign_Fixed'].sum()),
     'distance max 6 884 km -> 20,97 km'),
    ('Lignes à coordonnées nulles signalées', int(df['Coord_Invalid'].sum()),
     'conservées et marquées via Coord_Invalid'),
    ('Distance max avant correction (km)', round(float(dist_brute.max()), 2), ''),
    ('Distance max après correction (km)', round(float(df['Distance_KM'].max()), 2), ''),
    ('Valeurs cappées / winsorisées', 0, 'aucune : cause identifiée et corrigée'),
], columns=['Indicateur', 'Valeur', 'Commentaire']).to_csv(OUT / 'bilan_qualite.csv', index=False)

# --- 5. Comparaison des modèles au format long (page ML) --------------------
comp = pd.read_csv(RACINE / 'models/comparaison_modeles_test.csv')
comp.melt(id_vars='Modèle', var_name='Metrique', value_name='Valeur').to_csv(
    OUT / 'comparaison_modeles_long.csv', index=False)

rob = pd.read_csv(RACINE / 'models/robustesse_grocery.csv')
rob.melt(id_vars=['Modèle', 'Taux_retard_donnees'], var_name='Metrique', value_name='Valeur').to_csv(
    OUT / 'robustesse_long.csv', index=False)

# --- 6. Importance des features au format long (page ML) --------------------
imp = pd.read_csv(RACINE / 'models/importance_features.csv').rename(columns={'Unnamed: 0': 'Feature'})
imp.melt(id_vars='Feature', var_name='Mesure', value_name='Valeur').to_csv(
    OUT / 'importance_long.csv', index=False)

# --- 7. Matrice de confusion du modèle final (page ML) ----------------------
pd.DataFrame([
    ('Réel : à l\'heure', 'Prédit : à l\'heure', 581, 'Vrais négatifs'),
    ('Réel : à l\'heure', 'Prédit : en retard', 127, 'Faux positifs'),
    ('Réel : en retard', 'Prédit : à l\'heure', 591, 'Faux négatifs'),
    ('Réel : en retard', 'Prédit : en retard', 5249, 'Vrais positifs'),
], columns=['Reel', 'Predit', 'Nb_livraisons', 'Type']).to_csv(
    OUT / 'matrice_confusion.csv', index=False)

# --- 8. Métriques du modèle final (page ML) ---------------------------------
meta = json.loads((RACINE / 'models/model_metadata.json').read_text(encoding='utf-8'))
pd.DataFrame(meta['metriques_test'].items(), columns=['Metrique', 'Valeur']).to_csv(
    OUT / 'kpi_modele_final.csv', index=False)

# --- 9. Grille géographique (carte) -----------------------------------------
geo = pd.DataFrame({
    'lat': brut['Drop_Latitude'].abs().round(1),
    'lon': brut['Drop_Longitude'].abs().round(1),
    'Delay': df['Delay'].values,
    'Delivery_Time': df['Delivery_Time'].values,
})
geo = geo[(geo['lat'] > 5) & (geo['lon'] > 60)]  # exclut les coordonnées nulles
geo.groupby(['lat', 'lon']).agg(
    Nb_livraisons=('Delay', 'size'),
    Taux_retard=('Delay', 'mean'),
    Duree_moyenne=('Delivery_Time', 'mean'),
).reset_index().to_csv(OUT / 'carte_zones.csv', index=False)

# --- 10. Risque historique par combinaison (page simulateur) ----------------
combi = df.groupby(['Weather', 'Traffic', 'Category', 'Time_Slot']).agg(
    Nb_livraisons=('Delay', 'size'),
    Taux_retard=('Delay', 'mean'),
    Duree_moyenne=('Delivery_Time', 'mean'),
).reset_index()
combi[combi['Nb_livraisons'] >= 10].to_csv(OUT / 'risque_combinaisons.csv', index=False)

for f in sorted(OUT.glob('*.csv')):
    print(f.name, len(pd.read_csv(f)), 'lignes')
