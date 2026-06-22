# pricing_module.py
import os
import joblib
import numpy as np

from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler


CHEMIN_MODELE_PRIX = "models/price_predictor.pkl"


def generer_donnees_entrainement(n=2000):
    np.random.seed(42)

    popularite = np.random.uniform(0.3, 1.0, n)
    classement_dom = np.random.randint(1, 21, n)
    classement_ext = np.random.randint(1, 21, n)
    jour_semaine = np.random.randint(0, 7, n)
    meteo_coef = np.random.uniform(0.6, 1.1, n)
    tribune_niveau = np.random.randint(1, 5, n)

    weekend = np.where(jour_semaine >= 5, 1.15, 1.00)

    multiplicateur = (
        1
        + popularite * 0.45
        + ((21 - classement_dom) / 100)
        + ((21 - classement_ext) / 130)
        + ((tribune_niveau - 1) * 0.08)
    )

    multiplicateur = multiplicateur * weekend * meteo_coef
    multiplicateur = multiplicateur + np.random.normal(0, 0.05, n)

    X = np.column_stack([
        popularite,
        classement_dom,
        classement_ext,
        jour_semaine,
        meteo_coef,
        tribune_niveau
    ])

    y = multiplicateur

    return X, y


def entrainer_modele_prix():
    X, y = generer_donnees_entrainement()

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    modele = Ridge(alpha=1.0)
    modele.fit(X_scaled, y)

    score = modele.score(X_scaled, y)

    os.makedirs("models", exist_ok=True)

    joblib.dump(
        {
            "modele": modele,
            "scaler": scaler
        },
        CHEMIN_MODELE_PRIX
    )

    return score


def predire_multiplicateur_prix(
    popularite,
    classement_dom,
    classement_ext,
    jour_semaine,
    meteo_coef,
    tribune_niveau
):
    if not os.path.exists(CHEMIN_MODELE_PRIX):
        entrainer_modele_prix()

    data = joblib.load(CHEMIN_MODELE_PRIX)

    modele = data["modele"]
    scaler = data["scaler"]

    X = np.array([[
        popularite,
        classement_dom,
        classement_ext,
        jour_semaine,
        meteo_coef,
        tribune_niveau
    ]])

    X_scaled = scaler.transform(X)
    multiplicateur = modele.predict(X_scaled)[0]

    multiplicateur = max(0.70, min(1.80, multiplicateur))

    return float(multiplicateur)


def ajuster_prix_categories(
    prix_base_dict,
    popularite,
    meteo_coef,
    jour_semaine,
    classement_dom=5,
    classement_ext=8
):
    tribunes = {
        "Abonne": 2,
        "Occasionnel": 1,
        "VIP": 4,
        "Groupe": 1
    }

    prix_dynamiques = {}

    for categorie, niveau in tribunes.items():
        prix_original = prix_base_dict[categorie]["prix"]

        multiplicateur = predire_multiplicateur_prix(
            popularite=popularite,
            classement_dom=classement_dom,
            classement_ext=classement_ext,
            jour_semaine=jour_semaine,
            meteo_coef=meteo_coef,
            tribune_niveau=niveau
        )

        prix_optimise = int(round(prix_original * multiplicateur, -2))

        prix_dynamiques[categorie] = {
            "prix_original": prix_original,
            "prix_optimise": prix_optimise,
            "multiplicateur": round(multiplicateur, 2),
            "variation": round(((prix_optimise - prix_original) / prix_original) * 100, 2)
        }

    return prix_dynamiques