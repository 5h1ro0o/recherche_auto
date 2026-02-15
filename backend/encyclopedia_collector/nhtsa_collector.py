"""
Collecteur NHTSA (National Highway Traffic Safety Administration)
API officielle du gouvernement américain pour les données automobiles

Documentation: https://vpic.nhtsa.dot.gov/api/
"""

import asyncio
import httpx
from typing import List, Dict, Optional, Any
from datetime import datetime
import logging

from .base import BaseCollector, BrandData, ModelData, EngineData

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class NHTSACollector(BaseCollector):
    """
    Collecteur de données depuis l'API NHTSA (vPIC)

    L'API vPIC (Vehicle Product Information Catalog) fournit:
    - Liste complète des constructeurs
    - Tous les modèles par marque et année
    - Spécifications techniques des véhicules
    - Types de carburant, transmissions, etc.
    """

    BASE_URL = "https://vpic.nhtsa.dot.gov/api/vehicles"

    def __init__(self):
        super().__init__("NHTSA")
        self.client = httpx.AsyncClient(timeout=30.0)

    async def _request(self, endpoint: str, params: Dict = None) -> Dict:
        """Effectue une requête à l'API NHTSA"""
        url = f"{self.BASE_URL}/{endpoint}"
        if params is None:
            params = {}
        params["format"] = "json"

        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Erreur NHTSA API: {e}")
            return {"Results": []}

    async def get_all_makes(self) -> List[Dict]:
        """Récupère toutes les marques automobiles"""
        logger.info("Récupération de toutes les marques depuis NHTSA...")
        data = await self._request("GetAllMakes")
        makes = data.get("Results", [])
        logger.info(f"✓ {len(makes)} marques trouvées")
        return makes

    async def get_makes_for_vehicle_type(self, vehicle_type: str = "Passenger Car") -> List[Dict]:
        """Récupère les marques pour un type de véhicule"""
        data = await self._request(f"GetMakesForVehicleType/{vehicle_type}")
        return data.get("Results", [])

    async def get_models_for_make(self, make_name: str) -> List[Dict]:
        """Récupère tous les modèles pour une marque"""
        data = await self._request(f"GetModelsForMake/{make_name}")
        return data.get("Results", [])

    async def get_models_for_make_year(self, make_name: str, year: int) -> List[Dict]:
        """Récupère les modèles pour une marque et une année"""
        data = await self._request(f"GetModelsForMakeYear/make/{make_name}/modelyear/{year}")
        return data.get("Results", [])

    async def decode_vin(self, vin: str) -> Dict:
        """Décode un VIN pour obtenir les spécifications"""
        data = await self._request(f"DecodeVin/{vin}")
        return data.get("Results", [])

    async def get_vehicle_types_for_make(self, make_name: str) -> List[Dict]:
        """Récupère les types de véhicules pour une marque"""
        data = await self._request(f"GetVehicleTypesForMake/{make_name}")
        return data.get("Results", [])

    async def get_manufacturer_details(self, manufacturer: str) -> List[Dict]:
        """Récupère les détails d'un constructeur"""
        data = await self._request(f"GetManufacturerDetails/{manufacturer}")
        return data.get("Results", [])

    async def collect_brands(self) -> List[BrandData]:
        """Collecte toutes les marques avec leurs informations"""
        logger.info("=== Collecte des marques NHTSA ===")

        # Récupérer toutes les marques
        all_makes = await self.get_all_makes()

        # Filtrer les marques de voitures (exclure motos, camions, etc.)
        car_makes = await self.get_makes_for_vehicle_type("Passenger Car")
        car_make_ids = {m.get("MakeId") for m in car_makes}

        brands = []
        processed = 0

        for make in all_makes:
            make_id = make.get("Make_ID")
            make_name = make.get("Make_Name", "").strip()

            if not make_name:
                continue

            # Filtrer pour n'avoir que les voitures
            if make_id not in car_make_ids:
                continue

            # Récupérer les détails du constructeur
            details = await self.get_manufacturer_details(make_name)
            manufacturer_info = details[0] if details else {}

            # Déterminer le pays d'origine
            country = self._extract_country(manufacturer_info)

            # Créer l'objet BrandData
            brand = BrandData(
                name=make_name,
                country=country,
                description=manufacturer_info.get("Mfr_CommonName") or f"Constructeur automobile {make_name}",
                source="NHTSA",
                source_url=f"https://vpic.nhtsa.dot.gov/api/vehicles/GetManufacturerDetails/{make_name}?format=json"
            )

            brands.append(brand)
            processed += 1

            if processed % 50 == 0:
                logger.info(f"  Progression: {processed} marques traitées...")

            # Petite pause pour ne pas surcharger l'API
            await asyncio.sleep(0.1)

        logger.info(f"✓ {len(brands)} marques collectées depuis NHTSA")
        return brands

    async def collect_models(self, brand_name: str) -> List[ModelData]:
        """Collecte tous les modèles pour une marque"""
        logger.info(f"Collecte des modèles pour {brand_name}...")

        models = []
        current_year = datetime.now().year

        # Récupérer les modèles de base
        base_models = await self.get_models_for_make(brand_name)

        for model_info in base_models:
            model_name = model_info.get("Model_Name", "").strip()
            if not model_name:
                continue

            # Collecter les années de production
            years_found = []
            for year in range(1990, current_year + 2):
                year_models = await self.get_models_for_make_year(brand_name, year)
                if any(m.get("Model_Name") == model_name for m in year_models):
                    years_found.append(year)
                await asyncio.sleep(0.05)  # Respecter les limites de l'API

            year_start = min(years_found) if years_found else None
            year_end = max(years_found) if years_found else None
            is_current = year_end and year_end >= current_year

            model = ModelData(
                brand_name=brand_name,
                name=model_name,
                year_start=year_start,
                year_end=year_end if not is_current else None,
                is_current=is_current,
                source="NHTSA",
                source_url=f"https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/{brand_name}?format=json"
            )

            models.append(model)

        logger.info(f"✓ {len(models)} modèles collectés pour {brand_name}")
        return models

    async def collect_all_models_fast(self, brand_names: List[str], start_year: int = 2000) -> List[ModelData]:
        """
        Collecte rapide de tous les modèles pour plusieurs marques
        Optimisé pour la performance
        """
        logger.info(f"=== Collecte rapide des modèles pour {len(brand_names)} marques ===")

        all_models = []
        current_year = datetime.now().year

        for brand_name in brand_names:
            # Récupérer tous les modèles de base pour cette marque
            base_models = await self.get_models_for_make(brand_name)

            model_names_seen = set()
            for model_info in base_models:
                model_name = model_info.get("Model_Name", "").strip()
                if not model_name or model_name in model_names_seen:
                    continue
                model_names_seen.add(model_name)

                model = ModelData(
                    brand_name=brand_name,
                    name=model_name,
                    source="NHTSA"
                )
                all_models.append(model)

            logger.info(f"  ✓ {brand_name}: {len(model_names_seen)} modèles")
            await asyncio.sleep(0.1)

        logger.info(f"✓ Total: {len(all_models)} modèles collectés")
        return all_models

    def _extract_country(self, manufacturer_info: Dict) -> str:
        """Extrait le pays d'origine depuis les infos constructeur"""
        country = manufacturer_info.get("Country", "")
        if country:
            return country

        # Mapping manuel pour les pays courants
        country_mapping = {
            "UNITED STATES": "États-Unis",
            "USA": "États-Unis",
            "GERMANY": "Allemagne",
            "JAPAN": "Japon",
            "KOREA": "Corée du Sud",
            "SOUTH KOREA": "Corée du Sud",
            "FRANCE": "France",
            "ITALY": "Italie",
            "UNITED KINGDOM": "Royaume-Uni",
            "UK": "Royaume-Uni",
            "SWEDEN": "Suède",
            "SPAIN": "Espagne",
            "CZECH REPUBLIC": "République tchèque",
            "ROMANIA": "Roumanie",
            "CHINA": "Chine",
        }

        for key, value in country_mapping.items():
            if key in str(manufacturer_info).upper():
                return value

        return "Inconnu"

    async def close(self):
        """Ferme le client HTTP"""
        await self.client.aclose()


