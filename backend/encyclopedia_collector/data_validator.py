"""
Validateur et fusionneur de données automobiles

Ce module:
- Croise les données de plusieurs sources
- Élimine les doublons
- Valide les données aberrantes
- Fusionne les informations complémentaires
- Génère des statistiques de qualité
"""

from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import logging
import re
from collections import defaultdict

from .base import BrandData, ModelData, EngineData, TransmissionData, ReviewData

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Résultat de validation"""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    confidence_score: float = 1.0  # 0.0 à 1.0


@dataclass
class MergeStats:
    """Statistiques de fusion"""
    total_items: int = 0
    merged_items: int = 0
    new_items: int = 0
    conflicts_resolved: int = 0
    sources_used: Dict[str, int] = field(default_factory=dict)


class DataValidator:
    """
    Validateur et fusionneur de données multi-sources

    Priorité des sources (par défaut):
    1. NHTSA (données officielles US)
    2. Wikidata (données vérifiées par la communauté)
    3. AutoEvolution (specs détaillées)
    4. Autres sources
    """

    SOURCE_PRIORITY = {
        "NHTSA": 10,
        "Wikidata": 8,
        "AutoEvolution": 6,
        "CarQuery": 4,
        "Other": 2
    }

    def __init__(self):
        self.validation_stats = {
            "brands_validated": 0,
            "models_validated": 0,
            "engines_validated": 0,
            "transmissions_validated": 0,
            "errors_found": 0,
            "warnings_found": 0
        }

    # ==================== VALIDATION ====================

    def validate_brand(self, brand: BrandData) -> ValidationResult:
        """Valide les données d'une marque"""
        errors = []
        warnings = []

        # Vérifications obligatoires
        if not brand.name or len(brand.name) < 2:
            errors.append("Nom de marque invalide ou trop court")

        if not brand.country:
            warnings.append("Pays d'origine non spécifié")

        # Vérifications de cohérence
        if brand.founded_year:
            if brand.founded_year < 1800 or brand.founded_year > datetime.now().year:
                errors.append(f"Année de fondation invalide: {brand.founded_year}")

        if brand.reputation_score is not None:
            if brand.reputation_score < 0 or brand.reputation_score > 100:
                errors.append(f"Score de réputation invalide: {brand.reputation_score}")

        if brand.reliability_rating is not None:
            if brand.reliability_rating < 1 or brand.reliability_rating > 5:
                warnings.append(f"Note de fiabilité hors limites: {brand.reliability_rating}")

        # Calcul du score de confiance
        confidence = 1.0
        if not brand.source:
            confidence -= 0.2
        if not brand.country:
            confidence -= 0.1
        if not brand.founded_year:
            confidence -= 0.1
        if not brand.description:
            confidence -= 0.1

        is_valid = len(errors) == 0

        if is_valid:
            self.validation_stats["brands_validated"] += 1
        self.validation_stats["errors_found"] += len(errors)
        self.validation_stats["warnings_found"] += len(warnings)

        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            confidence_score=max(0.0, confidence)
        )

    def validate_model(self, model: ModelData) -> ValidationResult:
        """Valide les données d'un modèle"""
        errors = []
        warnings = []

        # Vérifications obligatoires
        if not model.name or len(model.name) < 1:
            errors.append("Nom de modèle invalide")

        if not model.brand_name:
            errors.append("Marque non spécifiée")

        # Vérifications de cohérence
        current_year = datetime.now().year

        if model.year_start:
            if model.year_start < 1886 or model.year_start > current_year + 2:
                errors.append(f"Année de début invalide: {model.year_start}")

        if model.year_end:
            if model.year_end < 1886 or model.year_end > current_year + 2:
                errors.append(f"Année de fin invalide: {model.year_end}")
            if model.year_start and model.year_end < model.year_start:
                errors.append("Année de fin antérieure à l'année de début")

        # Vérification des dimensions
        if model.length:
            if model.length < 2000 or model.length > 7000:
                warnings.append(f"Longueur suspecte: {model.length} mm")

        if model.width:
            if model.width < 1200 or model.width > 2500:
                warnings.append(f"Largeur suspecte: {model.width} mm")

        if model.height:
            if model.height < 1000 or model.height > 3000:
                warnings.append(f"Hauteur suspecte: {model.height} mm")

        if model.weight:
            if model.weight < 500 or model.weight > 5000:
                warnings.append(f"Poids suspect: {model.weight} kg")

        # Vérification des prix
        if model.price_new_min and model.price_new_max:
            if model.price_new_min > model.price_new_max:
                errors.append("Prix min supérieur au prix max")

        # Calcul du score de confiance
        confidence = 1.0
        if not model.source:
            confidence -= 0.15
        if not model.year_start:
            confidence -= 0.1
        if not model.body_type:
            confidence -= 0.05
        if not model.description:
            confidence -= 0.1
        if not model.length:
            confidence -= 0.05

        is_valid = len(errors) == 0

        if is_valid:
            self.validation_stats["models_validated"] += 1
        self.validation_stats["errors_found"] += len(errors)
        self.validation_stats["warnings_found"] += len(warnings)

        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            confidence_score=max(0.0, confidence)
        )

    def validate_engine(self, engine: EngineData) -> ValidationResult:
        """Valide les données d'un moteur"""
        errors = []
        warnings = []

        if not engine.name:
            errors.append("Nom de moteur invalide")

        if not engine.fuel_type:
            warnings.append("Type de carburant non spécifié")

        # Vérifications techniques
        if engine.displacement:
            if engine.displacement < 50 or engine.displacement > 10000:
                warnings.append(f"Cylindrée suspecte: {engine.displacement} cm³")

        if engine.power_hp:
            if engine.power_hp < 20 or engine.power_hp > 2000:
                warnings.append(f"Puissance suspecte: {engine.power_hp} ch")

        if engine.torque_nm:
            if engine.torque_nm < 50 or engine.torque_nm > 3000:
                warnings.append(f"Couple suspect: {engine.torque_nm} Nm")

        if engine.cylinders:
            if engine.cylinders < 1 or engine.cylinders > 16:
                warnings.append(f"Nombre de cylindres suspect: {engine.cylinders}")

        if engine.co2_emissions:
            if engine.co2_emissions < 0 or engine.co2_emissions > 500:
                warnings.append(f"Émissions CO2 suspectes: {engine.co2_emissions} g/km")

        confidence = 1.0
        if not engine.source:
            confidence -= 0.15
        if not engine.power_hp:
            confidence -= 0.1
        if not engine.displacement and engine.fuel_type != "Électrique":
            confidence -= 0.1

        is_valid = len(errors) == 0

        if is_valid:
            self.validation_stats["engines_validated"] += 1

        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            confidence_score=max(0.0, confidence)
        )

    def validate_transmission(self, trans: TransmissionData) -> ValidationResult:
        """Valide les données d'une transmission"""
        errors = []
        warnings = []

        if not trans.name:
            errors.append("Nom de transmission invalide")

        if not trans.type:
            errors.append("Type de transmission non spécifié")

        if trans.gears:
            if trans.gears < 1 or trans.gears > 12:
                warnings.append(f"Nombre de rapports suspect: {trans.gears}")

        confidence = 1.0
        if not trans.source:
            confidence -= 0.15
        if not trans.gears:
            confidence -= 0.1

        is_valid = len(errors) == 0

        if is_valid:
            self.validation_stats["transmissions_validated"] += 1

        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            confidence_score=max(0.0, confidence)
        )

    # ==================== FUSION ====================

    def merge_brands(self, brands_list: List[List[BrandData]]) -> Tuple[List[BrandData], MergeStats]:
        """Fusionne des listes de marques de différentes sources"""
        logger.info("=== Fusion des marques ===")

        stats = MergeStats()
        merged_brands: Dict[str, BrandData] = {}

        for brands in brands_list:
            for brand in brands:
                # Normaliser le nom
                key = self._normalize_name(brand.name)

                if key in merged_brands:
                    # Fusionner avec l'existant
                    merged_brands[key] = self._merge_brand_data(merged_brands[key], brand)
                    stats.merged_items += 1
                else:
                    merged_brands[key] = brand
                    stats.new_items += 1

                # Comptabiliser la source
                source = brand.source or "Unknown"
                stats.sources_used[source] = stats.sources_used.get(source, 0) + 1

        stats.total_items = len(merged_brands)
        logger.info(f"✓ {stats.total_items} marques après fusion ({stats.merged_items} fusions)")

        return list(merged_brands.values()), stats

    def merge_models(self, models_list: List[List[ModelData]]) -> Tuple[List[ModelData], MergeStats]:
        """Fusionne des listes de modèles de différentes sources"""
        logger.info("=== Fusion des modèles ===")

        stats = MergeStats()
        merged_models: Dict[str, ModelData] = {}

        for models in models_list:
            for model in models:
                # Clé unique: marque + modèle + génération + année
                key = self._get_model_key(model)

                if key in merged_models:
                    merged_models[key] = self._merge_model_data(merged_models[key], model)
                    stats.merged_items += 1
                else:
                    merged_models[key] = model
                    stats.new_items += 1

                source = model.source or "Unknown"
                stats.sources_used[source] = stats.sources_used.get(source, 0) + 1

        stats.total_items = len(merged_models)
        logger.info(f"✓ {stats.total_items} modèles après fusion ({stats.merged_items} fusions)")

        return list(merged_models.values()), stats

    def _merge_brand_data(self, existing: BrandData, new: BrandData) -> BrandData:
        """Fusionne deux objets BrandData"""
        # Priorité basée sur la source
        existing_priority = self.SOURCE_PRIORITY.get(existing.source or "", 0)
        new_priority = self.SOURCE_PRIORITY.get(new.source or "", 0)

        # Fusionner en gardant les données les plus fiables
        result = BrandData(
            name=existing.name,
            country=existing.country or new.country,
            founded_year=existing.founded_year or new.founded_year,
            description=self._choose_best(existing.description, new.description, existing_priority >= new_priority),
            logo_url=existing.logo_url or new.logo_url,
            reputation_score=existing.reputation_score or new.reputation_score,
            reliability_rating=existing.reliability_rating or new.reliability_rating,
            quality_rating=existing.quality_rating or new.quality_rating,
            innovation_rating=existing.innovation_rating or new.innovation_rating,
            advantages=self._merge_lists(existing.advantages, new.advantages),
            disadvantages=self._merge_lists(existing.disadvantages, new.disadvantages),
            specialties=self._merge_lists(existing.specialties, new.specialties),
            popular_models=self._merge_lists(existing.popular_models, new.popular_models),
            price_range=existing.price_range or new.price_range,
            market_segment=existing.market_segment or new.market_segment,
            source=existing.source if existing_priority >= new_priority else new.source,
            source_url=existing.source_url if existing_priority >= new_priority else new.source_url,
        )

        return result

    def _merge_model_data(self, existing: ModelData, new: ModelData) -> ModelData:
        """Fusionne deux objets ModelData"""
        existing_priority = self.SOURCE_PRIORITY.get(existing.source or "", 0)
        new_priority = self.SOURCE_PRIORITY.get(new.source or "", 0)
        prefer_existing = existing_priority >= new_priority

        result = ModelData(
            brand_name=existing.brand_name,
            name=existing.name,
            generation=existing.generation or new.generation,
            year_start=existing.year_start or new.year_start,
            year_end=existing.year_end or new.year_end,
            is_current=existing.is_current or new.is_current,
            body_type=existing.body_type or new.body_type,
            segment=existing.segment or new.segment,
            category=existing.category or new.category,
            description=self._choose_best(existing.description, new.description, prefer_existing),
            image_url=existing.image_url or new.image_url,
            images=self._merge_lists(existing.images, new.images),
            length=existing.length or new.length,
            width=existing.width or new.width,
            height=existing.height or new.height,
            wheelbase=existing.wheelbase or new.wheelbase,
            trunk_capacity=existing.trunk_capacity or new.trunk_capacity,
            weight=existing.weight or new.weight,
            max_weight=existing.max_weight or new.max_weight,
            seats=existing.seats or new.seats,
            doors=existing.doors or new.doors,
            price_new_min=existing.price_new_min or new.price_new_min,
            price_new_max=existing.price_new_max or new.price_new_max,
            price_used_avg=existing.price_used_avg or new.price_used_avg,
            avg_consumption=existing.avg_consumption or new.avg_consumption,
            co2_emissions=existing.co2_emissions or new.co2_emissions,
            top_speed=existing.top_speed or new.top_speed,
            acceleration_0_100=existing.acceleration_0_100 or new.acceleration_0_100,
            standard_equipment=self._merge_lists(existing.standard_equipment, new.standard_equipment),
            optional_equipment=self._merge_lists(existing.optional_equipment, new.optional_equipment),
            safety_features=self._merge_lists(existing.safety_features, new.safety_features),
            tech_features=self._merge_lists(existing.tech_features, new.tech_features),
            safety_rating=existing.safety_rating or new.safety_rating,
            reliability_score=existing.reliability_score or new.reliability_score,
            owner_satisfaction=existing.owner_satisfaction or new.owner_satisfaction,
            pros=self._merge_lists(existing.pros, new.pros),
            cons=self._merge_lists(existing.cons, new.cons),
            available_engines=self._merge_lists(existing.available_engines, new.available_engines),
            available_transmissions=self._merge_lists(existing.available_transmissions, new.available_transmissions),
            competitors=self._merge_lists(existing.competitors, new.competitors),
            ideal_for=existing.ideal_for or new.ideal_for,
            source=existing.source if prefer_existing else new.source,
            source_url=existing.source_url if prefer_existing else new.source_url,
        )

        return result

    # ==================== HELPERS ====================

    def _normalize_name(self, name: str) -> str:
        """Normalise un nom pour la comparaison"""
        if not name:
            return ""
        # Convertir en minuscules, supprimer les caractères spéciaux
        normalized = name.lower().strip()
        normalized = re.sub(r'[^\w\s]', '', normalized)
        normalized = re.sub(r'\s+', ' ', normalized)
        return normalized

    def _get_model_key(self, model: ModelData) -> str:
        """Génère une clé unique pour un modèle"""
        parts = [
            self._normalize_name(model.brand_name),
            self._normalize_name(model.name),
        ]
        if model.generation:
            parts.append(self._normalize_name(model.generation))
        if model.year_start:
            parts.append(str(model.year_start))
        return "_".join(parts)

    def _choose_best(self, val1: Optional[str], val2: Optional[str], prefer_first: bool) -> Optional[str]:
        """Choisit la meilleure valeur entre deux"""
        if not val1:
            return val2
        if not val2:
            return val1
        # Préférer la valeur la plus longue (plus détaillée)
        if len(val1) > len(val2) * 1.5:
            return val1
        if len(val2) > len(val1) * 1.5:
            return val2
        return val1 if prefer_first else val2

    def _merge_lists(self, list1: List, list2: List) -> List:
        """Fusionne deux listes en éliminant les doublons"""
        if not list1:
            return list2 or []
        if not list2:
            return list1

        # Utiliser un set pour dédupliquer
        seen = set()
        result = []
        for item in list1 + list2:
            key = str(item).lower().strip() if item else ""
            if key and key not in seen:
                seen.add(key)
                result.append(item)
        return result

    def get_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques de validation"""
        return self.validation_stats.copy()

    def print_stats(self):
        """Affiche les statistiques"""
        print("\n=== Statistiques de validation ===")
        for key, value in self.validation_stats.items():
            print(f"  {key}: {value}")


def test_validator():
    """Test du validateur"""
    validator = DataValidator()

    # Test validation de marque
    brand = BrandData(
        name="Toyota",
        country="Japon",
        founded_year=1937,
        description="Constructeur automobile japonais",
        source="Test"
    )
    result = validator.validate_brand(brand)
    print(f"\nValidation Toyota: {result.is_valid}, confiance: {result.confidence_score:.2f}")

    # Test validation de modèle
    model = ModelData(
        brand_name="Toyota",
        name="Corolla",
        year_start=2019,
        body_type="Berline",
        length=4630,
        width=1780,
        height=1435,
        source="Test"
    )
    result = validator.validate_model(model)
    print(f"Validation Corolla: {result.is_valid}, confiance: {result.confidence_score:.2f}")

    # Test fusion
    brands1 = [
        BrandData(name="Toyota", country="Japon", founded_year=1937, source="NHTSA"),
        BrandData(name="Honda", country="Japon", source="NHTSA"),
    ]
    brands2 = [
        BrandData(name="Toyota", country="Japan", description="Leader mondial", source="Wikidata"),
        BrandData(name="BMW", country="Allemagne", source="Wikidata"),
    ]

    merged, stats = validator.merge_brands([brands1, brands2])
    print(f"\nFusion: {stats.total_items} marques, {stats.merged_items} fusions")
    for b in merged:
        print(f"  - {b.name}: {b.country}, {b.description or 'N/A'}")

    validator.print_stats()


if __name__ == "__main__":
    test_validator()
