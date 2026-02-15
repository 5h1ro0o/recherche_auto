"""
Collecteur Wikidata - Données structurées de Wikipedia
Utilise SPARQL pour requêter les données automobiles

Documentation: https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service
"""

import asyncio
import httpx
from typing import List, Dict, Optional, Any
import logging
import re

from .base import BaseCollector, BrandData, ModelData, EngineData, TransmissionData

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WikidataCollector(BaseCollector):
    """
    Collecteur de données depuis Wikidata via SPARQL

    Avantages:
    - Données vérifiées par la communauté
    - Informations structurées et standardisées
    - Historique des marques et modèles
    - Liens vers Wikipedia pour plus de détails
    """

    SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

    def __init__(self):
        super().__init__("Wikidata")
        self.client = httpx.AsyncClient(
            timeout=60.0,
            headers={
                "User-Agent": "EncyclopediaAutoCollector/1.0 (contact@example.com)",
                "Accept": "application/sparql-results+json"
            }
        )

    async def _sparql_query(self, query: str) -> List[Dict]:
        """Exécute une requête SPARQL sur Wikidata"""
        try:
            response = await self.client.get(
                self.SPARQL_ENDPOINT,
                params={"query": query}
            )
            response.raise_for_status()
            data = response.json()
            return data.get("results", {}).get("bindings", [])
        except httpx.HTTPError as e:
            logger.error(f"Erreur SPARQL: {e}")
            return []

    async def collect_brands(self) -> List[BrandData]:
        """Collecte toutes les marques automobiles depuis Wikidata"""
        logger.info("=== Collecte des marques depuis Wikidata ===")

        # Requête SPARQL pour les constructeurs automobiles
        query = """
        SELECT DISTINCT ?brand ?brandLabel ?countryLabel ?inception ?logo ?description WHERE {
          ?brand wdt:P31/wdt:P279* wd:Q22686;  # Instance de constructeur automobile
                 wdt:P17 ?country.              # Pays d'origine

          OPTIONAL { ?brand wdt:P571 ?inception. }  # Date de fondation
          OPTIONAL { ?brand wdt:P154 ?logo. }       # Logo

          SERVICE wikibase:label {
            bd:serviceParam wikibase:language "fr,en".
          }

          OPTIONAL {
            ?brand schema:description ?description.
            FILTER(LANG(?description) = "fr" || LANG(?description) = "en")
          }
        }
        ORDER BY ?brandLabel
        """

        results = await self._sparql_query(query)
        logger.info(f"Résultats bruts: {len(results)} entrées")

        brands = []
        seen_names = set()

        for row in results:
            name = row.get("brandLabel", {}).get("value", "")
            if not name or name in seen_names:
                continue
            seen_names.add(name)

            country = row.get("countryLabel", {}).get("value", "Inconnu")
            inception = row.get("inception", {}).get("value", "")
            logo = row.get("logo", {}).get("value", "")
            description = row.get("description", {}).get("value", "")

            # Extraire l'année de fondation
            founded_year = None
            if inception:
                match = re.search(r"(\d{4})", inception)
                if match:
                    founded_year = int(match.group(1))

            brand = BrandData(
                name=name,
                country=self._normalize_country(country),
                founded_year=founded_year,
                logo_url=logo if logo else None,
                description=description if description else f"Constructeur automobile {name}",
                source="Wikidata",
                source_url=row.get("brand", {}).get("value", "")
            )
            brands.append(brand)

        logger.info(f"✓ {len(brands)} marques collectées depuis Wikidata")
        return brands

    async def collect_models(self, brand_name: str) -> List[ModelData]:
        """Collecte tous les modèles pour une marque depuis Wikidata"""
        logger.info(f"Collecte des modèles Wikidata pour {brand_name}...")

        # Requête pour trouver les modèles d'une marque
        query = f"""
        SELECT DISTINCT ?model ?modelLabel ?inception ?discontinued ?bodyTypeLabel ?image WHERE {{
          ?brand rdfs:label "{brand_name}"@fr.
          ?model wdt:P176 ?brand;       # Fabriqué par
                 wdt:P31/wdt:P279* wd:Q3231690.  # Instance de modèle automobile

          OPTIONAL {{ ?model wdt:P571 ?inception. }}
          OPTIONAL {{ ?model wdt:P2669 ?discontinued. }}
          OPTIONAL {{ ?model wdt:P1876 ?bodyType. }}
          OPTIONAL {{ ?model wdt:P18 ?image. }}

          SERVICE wikibase:label {{
            bd:serviceParam wikibase:language "fr,en".
          }}
        }}
        ORDER BY ?modelLabel
        LIMIT 500
        """

        results = await self._sparql_query(query)

        # Si pas de résultats en français, essayer en anglais
        if not results:
            query = query.replace(f'"{brand_name}"@fr', f'"{brand_name}"@en')
            results = await self._sparql_query(query)

        models = []
        seen_names = set()

        for row in results:
            name = row.get("modelLabel", {}).get("value", "")
            if not name or name in seen_names:
                continue
            seen_names.add(name)

            inception = row.get("inception", {}).get("value", "")
            discontinued = row.get("discontinued", {}).get("value", "")
            body_type = row.get("bodyTypeLabel", {}).get("value", "")
            image = row.get("image", {}).get("value", "")

            # Extraire les années
            year_start = None
            year_end = None
            if inception:
                match = re.search(r"(\d{4})", inception)
                if match:
                    year_start = int(match.group(1))
            if discontinued:
                match = re.search(r"(\d{4})", discontinued)
                if match:
                    year_end = int(match.group(1))

            model = ModelData(
                brand_name=brand_name,
                name=name,
                year_start=year_start,
                year_end=year_end,
                is_current=year_end is None and year_start and year_start >= 2015,
                body_type=body_type if body_type else None,
                image_url=image if image else None,
                source="Wikidata",
                source_url=row.get("model", {}).get("value", "")
            )
            models.append(model)

        logger.info(f"✓ {len(models)} modèles collectés pour {brand_name}")
        return models

    async def collect_all_car_models(self, limit: int = 5000) -> List[ModelData]:
        """Collecte tous les modèles automobiles"""
        logger.info("=== Collecte de tous les modèles depuis Wikidata ===")

        query = f"""
        SELECT DISTINCT ?model ?modelLabel ?brandLabel ?inception ?discontinued
                        ?bodyTypeLabel ?image ?countryLabel WHERE {{
          ?model wdt:P31/wdt:P279* wd:Q3231690;  # Modèle automobile
                 wdt:P176 ?brand.                 # Fabriqué par

          OPTIONAL {{ ?model wdt:P571 ?inception. }}
          OPTIONAL {{ ?model wdt:P2669 ?discontinued. }}
          OPTIONAL {{ ?model wdt:P1876 ?bodyType. }}
          OPTIONAL {{ ?model wdt:P18 ?image. }}
          OPTIONAL {{ ?brand wdt:P17 ?country. }}

          SERVICE wikibase:label {{
            bd:serviceParam wikibase:language "fr,en".
          }}
        }}
        ORDER BY ?brandLabel ?modelLabel
        LIMIT {limit}
        """

        results = await self._sparql_query(query)
        logger.info(f"Résultats bruts: {len(results)} modèles")

        models = []
        seen = set()

        for row in results:
            brand_name = row.get("brandLabel", {}).get("value", "")
            model_name = row.get("modelLabel", {}).get("value", "")

            key = f"{brand_name}_{model_name}"
            if not model_name or key in seen:
                continue
            seen.add(key)

            inception = row.get("inception", {}).get("value", "")
            discontinued = row.get("discontinued", {}).get("value", "")
            body_type = row.get("bodyTypeLabel", {}).get("value", "")
            image = row.get("image", {}).get("value", "")

            # Extraire les années
            year_start = None
            year_end = None
            if inception:
                match = re.search(r"(\d{4})", inception)
                if match:
                    year_start = int(match.group(1))
            if discontinued:
                match = re.search(r"(\d{4})", discontinued)
                if match:
                    year_end = int(match.group(1))

            model = ModelData(
                brand_name=brand_name,
                name=model_name,
                year_start=year_start,
                year_end=year_end,
                is_current=year_end is None and year_start and year_start >= 2015,
                body_type=body_type if body_type else None,
                image_url=image if image else None,
                source="Wikidata",
                source_url=row.get("model", {}).get("value", "")
            )
            models.append(model)

        logger.info(f"✓ {len(models)} modèles collectés depuis Wikidata")
        return models

    async def collect_engines(self) -> List[EngineData]:
        """Collecte les moteurs automobiles depuis Wikidata"""
        logger.info("=== Collecte des moteurs depuis Wikidata ===")

        query = """
        SELECT DISTINCT ?engine ?engineLabel ?manufacturerLabel ?displacement
                        ?power ?configuration ?fuelTypeLabel WHERE {
          ?engine wdt:P31/wdt:P279* wd:Q12757;  # Moteur
                  wdt:P176 ?manufacturer.        # Fabriqué par

          # Filtrer pour les moteurs automobiles
          {
            ?engine wdt:P366 wd:Q1420.  # Utilisé pour: automobile
          } UNION {
            ?engine wdt:P31 wd:Q1494197.  # Moteur à combustion interne
          }

          OPTIONAL { ?engine wdt:P2669 ?displacement. }
          OPTIONAL { ?engine wdt:P2386 ?power. }
          OPTIONAL { ?engine wdt:P1535 ?fuelType. }

          SERVICE wikibase:label {
            bd:serviceParam wikibase:language "fr,en".
          }
        }
        LIMIT 2000
        """

        results = await self._sparql_query(query)

        engines = []
        seen_names = set()

        for row in results:
            name = row.get("engineLabel", {}).get("value", "")
            if not name or name in seen_names:
                continue
            seen_names.add(name)

            manufacturer = row.get("manufacturerLabel", {}).get("value", "")
            displacement = row.get("displacement", {}).get("value", "")
            power = row.get("power", {}).get("value", "")
            fuel_type = row.get("fuelTypeLabel", {}).get("value", "Essence")

            # Parser la cylindrée
            displacement_cc = None
            if displacement:
                try:
                    displacement_cc = int(float(displacement))
                except:
                    pass

            # Parser la puissance
            power_hp = None
            if power:
                try:
                    # Convertir kW en HP si nécessaire
                    power_val = float(power)
                    power_hp = int(power_val * 1.36) if power_val < 500 else int(power_val)
                except:
                    pass

            engine = EngineData(
                name=name,
                manufacturer=manufacturer,
                fuel_type=self._normalize_fuel_type(fuel_type),
                displacement=displacement_cc,
                power_hp=power_hp,
                source="Wikidata",
                source_url=row.get("engine", {}).get("value", "")
            )
            engines.append(engine)

        logger.info(f"✓ {len(engines)} moteurs collectés depuis Wikidata")
        return engines

    async def get_brand_details(self, brand_name: str) -> Optional[BrandData]:
        """Récupère les détails complets d'une marque"""
        query = f"""
        SELECT ?brand ?brandLabel ?countryLabel ?inception ?logo ?website
               ?description ?parentLabel ?employeeCount WHERE {{
          ?brand rdfs:label "{brand_name}"@fr.
          ?brand wdt:P31/wdt:P279* wd:Q22686.

          OPTIONAL {{ ?brand wdt:P17 ?country. }}
          OPTIONAL {{ ?brand wdt:P571 ?inception. }}
          OPTIONAL {{ ?brand wdt:P154 ?logo. }}
          OPTIONAL {{ ?brand wdt:P856 ?website. }}
          OPTIONAL {{ ?brand wdt:P749 ?parent. }}
          OPTIONAL {{ ?brand wdt:P1128 ?employeeCount. }}

          SERVICE wikibase:label {{
            bd:serviceParam wikibase:language "fr,en".
          }}

          OPTIONAL {{
            ?brand schema:description ?description.
            FILTER(LANG(?description) = "fr")
          }}
        }}
        LIMIT 1
        """

        results = await self._sparql_query(query)

        # Essayer en anglais si pas de résultats
        if not results:
            query = query.replace(f'"{brand_name}"@fr', f'"{brand_name}"@en')
            results = await self._sparql_query(query)

        if not results:
            return None

        row = results[0]
        inception = row.get("inception", {}).get("value", "")
        founded_year = None
        if inception:
            match = re.search(r"(\d{4})", inception)
            if match:
                founded_year = int(match.group(1))

        return BrandData(
            name=brand_name,
            country=self._normalize_country(row.get("countryLabel", {}).get("value", "Inconnu")),
            founded_year=founded_year,
            logo_url=row.get("logo", {}).get("value"),
            description=row.get("description", {}).get("value"),
            source="Wikidata",
            source_url=row.get("brand", {}).get("value", "")
        )

    def _normalize_country(self, country: str) -> str:
        """Normalise le nom du pays"""
        country_mapping = {
            "United States of America": "États-Unis",
            "United States": "États-Unis",
            "United Kingdom": "Royaume-Uni",
            "People's Republic of China": "Chine",
            "South Korea": "Corée du Sud",
            "Republic of Korea": "Corée du Sud",
            "Czech Republic": "République tchèque",
            "Czechia": "République tchèque",
        }
        return country_mapping.get(country, country)

    def _normalize_fuel_type(self, fuel_type: str) -> str:
        """Normalise le type de carburant"""
        fuel_mapping = {
            "gasoline": "Essence",
            "petrol": "Essence",
            "diesel fuel": "Diesel",
            "diesel": "Diesel",
            "electric": "Électrique",
            "electricity": "Électrique",
            "hybrid": "Hybride",
            "hydrogen": "Hydrogène",
            "lpg": "GPL",
            "natural gas": "GNV",
        }
        return fuel_mapping.get(fuel_type.lower(), fuel_type)

    async def close(self):
        """Ferme le client HTTP"""
        await self.client.aclose()


async def test_wikidata():
    """Test du collecteur Wikidata"""
    collector = WikidataCollector()

    try:
        # Test: récupérer les marques
        brands = await collector.collect_brands()
        print(f"\nMarques trouvées: {len(brands)}")
        for b in brands[:10]:
            print(f"  - {b.name} ({b.country}, {b.founded_year})")

        # Test: récupérer les modèles Toyota
        models = await collector.collect_models("Toyota")
        print(f"\nModèles Toyota: {len(models)}")
        for m in models[:10]:
            print(f"  - {m.name} ({m.year_start}-{m.year_end or 'présent'})")

        # Test: détails d'une marque
        brand = await collector.get_brand_details("Renault")
        if brand:
            print(f"\nDétails Renault: {brand.country}, fondée en {brand.founded_year}")

    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(test_wikidata())