# Marques principales avec leurs pays (données vérifiées)
MAJOR_BRANDS_COUNTRIES = {
    # France
    "Renault": "France", "Peugeot": "France", "Citroën": "France",
    "DS": "France", "Alpine": "France", "Bugatti": "France",

    # Allemagne
    "Volkswagen": "Allemagne", "Audi": "Allemagne", "BMW": "Allemagne",
    "Mercedes-Benz": "Allemagne", "Porsche": "Allemagne", "Opel": "Allemagne",
    "Smart": "Allemagne", "Mini": "Allemagne",

    # Italie
    "Fiat": "Italie", "Alfa Romeo": "Italie", "Lancia": "Italie",
    "Ferrari": "Italie", "Lamborghini": "Italie", "Maserati": "Italie",

    # Japon
    "Toyota": "Japon", "Lexus": "Japon", "Honda": "Japon", "Acura": "Japon",
    "Nissan": "Japon", "Infiniti": "Japon", "Mazda": "Japon",
    "Mitsubishi": "Japon", "Subaru": "Japon", "Suzuki": "Japon",
    "Daihatsu": "Japon", "Isuzu": "Japon",

    # Corée du Sud
    "Hyundai": "Corée du Sud", "Kia": "Corée du Sud", "Genesis": "Corée du Sud",

    # États-Unis
    "Ford": "États-Unis", "Chevrolet": "États-Unis", "GMC": "États-Unis",
    "Dodge": "États-Unis", "Jeep": "États-Unis", "RAM": "États-Unis",
    "Chrysler": "États-Unis", "Buick": "États-Unis", "Cadillac": "États-Unis",
    "Lincoln": "États-Unis", "Tesla": "États-Unis", "Rivian": "États-Unis",
    "Lucid": "États-Unis",

    # Royaume-Uni
    "Land Rover": "Royaume-Uni", "Jaguar": "Royaume-Uni",
    "Aston Martin": "Royaume-Uni", "Bentley": "Royaume-Uni",
    "Rolls-Royce": "Royaume-Uni", "McLaren": "Royaume-Uni",
    "Lotus": "Royaume-Uni",

    # Suède
    "Volvo": "Suède", "Polestar": "Suède", "Koenigsegg": "Suède",

    # Espagne
    "SEAT": "Espagne", "Cupra": "Espagne",

    # Autres Europe
    "Skoda": "République tchèque", "Dacia": "Roumanie",

    # Chine
    "BYD": "Chine", "Geely": "Chine", "NIO": "Chine", "MG": "Chine",
    "Great Wall": "Chine", "Chery": "Chine", "XPeng": "Chine",
    "Li Auto": "Chine", "Lynk & Co": "Chine",

    # Inde
    "Tata": "Inde", "Mahindra": "Inde",
}


async def test_nhtsa():
    """Test du collecteur NHTSA"""
    collector = NHTSACollector()

    try:
        # Test: récupérer toutes les marques
        makes = await collector.get_all_makes()
        print(f"\nTotal marques NHTSA: {len(makes)}")

        # Test: récupérer les marques de voitures
        car_makes = await collector.get_makes_for_vehicle_type("Passenger Car")
        print(f"Marques de voitures: {len(car_makes)}")

        # Test: récupérer les modèles Toyota
        toyota_models = await collector.get_models_for_make("Toyota")
        print(f"\nModèles Toyota: {len(toyota_models)}")
        for m in toyota_models[:10]:
            print(f"  - {m.get('Model_Name')}")

        # Test: détails constructeur
        details = await collector.get_manufacturer_details("Toyota")
        if details:
            print(f"\nDétails Toyota: {details[0].get('Mfr_Name', 'N/A')}")

    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(test_nhtsa())
