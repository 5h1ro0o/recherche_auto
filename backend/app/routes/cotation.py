"""
Routes API pour la cotation automobile

Endpoints:
- POST /api/cotation/estimate       → Estimation du prix actuel
- POST /api/cotation/timeline       → Courbe passée + prédiction future
- POST /api/cotation/depreciation   → Courbe de dépréciation
- POST /api/cotation/compare        → Comparaison de véhicules
- POST /api/cotation/optimal        → Analyse achat/vente optimal
- GET  /api/cotation/brands         → Marques disponibles
- GET  /api/cotation/models/{brand} → Modèles pour une marque
- GET  /api/cotation/metrics        → Métriques du modèle ML
- POST /api/cotation/train          → Ré-entraîner le modèle (admin)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cotation", tags=["cotation"])


# ==================== SCHEMAS ====================

class VehicleEstimateRequest(BaseModel):
    brand: str = Field(..., description="Marque du véhicule")
    model: str = Field(..., description="Modèle du véhicule")
    year: int = Field(..., ge=1990, le=2027, description="Année de mise en circulation")
    mileage: int = Field(..., ge=0, description="Kilométrage")
    fuel_type: str = Field("Essence", description="Type de carburant")
    transmission: str = Field("Manuelle", description="Type de boîte de vitesses")
    power_hp: int = Field(0, ge=0, description="Puissance en chevaux (optionnel)")
    price_new: int = Field(0, ge=0, description="Prix neuf en euros (optionnel, auto-détecté)")

class TimelineRequest(BaseModel):
    brand: str
    model: str
    year: int = Field(..., ge=1990, le=2027)
    mileage: int = Field(..., ge=0)
    fuel_type: str = "Essence"
    transmission: str = "Manuelle"
    power_hp: int = 0
    price_new: int = 0
    years_future: int = Field(5, ge=1, le=15, description="Années de prédiction future")

class DepreciationRequest(BaseModel):
    brand: str
    model: str
    fuel_type: str = "Essence"
    price_new: int = 0
    years: int = Field(15, ge=1, le=25)

class CompareRequest(BaseModel):
    vehicles: List[Dict[str, Any]] = Field(..., min_length=2, max_length=5)
    years: int = Field(10, ge=1, le=20)


# ==================== ROUTES ====================

@router.post("/estimate")
async def estimate_price(request: VehicleEstimateRequest):
    """Estime le prix actuel d'un véhicule"""
    try:
        from app.services.cotation.pricing_model import get_pricing_model
        model = get_pricing_model()

        result = model.predict(
            brand=request.brand,
            model=request.model,
            year=request.year,
            mileage=request.mileage,
            fuel_type=request.fuel_type,
            transmission=request.transmission,
            power_hp=request.power_hp,
            price_new=request.price_new,
        )

        return result

    except Exception as e:
        logger.error(f"Erreur estimation: {e}")
        raise HTTPException(status_code=500, detail=f"Erreur d'estimation: {str(e)}")


@router.post("/timeline")
async def predict_timeline(request: TimelineRequest):
    """Prédit la courbe de prix passée et future"""
    try:
        from app.services.cotation.pricing_model import get_pricing_model
        model = get_pricing_model()

        result = model.predict_timeline(
            brand=request.brand,
            model=request.model,
            year=request.year,
            mileage=request.mileage,
            fuel_type=request.fuel_type,
            transmission=request.transmission,
            power_hp=request.power_hp,
            price_new=request.price_new,
            years_future=request.years_future,
        )

        return result

    except Exception as e:
        logger.error(f"Erreur timeline: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/depreciation")
async def get_depreciation(request: DepreciationRequest):
    """Calcule la courbe de dépréciation"""
    try:
        from app.services.cotation.depreciation import DepreciationModel
        dep_model = DepreciationModel()

        result = dep_model.get_depreciation_curve(
            brand=request.brand,
            model=request.model,
            fuel_type=request.fuel_type,
            price_new=request.price_new,
            years=request.years,
        )

        return result

    except Exception as e:
        logger.error(f"Erreur dépréciation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compare")
async def compare_vehicles(request: CompareRequest):
    """Compare la dépréciation de plusieurs véhicules"""
    try:
        from app.services.cotation.depreciation import DepreciationModel
        dep_model = DepreciationModel()

        result = dep_model.compare_depreciation(
            vehicles=request.vehicles,
            years=request.years,
        )

        return result

    except Exception as e:
        logger.error(f"Erreur comparaison: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/optimal")
async def optimal_purchase(request: DepreciationRequest):
    """Analyse du meilleur moment pour acheter/vendre"""
    try:
        from app.services.cotation.depreciation import DepreciationModel
        dep_model = DepreciationModel()

        result = dep_model.get_optimal_purchase_analysis(
            brand=request.brand,
            model=request.model,
            fuel_type=request.fuel_type,
            price_new=request.price_new,
        )

        return result

    except Exception as e:
        logger.error(f"Erreur analyse optimale: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/brands")
async def get_brands():
    """Retourne les marques disponibles pour la cotation"""
    from app.services.cotation.pricing_model import get_pricing_model
    model = get_pricing_model()
    return {"brands": model.get_available_brands()}


@router.get("/models/{brand}")
async def get_models(brand: str):
    """Retourne les modèles disponibles pour une marque"""
    from app.services.cotation.pricing_model import get_pricing_model
    model = get_pricing_model()
    models = model.get_models_for_brand(brand)
    if not models:
        raise HTTPException(status_code=404, detail=f"Marque '{brand}' non trouvée")
    return {"brand": brand, "models": models}


@router.get("/metrics")
async def get_model_metrics():
    """Retourne les métriques de performance du modèle ML"""
    from app.services.cotation.pricing_model import get_pricing_model
    model = get_pricing_model()
    return {
        "is_trained": model.is_trained,
        "metrics": model.metrics,
    }


@router.post("/train")
async def train_model(n_samples: int = 50000):
    """Ré-entraîne le modèle ML (admin uniquement)"""
    try:
        from app.services.cotation.pricing_model import PricingModel
        model = PricingModel()
        metrics = model.train(n_samples=n_samples)
        return {"status": "success", "metrics": metrics}
    except Exception as e:
        logger.error(f"Erreur entraînement: {e}")
        raise HTTPException(status_code=500, detail=str(e))
