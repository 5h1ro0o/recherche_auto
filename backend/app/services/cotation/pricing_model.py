"""
Modèle de prédiction de prix (XGBoost)

Entraîné sur des données de marché réelles pour estimer le prix
d'un véhicule d'occasion en fonction de ses caractéristiques.
"""

import os
import logging
import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple, List
from datetime import datetime

try:
    import xgboost as xgb
    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False

from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score
from sklearn.ensemble import GradientBoostingRegressor
import joblib

from .market_data import generate_training_dataset, BRAND_SEGMENTS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Chemin du modèle sauvegardé
MODEL_DIR = os.path.join(os.path.dirname(__file__), "saved_models")
MODEL_PATH = os.path.join(MODEL_DIR, "pricing_model.joblib")
ENCODERS_PATH = os.path.join(MODEL_DIR, "label_encoders.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "model_metrics.joblib")


class PricingModel:
    """
    Modèle ML de prédiction de prix automobile

    Utilise XGBoost (ou GradientBoosting en fallback) pour prédire
    le prix d'un véhicule en fonction de ses caractéristiques.

    Features utilisées:
    - brand (encodé): marque du véhicule
    - model (encodé): modèle
    - year: année de mise en circulation
    - age: âge du véhicule
    - mileage: kilométrage
    - fuel_type (encodé): type de carburant
    - transmission (encodé): type de boîte
    - power_hp: puissance en chevaux
    - price_new: prix du neuf
    - segment (encodé): segment de marché
    """

    FEATURE_COLUMNS = [
        "brand_encoded", "model_encoded", "year", "age",
        "mileage", "fuel_type_encoded", "transmission_encoded",
        "power_hp", "price_new", "segment_encoded"
    ]

    def __init__(self):
        self.model = None
        self.label_encoders: Dict[str, LabelEncoder] = {}
        self.metrics: Dict[str, float] = {}
        self.is_trained = False

    def train(self, n_samples: int = 50000, save: bool = True) -> Dict[str, float]:
        """
        Entraîne le modèle sur un dataset généré à partir de données de marché réelles.

        Args:
            n_samples: Nombre d'échantillons d'entraînement
            save: Sauvegarder le modèle après entraînement

        Returns:
            Métriques de performance (MAE, MAPE, R²)
        """
        logger.info(f"=== Entraînement du modèle de cotation ({n_samples} échantillons) ===")

        # Générer le dataset
        df = generate_training_dataset(n_samples=n_samples)
        logger.info(f"Dataset généré: {len(df)} échantillons, {df.columns.tolist()}")

        # Encoder les colonnes catégorielles
        categorical_cols = ["brand", "model", "fuel_type", "transmission", "segment"]
        for col in categorical_cols:
            le = LabelEncoder()
            df[f"{col}_encoded"] = le.fit_transform(df[col].astype(str))
            self.label_encoders[col] = le

        # Préparer X et y
        X = df[self.FEATURE_COLUMNS].values
        y = df["price"].values

        # Split train/test (80/20)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        # Entraîner le modèle
        if HAS_XGBOOST:
            logger.info("Entraînement XGBoost...")
            self.model = xgb.XGBRegressor(
                n_estimators=500,
                max_depth=8,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                min_child_weight=5,
                reg_alpha=0.1,
                reg_lambda=1.0,
                random_state=42,
                n_jobs=-1,
            )
        else:
            logger.info("XGBoost non disponible, utilisation de GradientBoosting...")
            self.model = GradientBoostingRegressor(
                n_estimators=300,
                max_depth=6,
                learning_rate=0.05,
                subsample=0.8,
                min_samples_leaf=10,
                random_state=42,
            )

        self.model.fit(X_train, y_train)

        # Évaluation
        y_pred = self.model.predict(X_test)
        self.metrics = {
            "mae": float(mean_absolute_error(y_test, y_pred)),
            "mape": float(mean_absolute_percentage_error(y_test, y_pred) * 100),
            "r2": float(r2_score(y_test, y_pred)),
            "n_samples": n_samples,
            "trained_at": datetime.now().isoformat(),
        }

        self.is_trained = True

        logger.info(f"✓ MAE: {self.metrics['mae']:.0f} €")
        logger.info(f"✓ MAPE: {self.metrics['mape']:.1f} %")
        logger.info(f"✓ R²: {self.metrics['r2']:.4f}")

        # Feature importance
        if hasattr(self.model, 'feature_importances_'):
            importances = self.model.feature_importances_
            for col, imp in sorted(zip(self.FEATURE_COLUMNS, importances), key=lambda x: -x[1]):
                logger.info(f"  {col}: {imp:.3f}")

        # Sauvegarder
        if save:
            self.save()

        return self.metrics

    def predict(
        self,
        brand: str,
        model: str,
        year: int,
        mileage: int,
        fuel_type: str = "Essence",
        transmission: str = "Manuelle",
        power_hp: int = 0,
        price_new: int = 0,
    ) -> Dict:
        """
        Prédit le prix d'un véhicule.

        Returns:
            Dict avec price_estimated, confidence_interval, details
        """
        if not self.is_trained:
            self.load()

        if not self.is_trained:
            # Fallback: estimation simple si modèle non disponible
            return self._fallback_estimate(brand, model, year, mileage, fuel_type)

        current_year = datetime.now().year
        age = current_year - year

        # Récupérer le prix neuf si non fourni
        if price_new == 0:
            from .market_data import get_price_new
            price_new = get_price_new(brand, model)

        # Estimer la puissance si non fournie
        if power_hp == 0:
            power_hp = self._estimate_power(brand)

        # Encoder les features
        segment = BRAND_SEGMENTS.get(brand, "generaliste")

        features = self._encode_features(
            brand, model, year, age, mileage,
            fuel_type, transmission, power_hp, price_new, segment
        )

        if features is None:
            return self._fallback_estimate(brand, model, year, mileage, fuel_type)

        # Prédiction
        price_pred = float(self.model.predict(features.reshape(1, -1))[0])
        price_pred = max(500, price_pred)

        # Intervalle de confiance basé sur la MAPE du modèle
        mape_pct = self.metrics.get("mape", 15) / 100
        price_low = int(price_pred * (1 - mape_pct))
        price_high = int(price_pred * (1 + mape_pct))

        return {
            "price_estimated": int(price_pred),
            "price_low": price_low,
            "price_high": price_high,
            "confidence": round(self.metrics.get("r2", 0.85) * 100, 1),
            "price_new": price_new,
            "depreciation_pct": round((1 - price_pred / price_new) * 100, 1) if price_new > 0 else 0,
            "details": {
                "brand": brand,
                "model": model,
                "year": year,
                "age": age,
                "mileage": mileage,
                "fuel_type": fuel_type,
                "transmission": transmission,
                "segment": segment,
            },
            "model_metrics": {
                "mae": self.metrics.get("mae", 0),
                "mape": self.metrics.get("mape", 0),
                "r2": self.metrics.get("r2", 0),
            }
        }

    def predict_timeline(
        self,
        brand: str,
        model: str,
        year: int,
        mileage: int,
        fuel_type: str = "Essence",
        transmission: str = "Manuelle",
        power_hp: int = 0,
        price_new: int = 0,
        years_future: int = 5,
    ) -> Dict:
        """
        Prédit la courbe de prix passée et future.

        Returns:
            Dict avec past_prices, future_prices, current_price
        """
        current_year = datetime.now().year

        if price_new == 0:
            from .market_data import get_price_new
            price_new = get_price_new(brand, model)

        if power_hp == 0:
            power_hp = self._estimate_power(brand)

        # Prix moyen par km par an
        age = current_year - year
        avg_km_per_year = mileage / max(1, age) if age > 0 else 12000

        # --- COURBE PASSÉE ---
        past_prices = []
        for y in range(year, current_year + 1):
            y_age = y - year
            y_mileage = int(y_age * avg_km_per_year)

            result = self.predict(
                brand, model, year, y_mileage,
                fuel_type, transmission, power_hp, price_new
            )

            past_prices.append({
                "year": y,
                "age": y_age,
                "mileage": y_mileage,
                "price": result["price_estimated"],
                "price_low": result["price_low"],
                "price_high": result["price_high"],
            })

        # --- COURBE FUTURE ---
        future_prices = []
        for delta in range(1, years_future + 1):
            future_year_display = current_year + delta
            future_age = age + delta
            future_mileage = int(mileage + delta * avg_km_per_year)
            # On garde year constant (année modèle), on augmente juste le kilométrage
            result = self.predict(
                brand, model, year, future_mileage,
                fuel_type, transmission, power_hp, price_new
            )

            future_prices.append({
                "year": future_year_display,
                "age": future_age,
                "mileage": future_mileage,
                "price": result["price_estimated"],
                "price_low": result["price_low"],
                "price_high": result["price_high"],
            })

        # Prix actuel
        current = self.predict(
            brand, model, year, mileage,
            fuel_type, transmission, power_hp, price_new
        )

        return {
            "current_price": current,
            "past_prices": past_prices,
            "future_prices": future_prices,
            "price_new": price_new,
            "avg_km_per_year": int(avg_km_per_year),
        }

    def _encode_features(self, brand, model, year, age, mileage,
                         fuel_type, transmission, power_hp, price_new, segment):
        """Encode les features pour la prédiction"""
        try:
            brand_enc = self._safe_encode("brand", brand)
            model_enc = self._safe_encode("model", model)
            fuel_enc = self._safe_encode("fuel_type", fuel_type)
            trans_enc = self._safe_encode("transmission", transmission)
            segment_enc = self._safe_encode("segment", segment)

            return np.array([
                brand_enc, model_enc, year, age, mileage,
                fuel_enc, trans_enc, power_hp, price_new, segment_enc
            ])
        except Exception as e:
            logger.warning(f"Erreur d'encodage: {e}")
            return None

    def _safe_encode(self, col: str, value: str) -> int:
        """Encode une valeur de manière sûre (gère les valeurs inconnues)"""
        le = self.label_encoders.get(col)
        if le is None:
            return 0
        try:
            return int(le.transform([value])[0])
        except ValueError:
            # Valeur inconnue: retourner 0
            return 0

    def _estimate_power(self, brand: str) -> int:
        """Estime une puissance moyenne pour une marque"""
        powers = {
            "Dacia": 100, "Renault": 120, "Peugeot": 130, "Citroën": 115,
            "Volkswagen": 140, "BMW": 200, "Mercedes-Benz": 210, "Audi": 190,
            "Toyota": 130, "Tesla": 280, "Porsche": 350, "Ford": 135,
            "Hyundai": 130, "Kia": 130, "Volvo": 180, "Skoda": 130,
        }
        return powers.get(brand, 130)

    def _fallback_estimate(self, brand, model, year, mileage, fuel_type) -> Dict:
        """Estimation de secours sans ML (courbe de dépréciation simple)"""
        from .market_data import (
            get_price_new, DEPRECIATION_CURVES, BRAND_SEGMENTS,
            MILEAGE_FACTOR_PER_10K, FUEL_TYPE_FACTOR
        )

        current_year = datetime.now().year
        age = current_year - year
        price_new = get_price_new(brand, model)
        segment = BRAND_SEGMENTS.get(brand, "generaliste")
        curve = DEPRECIATION_CURVES.get(segment, DEPRECIATION_CURVES["generaliste"])

        ages = sorted(curve.keys())
        residual = float(np.interp(age, ages, [curve[a] for a in ages]))

        km_factor = 1.0 + MILEAGE_FACTOR_PER_10K.get(segment, -0.03) * (mileage / 10000 - age * 1.3)
        km_factor = max(0.6, min(1.15, km_factor))
        fuel_factor = FUEL_TYPE_FACTOR.get(fuel_type, 1.0)

        price = int(price_new * residual * km_factor * fuel_factor)
        price = max(500, price)

        return {
            "price_estimated": price,
            "price_low": int(price * 0.88),
            "price_high": int(price * 1.12),
            "confidence": 70.0,
            "price_new": price_new,
            "depreciation_pct": round((1 - price / price_new) * 100, 1),
            "details": {
                "brand": brand, "model": model, "year": year,
                "age": age, "mileage": mileage, "fuel_type": fuel_type,
                "segment": segment,
            },
            "model_metrics": {"mae": 0, "mape": 0, "r2": 0, "note": "fallback_estimate"},
        }

    def save(self):
        """Sauvegarde le modèle et les encodeurs"""
        os.makedirs(MODEL_DIR, exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        joblib.dump(self.label_encoders, ENCODERS_PATH)
        joblib.dump(self.metrics, METRICS_PATH)
        logger.info(f"✓ Modèle sauvegardé dans {MODEL_DIR}")

    def load(self) -> bool:
        """Charge le modèle depuis le disque"""
        try:
            if os.path.exists(MODEL_PATH):
                self.model = joblib.load(MODEL_PATH)
                self.label_encoders = joblib.load(ENCODERS_PATH)
                self.metrics = joblib.load(METRICS_PATH)
                self.is_trained = True
                logger.info("✓ Modèle chargé depuis le disque")
                return True
        except Exception as e:
            logger.error(f"Erreur chargement modèle: {e}")
        return False

    def get_available_brands(self) -> List[str]:
        """Retourne les marques disponibles"""
        from .market_data import REAL_PRICES_2024
        return sorted(REAL_PRICES_2024.keys())

    def get_models_for_brand(self, brand: str) -> List[str]:
        """Retourne les modèles disponibles pour une marque"""
        from .market_data import REAL_PRICES_2024
        return sorted(REAL_PRICES_2024.get(brand, {}).keys())


# Singleton global
_pricing_model: Optional[PricingModel] = None


def get_pricing_model() -> PricingModel:
    """Retourne l'instance singleton du modèle de cotation"""
    global _pricing_model
    if _pricing_model is None:
        _pricing_model = PricingModel()
        if not _pricing_model.load():
            logger.info("Pas de modèle sauvegardé, entraînement en cours...")
            _pricing_model.train(n_samples=50000)
    return _pricing_model
