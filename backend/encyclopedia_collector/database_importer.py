"""
Importateur de données dans la base de données PostgreSQL

Ce module prend les données collectées et les insère dans les tables
de l'encyclopédie automobile.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uuid
from datetime import datetime
from typing import List, Dict, Optional, Any
import logging
from sqlalchemy.orm import Session
from sqlalchemy import text

from .base import BrandData, ModelData, EngineData, TransmissionData

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseImporter:
    """
    Importe les données collectées dans la base de données PostgreSQL

    Gère:
    - L'insertion des nouvelles données
    - La mise à jour des données existantes
    - Les relations many-to-many
    - La gestion des conflits
    """

    def __init__(self, db_session: Session):
        self.db = db_session
        self.stats = {
            "brands_inserted": 0,
            "brands_updated": 0,
            "models_inserted": 0,
            "models_updated": 0,
            "engines_inserted": 0,
            "engines_updated": 0,
            "transmissions_inserted": 0,
            "transmissions_updated": 0,
            "relations_created": 0,
            "errors": []
        }
        self._brand_id_cache = {}
        self._engine_id_cache = {}
        self._transmission_id_cache = {}

    def import_all(
        self,
        brands: List[BrandData],
        models: List[ModelData],
        engines: List[EngineData],
        transmissions: List[TransmissionData],
        clear_existing: bool = False
    ) -> Dict[str, Any]:
        """
        Importe toutes les données dans la base

        Args:
            brands: Liste des marques
            models: Liste des modèles
            engines: Liste des moteurs
            transmissions: Liste des transmissions
            clear_existing: Si True, supprime les données existantes

        Returns:
            Statistiques d'import
        """
        logger.info("=" * 60)
        logger.info("IMPORT DES DONNÉES DANS LA BASE DE DONNÉES")
        logger.info("=" * 60)

        try:
            if clear_existing:
                self._clear_existing_data()

            # Import dans l'ordre des dépendances
            logger.info("\n1. Import des marques...")
            self._import_brands(brands)

            logger.info("\n2. Import des moteurs...")
            self._import_engines(engines)

            logger.info("\n3. Import des transmissions...")
            self._import_transmissions(transmissions)

            logger.info("\n4. Import des modèles...")
            self._import_models(models)

            # Commit final
            self.db.commit()

            logger.info("\n" + "=" * 60)
            logger.info("IMPORT TERMINÉ")
            logger.info("=" * 60)
            self._print_stats()

            return self.stats

        except Exception as e:
            logger.error(f"Erreur lors de l'import: {e}")
            self.db.rollback()
            self.stats["errors"].append(str(e))
            raise

    def _clear_existing_data(self):
        """Supprime les données existantes (avec précaution)"""
        logger.warning("Suppression des données existantes...")

        # Supprimer dans l'ordre inverse des dépendances
        tables = [
            "transmission_reviews",
            "engine_reviews",
            "model_reviews",
            "brand_reviews",
            "technical_specifications",
            "engine_transmission_associations",
            "transmission_model_associations",
            "engine_model_associations",
            "car_models",
            "transmissions",
            "engines",
            "car_brands"
        ]

        for table in tables:
            try:
                self.db.execute(text(f"DELETE FROM {table}"))
                logger.info(f"  ✓ Table {table} vidée")
            except Exception as e:
                logger.warning(f"  ⚠ Table {table}: {e}")

        self.db.commit()

    def _import_brands(self, brands: List[BrandData]):
        """Importe les marques"""
        from app.models import CarBrand

        for brand_data in brands:
            try:
                # Vérifier si la marque existe déjà
                existing = self.db.query(CarBrand).filter(
                    CarBrand.name == brand_data.name
                ).first()

                if existing:
                    # Mise à jour
                    self._update_brand(existing, brand_data)
                    self._brand_id_cache[brand_data.name] = existing.id
                    self.stats["brands_updated"] += 1
                else:
                    # Insertion
                    brand_id = str(uuid.uuid4())
                    brand = CarBrand(
                        id=brand_id,
                        name=brand_data.name,
                        country=brand_data.country,
                        logo_url=brand_data.logo_url,
                        founded_year=brand_data.founded_year,
                        description=brand_data.description,
                        reputation_score=brand_data.reputation_score,
                        reliability_rating=brand_data.reliability_rating,
                        quality_rating=brand_data.quality_rating,
                        innovation_rating=brand_data.innovation_rating,
                        advantages=brand_data.advantages,
                        disadvantages=brand_data.disadvantages,
                        specialties=brand_data.specialties,
                        popular_models=brand_data.popular_models,
                        price_range=brand_data.price_range,
                        market_segment=brand_data.market_segment,
                        is_active=True
                    )
                    self.db.add(brand)
                    self._brand_id_cache[brand_data.name] = brand_id
                    self.stats["brands_inserted"] += 1

            except Exception as e:
                logger.error(f"Erreur import marque {brand_data.name}: {e}")
                self.stats["errors"].append(f"Brand {brand_data.name}: {e}")

        self.db.flush()
        logger.info(f"  ✓ {self.stats['brands_inserted']} insérées, {self.stats['brands_updated']} mises à jour")

    def _update_brand(self, existing, brand_data: BrandData):
        """Met à jour une marque existante"""
        # Ne mettre à jour que les champs non vides
        if brand_data.country:
            existing.country = brand_data.country
        if brand_data.founded_year:
            existing.founded_year = brand_data.founded_year
        if brand_data.description and len(brand_data.description) > len(existing.description or ""):
            existing.description = brand_data.description
        if brand_data.logo_url:
            existing.logo_url = brand_data.logo_url
        if brand_data.reputation_score:
            existing.reputation_score = brand_data.reputation_score
        if brand_data.reliability_rating:
            existing.reliability_rating = brand_data.reliability_rating
        if brand_data.advantages:
            existing.advantages = brand_data.advantages
        if brand_data.disadvantages:
            existing.disadvantages = brand_data.disadvantages
        if brand_data.specialties:
            existing.specialties = brand_data.specialties
        if brand_data.price_range:
            existing.price_range = brand_data.price_range
        if brand_data.market_segment:
            existing.market_segment = brand_data.market_segment

        existing.updated_at = datetime.utcnow()

    def _import_engines(self, engines: List[EngineData]):
        """Importe les moteurs"""
        from app.models import Engine

        for engine_data in engines:
            try:
                # Vérifier si le moteur existe
                existing = self.db.query(Engine).filter(
                    Engine.name == engine_data.name
                ).first()

                if existing:
                    self._update_engine(existing, engine_data)
                    self._engine_id_cache[engine_data.name] = existing.id
                    self.stats["engines_updated"] += 1
                else:
                    engine_id = str(uuid.uuid4())
                    engine = Engine(
                        id=engine_id,
                        name=engine_data.name,
                        code=engine_data.code,
                        fuel_type=engine_data.fuel_type,
                        engine_type=engine_data.engine_type,
                        aspiration=engine_data.aspiration,
                        displacement=engine_data.displacement,
                        cylinders=engine_data.cylinders,
                        configuration=engine_data.configuration,
                        valves=engine_data.valves,
                        power_hp=engine_data.power_hp,
                        power_kw=engine_data.power_kw,
                        torque_nm=engine_data.torque_nm,
                        max_torque_rpm=engine_data.max_torque_rpm,
                        top_speed=engine_data.top_speed,
                        acceleration_0_100=engine_data.acceleration_0_100,
                        consumption_combined=engine_data.consumption_combined,
                        co2_emissions=engine_data.co2_emissions,
                        euro_norm=engine_data.euro_norm,
                        battery_capacity=engine_data.battery_capacity,
                        electric_range=engine_data.electric_range,
                        charging_time=engine_data.charging_time,
                        technologies=engine_data.technologies,
                        reliability_rating=engine_data.reliability_rating,
                        maintenance_cost=engine_data.maintenance_cost,
                        known_issues=engine_data.known_issues,
                        pros=engine_data.pros,
                        cons=engine_data.cons,
                        ideal_for=engine_data.ideal_for,
                        description=engine_data.description,
                        is_active=True
                    )
                    self.db.add(engine)
                    self._engine_id_cache[engine_data.name] = engine_id
                    self.stats["engines_inserted"] += 1

            except Exception as e:
                logger.error(f"Erreur import moteur {engine_data.name}: {e}")
                self.stats["errors"].append(f"Engine {engine_data.name}: {e}")

        self.db.flush()
        logger.info(f"  ✓ {self.stats['engines_inserted']} insérés, {self.stats['engines_updated']} mis à jour")

    def _update_engine(self, existing, engine_data: EngineData):
        """Met à jour un moteur existant"""
        if engine_data.power_hp:
            existing.power_hp = engine_data.power_hp
        if engine_data.torque_nm:
            existing.torque_nm = engine_data.torque_nm
        if engine_data.description and len(engine_data.description) > len(existing.description or ""):
            existing.description = engine_data.description
        if engine_data.reliability_rating:
            existing.reliability_rating = engine_data.reliability_rating
        if engine_data.pros:
            existing.pros = engine_data.pros
        if engine_data.cons:
            existing.cons = engine_data.cons
        if engine_data.known_issues:
            existing.known_issues = engine_data.known_issues

        existing.updated_at = datetime.utcnow()

    def _import_transmissions(self, transmissions: List[TransmissionData]):
        """Importe les transmissions"""
        from app.models import Transmission

        for trans_data in transmissions:
            try:
                existing = self.db.query(Transmission).filter(
                    Transmission.name == trans_data.name
                ).first()

                if existing:
                    self._update_transmission(existing, trans_data)
                    self._transmission_id_cache[trans_data.name] = existing.id
                    self.stats["transmissions_updated"] += 1
                else:
                    trans_id = str(uuid.uuid4())
                    trans = Transmission(
                        id=trans_id,
                        name=trans_data.name,
                        type=trans_data.type,
                        gears=trans_data.gears,
                        technology=trans_data.technology,
                        manufacturer=trans_data.manufacturer,
                        description=trans_data.description,
                        reliability_rating=trans_data.reliability_rating,
                        maintenance_cost=trans_data.maintenance_cost,
                        known_issues=trans_data.known_issues,
                        pros=trans_data.pros,
                        cons=trans_data.cons,
                        ideal_for=trans_data.ideal_for,
                        typical_applications=trans_data.typical_applications,
                        is_active=True
                    )
                    self.db.add(trans)
                    self._transmission_id_cache[trans_data.name] = trans_id
                    self.stats["transmissions_inserted"] += 1

            except Exception as e:
                logger.error(f"Erreur import transmission {trans_data.name}: {e}")
                self.stats["errors"].append(f"Transmission {trans_data.name}: {e}")

        self.db.flush()
        logger.info(f"  ✓ {self.stats['transmissions_inserted']} insérées, {self.stats['transmissions_updated']} mises à jour")

    def _update_transmission(self, existing, trans_data: TransmissionData):
        """Met à jour une transmission existante"""
        if trans_data.description and len(trans_data.description) > len(existing.description or ""):
            existing.description = trans_data.description
        if trans_data.reliability_rating:
            existing.reliability_rating = trans_data.reliability_rating
        if trans_data.pros:
            existing.pros = trans_data.pros
        if trans_data.cons:
            existing.cons = trans_data.cons

        existing.updated_at = datetime.utcnow()

    def _import_models(self, models: List[ModelData]):
        """Importe les modèles"""
        from app.models import CarModel, CarBrand

        # Construire le cache des marques si nécessaire
        if not self._brand_id_cache:
            brands = self.db.query(CarBrand).all()
            self._brand_id_cache = {b.name: b.id for b in brands}

        for model_data in models:
            try:
                # Trouver l'ID de la marque
                brand_id = self._brand_id_cache.get(model_data.brand_name)
                if not brand_id:
                    # Essayer une recherche approximative
                    for brand_name, bid in self._brand_id_cache.items():
                        if brand_name.lower() == model_data.brand_name.lower():
                            brand_id = bid
                            break

                if not brand_id:
                    logger.warning(f"Marque non trouvée: {model_data.brand_name}")
                    continue

                # Vérifier si le modèle existe
                existing = self.db.query(CarModel).filter(
                    CarModel.brand_id == brand_id,
                    CarModel.name == model_data.name,
                    CarModel.generation == model_data.generation
                ).first()

                if existing:
                    self._update_model(existing, model_data)
                    self.stats["models_updated"] += 1
                else:
                    model_id = str(uuid.uuid4())
                    model = CarModel(
                        id=model_id,
                        brand_id=brand_id,
                        name=model_data.name,
                        generation=model_data.generation,
                        year_start=model_data.year_start,
                        year_end=model_data.year_end,
                        is_current=model_data.is_current,
                        body_type=model_data.body_type,
                        segment=model_data.segment,
                        category=model_data.category,
                        description=model_data.description,
                        image_url=model_data.image_url,
                        images=model_data.images,
                        length=model_data.length,
                        width=model_data.width,
                        height=model_data.height,
                        wheelbase=model_data.wheelbase,
                        trunk_capacity=model_data.trunk_capacity,
                        weight=model_data.weight,
                        seats=model_data.seats,
                        doors=model_data.doors,
                        price_new_min=model_data.price_new_min,
                        price_new_max=model_data.price_new_max,
                        price_used_avg=model_data.price_used_avg,
                        avg_consumption=model_data.avg_consumption,
                        co2_emissions=model_data.co2_emissions,
                        top_speed=model_data.top_speed,
                        acceleration_0_100=model_data.acceleration_0_100,
                        standard_equipment=model_data.standard_equipment,
                        safety_features=model_data.safety_features,
                        safety_rating=model_data.safety_rating,
                        reliability_score=model_data.reliability_score,
                        pros=model_data.pros,
                        cons=model_data.cons,
                        ideal_for=model_data.ideal_for,
                        is_active=True
                    )
                    self.db.add(model)
                    self.stats["models_inserted"] += 1

            except Exception as e:
                logger.error(f"Erreur import modèle {model_data.brand_name} {model_data.name}: {e}")
                self.stats["errors"].append(f"Model {model_data.name}: {e}")

        self.db.flush()
        logger.info(f"  ✓ {self.stats['models_inserted']} insérés, {self.stats['models_updated']} mis à jour")

    def _update_model(self, existing, model_data: ModelData):
        """Met à jour un modèle existant"""
        if model_data.year_start:
            existing.year_start = model_data.year_start
        if model_data.year_end:
            existing.year_end = model_data.year_end
        if model_data.body_type:
            existing.body_type = model_data.body_type
        if model_data.description and len(model_data.description) > len(existing.description or ""):
            existing.description = model_data.description
        if model_data.length:
            existing.length = model_data.length
        if model_data.width:
            existing.width = model_data.width
        if model_data.height:
            existing.height = model_data.height
        if model_data.image_url:
            existing.image_url = model_data.image_url
        if model_data.pros:
            existing.pros = model_data.pros
        if model_data.cons:
            existing.cons = model_data.cons

        existing.updated_at = datetime.utcnow()

    def _print_stats(self):
        """Affiche les statistiques d'import"""
        logger.info(f"Marques: {self.stats['brands_inserted']} insérées, {self.stats['brands_updated']} mises à jour")
        logger.info(f"Modèles: {self.stats['models_inserted']} insérés, {self.stats['models_updated']} mis à jour")
        logger.info(f"Moteurs: {self.stats['engines_inserted']} insérés, {self.stats['engines_updated']} mis à jour")
        logger.info(f"Transmissions: {self.stats['transmissions_inserted']} insérées, {self.stats['transmissions_updated']} mises à jour")
        if self.stats["errors"]:
            logger.warning(f"Erreurs: {len(self.stats['errors'])}")


def import_from_collector(collector, db_session: Session, clear_existing: bool = False) -> Dict:
    """
    Fonction utilitaire pour importer depuis un EncyclopediaCollector

    Args:
        collector: Instance de EncyclopediaCollector avec données collectées
        db_session: Session SQLAlchemy
        clear_existing: Si True, supprime les données existantes

    Returns:
        Statistiques d'import
    """
    importer = DatabaseImporter(db_session)
    return importer.import_all(
        brands=collector.brands,
        models=collector.models,
        engines=collector.engines,
        transmissions=collector.transmissions,
        clear_existing=clear_existing
    )
