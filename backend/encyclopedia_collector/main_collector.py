"""
Collecteur principal de l'encyclopédie automobile

Ce module orchestre la collecte depuis plusieurs sources,
fusionne les données et les importe dans la base de données.
"""

import asyncio
import logging
from typing import List, Dict, Tuple, Optional, Any
from datetime import datetime
import json
import os

from .base import BrandData, ModelData, EngineData, TransmissionData
from .nhtsa_collector import NHTSACollector, MAJOR_BRANDS_COUNTRIES
from .wikidata_collector import WikidataCollector
from .autoevolution_scraper import AutoEvolutionScraper
from .data_validator import DataValidator, MergeStats
from .reference_data import get_verified_brands, get_verified_engines, get_verified_transmissions

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EncyclopediaCollector:
    """
    Collecteur principal qui orchestre la collecte multi-sources

    Sources utilisées:
    1. Données de référence vérifiées (priorité max)
    2. NHTSA API (données officielles US)
    3. Wikidata (données communautaires vérifiées)
    4. AutoEvolution (specs détaillées - scraping)

    Les données sont croisées et validées avant import.
    """

    def __init__(self, use_cache: bool = True, cache_dir: str = "./cache"):
        self.validator = DataValidator()
        self.use_cache = use_cache
        self.cache_dir = cache_dir

        # Collecteurs
        self.nhtsa = None
        self.wikidata = None
        self.autoevolution = None

        # Données collectées
        self.brands: List[BrandData] = []
        self.models: List[ModelData] = []
        self.engines: List[EngineData] = []
        self.transmissions: List[TransmissionData] = []

        # Statistiques
        self.stats = {
            "start_time": None,
            "end_time": None,
            "sources_used": [],
            "brands_collected": 0,
            "models_collected": 0,
            "engines_collected": 0,
            "transmissions_collected": 0,
            "errors": []
        }

        if use_cache and not os.path.exists(cache_dir):
            os.makedirs(cache_dir)

    async def initialize(self):
        """Initialise les collecteurs"""
        logger.info("Initialisation des collecteurs...")
        self.nhtsa = NHTSACollector()
        self.wikidata = WikidataCollector()
        self.autoevolution = AutoEvolutionScraper()

    async def close(self):
        """Ferme les connexions"""
        if self.nhtsa:
            await self.nhtsa.close()
        if self.wikidata:
            await self.wikidata.close()
        if self.autoevolution:
            await self.autoevolution.close()

    async def collect_all(
        self,
        include_nhtsa: bool = True,
        include_wikidata: bool = True,
        include_autoevolution: bool = False,  # Désactivé par défaut (scraping lent)
        brands_limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Collecte complète depuis toutes les sources

        Args:
            include_nhtsa: Utiliser l'API NHTSA
            include_wikidata: Utiliser Wikidata
            include_autoevolution: Utiliser le scraping AutoEvolution (lent)
            brands_limit: Limiter le nombre de marques (pour tests)

        Returns:
            Statistiques de la collecte
        """
        self.stats["start_time"] = datetime.now()
        logger.info("=" * 60)
        logger.info("DÉMARRAGE DE LA COLLECTE D'ENCYCLOPÉDIE AUTOMOBILE")
        logger.info("=" * 60)

        await self.initialize()

        try:
            # ==================== ÉTAPE 1: MARQUES ====================
            logger.info("\n" + "=" * 40)
            logger.info("ÉTAPE 1: COLLECTE DES MARQUES")
            logger.info("=" * 40)

            brands_lists = []

            # Données de référence vérifiées (toujours incluses)
            ref_brands = get_verified_brands()
            brands_lists.append(ref_brands)
            self.stats["sources_used"].append("Reference Data")
            logger.info(f"✓ Données de référence: {len(ref_brands)} marques")

            # NHTSA
            if include_nhtsa:
                try:
                    nhtsa_brands = await self.nhtsa.collect_brands()
                    # Enrichir avec les pays connus
                    for brand in nhtsa_brands:
                        if brand.country == "Inconnu" and brand.name in MAJOR_BRANDS_COUNTRIES:
                            brand.country = MAJOR_BRANDS_COUNTRIES[brand.name]
                    brands_lists.append(nhtsa_brands)
                    self.stats["sources_used"].append("NHTSA")
                    logger.info(f"✓ NHTSA: {len(nhtsa_brands)} marques")
                except Exception as e:
                    logger.error(f"✗ Erreur NHTSA: {e}")
                    self.stats["errors"].append(f"NHTSA brands: {e}")

            # Wikidata
            if include_wikidata:
                try:
                    wiki_brands = await self.wikidata.collect_brands()
                    brands_lists.append(wiki_brands)
                    self.stats["sources_used"].append("Wikidata")
                    logger.info(f"✓ Wikidata: {len(wiki_brands)} marques")
                except Exception as e:
                    logger.error(f"✗ Erreur Wikidata: {e}")
                    self.stats["errors"].append(f"Wikidata brands: {e}")

            # Fusion des marques
            self.brands, merge_stats = self.validator.merge_brands(brands_lists)
            if brands_limit:
                self.brands = self.brands[:brands_limit]
            self.stats["brands_collected"] = len(self.brands)
            logger.info(f"✓ Total après fusion: {len(self.brands)} marques")

            # ==================== ÉTAPE 2: MODÈLES ====================
            logger.info("\n" + "=" * 40)
            logger.info("ÉTAPE 2: COLLECTE DES MODÈLES")
            logger.info("=" * 40)

            models_lists = []
            brand_names = [b.name for b in self.brands]

            # NHTSA - Collecte rapide des modèles
            if include_nhtsa:
                try:
                    nhtsa_models = await self.nhtsa.collect_all_models_fast(brand_names[:50])
                    models_lists.append(nhtsa_models)
                    logger.info(f"✓ NHTSA: {len(nhtsa_models)} modèles")
                except Exception as e:
                    logger.error(f"✗ Erreur NHTSA modèles: {e}")
                    self.stats["errors"].append(f"NHTSA models: {e}")

            # Wikidata - Tous les modèles
            if include_wikidata:
                try:
                    wiki_models = await self.wikidata.collect_all_car_models(limit=3000)
                    models_lists.append(wiki_models)
                    logger.info(f"✓ Wikidata: {len(wiki_models)} modèles")
                except Exception as e:
                    logger.error(f"✗ Erreur Wikidata modèles: {e}")
                    self.stats["errors"].append(f"Wikidata models: {e}")

            # AutoEvolution (optionnel, lent)
            if include_autoevolution:
                try:
                    for brand_name in brand_names[:10]:  # Limiter pour les tests
                        ae_models = await self.autoevolution.collect_models(brand_name)
                        models_lists.append(ae_models)
                        logger.info(f"  ✓ AutoEvolution {brand_name}: {len(ae_models)} modèles")
                        await asyncio.sleep(2)  # Respecter les limites
                except Exception as e:
                    logger.error(f"✗ Erreur AutoEvolution: {e}")
                    self.stats["errors"].append(f"AutoEvolution: {e}")

            # Fusion des modèles
            self.models, merge_stats = self.validator.merge_models(models_lists)
            self.stats["models_collected"] = len(self.models)
            logger.info(f"✓ Total après fusion: {len(self.models)} modèles")

            # ==================== ÉTAPE 3: MOTEURS ====================
            logger.info("\n" + "=" * 40)
            logger.info("ÉTAPE 3: COLLECTE DES MOTEURS")
            logger.info("=" * 40)

            # Données de référence vérifiées
            self.engines = get_verified_engines()
            self.stats["engines_collected"] = len(self.engines)
            logger.info(f"✓ Moteurs de référence: {len(self.engines)}")

            # Wikidata engines (optionnel)
            if include_wikidata:
                try:
                    wiki_engines = await self.wikidata.collect_engines()
                    # TODO: Fusionner avec les moteurs de référence
                    logger.info(f"  (Wikidata engines: {len(wiki_engines)} - non fusionnés)")
                except Exception as e:
                    logger.error(f"✗ Erreur Wikidata engines: {e}")

            # ==================== ÉTAPE 4: TRANSMISSIONS ====================
            logger.info("\n" + "=" * 40)
            logger.info("ÉTAPE 4: COLLECTE DES TRANSMISSIONS")
            logger.info("=" * 40)

            # Données de référence vérifiées
            self.transmissions = get_verified_transmissions()
            self.stats["transmissions_collected"] = len(self.transmissions)
            logger.info(f"✓ Transmissions de référence: {len(self.transmissions)}")

            # ==================== FINALISATION ====================
            self.stats["end_time"] = datetime.now()
            duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()

            logger.info("\n" + "=" * 60)
            logger.info("COLLECTE TERMINÉE")
            logger.info("=" * 60)
            logger.info(f"Durée: {duration:.1f} secondes")
            logger.info(f"Sources: {', '.join(self.stats['sources_used'])}")
            logger.info(f"Marques: {self.stats['brands_collected']}")
            logger.info(f"Modèles: {self.stats['models_collected']}")
            logger.info(f"Moteurs: {self.stats['engines_collected']}")
            logger.info(f"Transmissions: {self.stats['transmissions_collected']}")
            if self.stats["errors"]:
                logger.warning(f"Erreurs: {len(self.stats['errors'])}")

            return self.stats

        finally:
            await self.close()

    def save_to_cache(self, filename: str = "encyclopedia_data.json"):
        """Sauvegarde les données collectées en cache"""
        filepath = os.path.join(self.cache_dir, filename)

        data = {
            "collected_at": datetime.now().isoformat(),
            "stats": {
                k: str(v) if isinstance(v, datetime) else v
                for k, v in self.stats.items()
            },
            "brands": [self._brand_to_dict(b) for b in self.brands],
            "models": [self._model_to_dict(m) for m in self.models],
            "engines": [self._engine_to_dict(e) for e in self.engines],
            "transmissions": [self._transmission_to_dict(t) for t in self.transmissions]
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"✓ Données sauvegardées dans {filepath}")
        return filepath

    def load_from_cache(self, filename: str = "encyclopedia_data.json") -> bool:
        """Charge les données depuis le cache"""
        filepath = os.path.join(self.cache_dir, filename)

        if not os.path.exists(filepath):
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.brands = [self._dict_to_brand(d) for d in data.get("brands", [])]
            self.models = [self._dict_to_model(d) for d in data.get("models", [])]
            self.engines = [self._dict_to_engine(d) for d in data.get("engines", [])]
            self.transmissions = [self._dict_to_transmission(d) for d in data.get("transmissions", [])]

            logger.info(f"✓ Données chargées depuis {filepath}")
            logger.info(f"  {len(self.brands)} marques, {len(self.models)} modèles")
            return True
        except Exception as e:
            logger.error(f"Erreur de chargement cache: {e}")
            return False

    # ==================== HELPERS DE SÉRIALISATION ====================

    def _brand_to_dict(self, brand: BrandData) -> Dict:
        return {
            "name": brand.name,
            "country": brand.country,
            "founded_year": brand.founded_year,
            "description": brand.description,
            "logo_url": brand.logo_url,
            "reputation_score": brand.reputation_score,
            "reliability_rating": brand.reliability_rating,
            "quality_rating": brand.quality_rating,
            "innovation_rating": brand.innovation_rating,
            "advantages": brand.advantages,
            "disadvantages": brand.disadvantages,
            "specialties": brand.specialties,
            "popular_models": brand.popular_models,
            "price_range": brand.price_range,
            "market_segment": brand.market_segment,
            "source": brand.source,
            "source_url": brand.source_url
        }

    def _dict_to_brand(self, d: Dict) -> BrandData:
        return BrandData(**d)

    def _model_to_dict(self, model: ModelData) -> Dict:
        return {
            "brand_name": model.brand_name,
            "name": model.name,
            "generation": model.generation,
            "year_start": model.year_start,
            "year_end": model.year_end,
            "is_current": model.is_current,
            "body_type": model.body_type,
            "segment": model.segment,
            "category": model.category,
            "description": model.description,
            "image_url": model.image_url,
            "images": model.images,
            "length": model.length,
            "width": model.width,
            "height": model.height,
            "wheelbase": model.wheelbase,
            "trunk_capacity": model.trunk_capacity,
            "weight": model.weight,
            "seats": model.seats,
            "doors": model.doors,
            "price_new_min": model.price_new_min,
            "price_new_max": model.price_new_max,
            "top_speed": model.top_speed,
            "acceleration_0_100": model.acceleration_0_100,
            "safety_rating": model.safety_rating,
            "pros": model.pros,
            "cons": model.cons,
            "available_engines": model.available_engines,
            "source": model.source,
            "source_url": model.source_url
        }

    def _dict_to_model(self, d: Dict) -> ModelData:
        return ModelData(**d)

    def _engine_to_dict(self, engine: EngineData) -> Dict:
        return {
            "name": engine.name,
            "manufacturer": engine.manufacturer,
            "code": engine.code,
            "fuel_type": engine.fuel_type,
            "engine_type": engine.engine_type,
            "aspiration": engine.aspiration,
            "displacement": engine.displacement,
            "cylinders": engine.cylinders,
            "configuration": engine.configuration,
            "valves": engine.valves,
            "power_hp": engine.power_hp,
            "power_kw": engine.power_kw,
            "torque_nm": engine.torque_nm,
            "top_speed": engine.top_speed,
            "acceleration_0_100": engine.acceleration_0_100,
            "consumption_combined": engine.consumption_combined,
            "co2_emissions": engine.co2_emissions,
            "euro_norm": engine.euro_norm,
            "battery_capacity": engine.battery_capacity,
            "electric_range": engine.electric_range,
            "technologies": engine.technologies,
            "reliability_rating": engine.reliability_rating,
            "maintenance_cost": engine.maintenance_cost,
            "known_issues": engine.known_issues,
            "pros": engine.pros,
            "cons": engine.cons,
            "ideal_for": engine.ideal_for,
            "description": engine.description,
            "applications": engine.applications,
            "source": engine.source
        }

    def _dict_to_engine(self, d: Dict) -> EngineData:
        return EngineData(**d)

    def _transmission_to_dict(self, trans: TransmissionData) -> Dict:
        return {
            "name": trans.name,
            "type": trans.type,
            "gears": trans.gears,
            "technology": trans.technology,
            "manufacturer": trans.manufacturer,
            "description": trans.description,
            "reliability_rating": trans.reliability_rating,
            "maintenance_cost": trans.maintenance_cost,
            "known_issues": trans.known_issues,
            "pros": trans.pros,
            "cons": trans.cons,
            "ideal_for": trans.ideal_for,
            "typical_applications": trans.typical_applications,
            "source": trans.source
        }

    def _dict_to_transmission(self, d: Dict) -> TransmissionData:
        return TransmissionData(**d)

    def get_summary(self) -> str:
        """Retourne un résumé des données collectées"""
        lines = [
            "=" * 50,
            "RÉSUMÉ DE L'ENCYCLOPÉDIE AUTOMOBILE",
            "=" * 50,
            f"Marques: {len(self.brands)}",
            f"Modèles: {len(self.models)}",
            f"Moteurs: {len(self.engines)}",
            f"Transmissions: {len(self.transmissions)}",
            "",
            "TOP 10 MARQUES:",
        ]

        for brand in self.brands[:10]:
            lines.append(f"  - {brand.name} ({brand.country})")

        lines.append("\nMOTEURS PAR TYPE:")
        fuel_counts = {}
        for engine in self.engines:
            fuel_counts[engine.fuel_type] = fuel_counts.get(engine.fuel_type, 0) + 1
        for fuel, count in sorted(fuel_counts.items(), key=lambda x: -x[1]):
            lines.append(f"  - {fuel}: {count}")

        return "\n".join(lines)


async def run_collection():
    """Exécute une collecte complète"""
    collector = EncyclopediaCollector(use_cache=True, cache_dir="./cache")

    stats = await collector.collect_all(
        include_nhtsa=True,
        include_wikidata=True,
        include_autoevolution=False,  # Désactivé car lent
        brands_limit=None  # Toutes les marques
    )

    # Sauvegarder en cache
    collector.save_to_cache()

    # Afficher le résumé
    print(collector.get_summary())

    return collector


if __name__ == "__main__":
    asyncio.run(run_collection())
