# ml_module.py
import os
import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score


CHEMIN_DATASET = "data/results.csv"
CHEMIN_MODELE = "models/match_predictor.pkl"


def prediction_fallback(equipe_domicile, equipe_exterieur):
    return {
        "equipe_domicile": equipe_domicile,
        "equipe_exterieur": equipe_exterieur,
        "victoire_domicile": 0.45,
        "nul": 0.25,
        "victoire_exterieur": 0.30,
        "popularite": 65.0,
        "message": "Prediction par defaut, modele non disponible ou equipe inconnue."
    }


def charger_et_normaliser_donnees():
    if not os.path.exists(CHEMIN_DATASET):
        return None

    df = pd.read_csv(CHEMIN_DATASET)

    colonnes_obligatoires = ["home_team", "away_team", "home_score", "away_score"]
    for col in colonnes_obligatoires:
        if col not in df.columns:
            return None

    df = df.dropna(subset=colonnes_obligatoires)

    df["home_score"] = pd.to_numeric(df["home_score"], errors="coerce")
    df["away_score"] = pd.to_numeric(df["away_score"], errors="coerce")
    df = df.dropna(subset=["home_score", "away_score"])

    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.sort_values("date")
        df["jour_semaine"] = df["date"].dt.weekday.fillna(0)
    else:
        df["jour_semaine"] = 0

    def resultat(row):
        if row["home_score"] > row["away_score"]:
            return 2
        elif row["home_score"] == row["away_score"]:
            return 1
        return 0

    df["resultat"] = df.apply(resultat, axis=1)

    encoder = LabelEncoder()
    equipes = pd.concat([df["home_team"], df["away_team"]]).astype(str).unique()
    encoder.fit(equipes)

    df["home_team_enc"] = encoder.transform(df["home_team"].astype(str))
    df["away_team_enc"] = encoder.transform(df["away_team"].astype(str))

    df["home_form"] = df.groupby("home_team")["resultat"].transform(
        lambda x: (x == 2).rolling(5, min_periods=1).mean()
    )

    df["away_form"] = df.groupby("away_team")["resultat"].transform(
        lambda x: (x == 0).rolling(5, min_periods=1).mean()
    )

    df["goal_diff_home"] = df["home_score"] - df["away_score"]
    df["goal_diff_away"] = df["away_score"] - df["home_score"]

    df["avg_goal_diff_home"] = df.groupby("home_team")["goal_diff_home"].transform(
        lambda x: x.rolling(5, min_periods=1).mean()
    )

    df["avg_goal_diff_away"] = df.groupby("away_team")["goal_diff_away"].transform(
        lambda x: x.rolling(5, min_periods=1).mean()
    )

    df = df.fillna(0)

    return df, encoder


def entrainer_modele():
    resultat = charger_et_normaliser_donnees()

    if resultat is None:
        return None

    df, encoder = resultat

    features = [
        "home_team_enc",
        "away_team_enc",
        "home_form",
        "away_form",
        "avg_goal_diff_home",
        "avg_goal_diff_away",
        "jour_semaine"
    ]

    X = df[features]
    y = df["resultat"]

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y
    )

    modele = RandomForestClassifier(
        n_estimators=150,
        random_state=42,
        max_depth=15,
        class_weight="balanced"
    )

    modele.fit(X_train, y_train)

    predictions = modele.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)

    os.makedirs("models", exist_ok=True)

    joblib.dump(
        {
            "modele": modele,
            "scaler": scaler,
            "encoder": encoder,
            "features": features
        },
        CHEMIN_MODELE
    )

    return accuracy


def calculer_popularite(probabilites):
    valeurs = list(probabilites.values())
    ecart = max(valeurs) - min(valeurs)
    popularite = 1 - ecart
    popularite = max(0.3, min(1.0, popularite))
    return round(popularite * 100, 2)


def predire_match(equipe_domicile, equipe_exterieur):
    if not os.path.exists(CHEMIN_MODELE):
        precision = entrainer_modele()
        if precision is None:
            return prediction_fallback(equipe_domicile, equipe_exterieur)

    try:
        data = joblib.load(CHEMIN_MODELE)

        modele = data["modele"]
        scaler = data["scaler"]
        encoder = data["encoder"]

        home_enc = encoder.transform([equipe_domicile])[0]
        away_enc = encoder.transform([equipe_exterieur])[0]

        X_nouveau = np.array([[
            home_enc,
            away_enc,
            0.50,
            0.50,
            0.0,
            0.0,
            5
        ]])

        X_scaled = scaler.transform(X_nouveau)

        proba = modele.predict_proba(X_scaled)[0]
        classes = modele.classes_

        probabilites = {
            0: 0.0,
            1: 0.0,
            2: 0.0
        }

        for classe, valeur in zip(classes, proba):
            probabilites[int(classe)] = float(valeur)

        resultat = {
            "equipe_domicile": equipe_domicile,
            "equipe_exterieur": equipe_exterieur,
            "victoire_domicile": probabilites[2],
            "nul": probabilites[1],
            "victoire_exterieur": probabilites[0],
            "popularite": calculer_popularite(probabilites)
        }

        return resultat

    except Exception:
        return prediction_fallback(equipe_domicile, equipe_exterieur)