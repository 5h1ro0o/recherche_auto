"""
Scraper AutoEvolution - Spécifications techniques détaillées
AutoEvolution est l'un des sites les plus complets pour les specs automobiles

Site: https://www.autoevolution.com/
"""

import asyncio
import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Optional, Any, Tuple
import logging
import re
from urllib.parse import urljoin, quote

from .base import (
    BaseCollector, BrandData, ModelData, EngineData,
    TransmissionData, ReviewData
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AutoEvolutionScraper(BaseCollector):
    """
    Scraper pour AutoEvolution.com

    Données disponibles:
    - Liste complète des marques avec logos
    - Tous les modèles avec générations
    - Spécifications techniques très détaillées
    - Photos haute qualité
    - Avis et notes
    """

    BASE_URL = "https://www.autoevolution.com"
    CARS_URL = f"{BASE_URL}/cars/"

    def __init__(self):
        super().__init__("AutoEvolution")
        self.client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )
        self._request_count = 0
        self._last_request_time = 0

    async def _get_page(self, url: str) -> Optional[BeautifulSoup]:
        """Récupère et parse une page HTML avec rate limiting"""
        import time

        # Rate limiting: max 1 requête par seconde
        current_time = time.time()
        if current_time - self._last_request_time < 1.0:
            await asyncio.sleep(1.0 - (current_time - self._last_request_time))

        try:
            response = await self.client.get(url)
            response.raise_for_status()
            self._request_count += 1
            self._last_request_time = time.time()

            if self._request_count % 50 == 0:
                logger.info(f"  [{self._request_count} requêtes effectuées]")

            return BeautifulSoup(response.text, "html.parser")
        except httpx.HTTPError as e:
            logger.error(f"Erreur HTTP pour {url}: {e}")
            return None

    async def collect_brands(self) -> List[BrandData]:
        """Collecte toutes les marques depuis la page principale"""
        logger.info("=== Collecte des marques depuis AutoEvolution ===")

        soup = await self._get_page(self.CARS_URL)
        if not soup:
            return []

        brands = []

        # Trouver tous les liens de marques
        brand_links = soup.select("div.carman a.col2width")

        if not brand_links:
            # Alternative: chercher dans la structure différente
            brand_links = soup.select("a[href*='/cars/'][href$='.html']")

        for link in brand_links:
            name = link.get_text(strip=True)
            href = link.get("href", "")

            if not name or not href:
                continue

            # Extraire le logo si présent
            logo_img = link.find("img")
            logo_url = logo_img.get("src") if logo_img else None
            if logo_url and not logo_url.startswith("http"):
                logo_url = urljoin(self.BASE_URL, logo_url)

            brand = BrandData(
                name=name,
                country=self._guess_country(name),
                logo_url=logo_url,
                source="AutoEvolution",
                source_url=urljoin(self.BASE_URL, href)
            )
            brands.append(brand)

        logger.info(f"✓ {len(brands)} marques trouvées sur AutoEvolution")
        return brands

    async def get_brand_models(self, brand_url: str) -> List[Dict]:
        """Récupère la liste des modèles pour une marque"""
        soup = await self._get_page(brand_url)
        if not soup:
            return []

        models = []

        # Chercher les liens de modèles
        model_cards = soup.select("div.carmod a")

        for card in model_cards:
            name = card.get_text(strip=True)
            href = card.get("href", "")

            if not name or not href or "#" in href:
                continue

            # Image du modèle
            img = card.find("img")
            image_url = img.get("src") if img else None
            if image_url and not image_url.startswith("http"):
                image_url = urljoin(self.BASE_URL, image_url)

            models.append({
                "name": name,
                "url": urljoin(self.BASE_URL, href),
                "image_url": image_url
            })

        return models

    async def get_model_generations(self, model_url: str) -> List[Dict]:
        """Récupère les différentes générations d'un modèle"""
        soup = await self._get_page(model_url)
        if not soup:
            return []

        generations = []

        # Chercher les générations
        gen_items = soup.select("div.sbox a.fl")

        for item in gen_items:
            href = item.get("href", "")
            text = item.get_text(strip=True)

            # Extraire les années
            years_match = re.search(r"(\d{4})\s*[-–]\s*(\d{4}|Present|present)", text)
            year_start = None
            year_end = None
            is_current = False

            if years_match:
                year_start = int(years_match.group(1))
                year_end_str = years_match.group(2)
                if year_end_str.lower() == "present":
                    is_current = True
                else:
                    year_end = int(year_end_str)

            # Image
            img = item.find("img")
            image_url = img.get("src") if img else None

            generations.append({
                "name": text,
                "url": urljoin(self.BASE_URL, href),
                "year_start": year_start,
                "year_end": year_end,
                "is_current": is_current,
                "image_url": image_url
            })

        return generations

    async def get_model_specs(self, generation_url: str) -> Dict[str, Any]:
        """Récupère les spécifications détaillées d'une génération"""
        soup = await self._get_page(generation_url)
        if not soup:
            return {}

        specs = {
            "engines": [],
            "dimensions": {},
            "performance": {},
            "features": [],
            "description": "",
            "images": []
        }

        # Description
        desc_elem = soup.select_one("div.bcontent p")
        if desc_elem:
            specs["description"] = desc_elem.get_text(strip=True)

        # Images
        images = soup.select("div.gallery img, div.sbox img")
        for img in images:
            src = img.get("src") or img.get("data-src")
            if src:
                specs["images"].append(urljoin(self.BASE_URL, src))

        # Tableau de spécifications
        spec_tables = soup.select("table.techdata, div.techdata table")

        for table in spec_tables:
            rows = table.select("tr")
            for row in rows:
                cells = row.select("td, th")
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True).lower()
                    value = cells[1].get_text(strip=True)

                    # Parser les dimensions
                    if "length" in key or "longueur" in key:
                        specs["dimensions"]["length"] = self._parse_dimension(value)
                    elif "width" in key or "largeur" in key:
                        specs["dimensions"]["width"] = self._parse_dimension(value)
                    elif "height" in key or "hauteur" in key:
                        specs["dimensions"]["height"] = self._parse_dimension(value)
                    elif "wheelbase" in key or "empattement" in key:
                        specs["dimensions"]["wheelbase"] = self._parse_dimension(value)
                    elif "trunk" in key or "coffre" in key or "cargo" in key:
                        specs["dimensions"]["trunk_capacity"] = self._parse_dimension(value)
                    elif "weight" in key or "poids" in key:
                        specs["dimensions"]["weight"] = self._parse_dimension(value)

                    # Performances
                    elif "top speed" in key or "vitesse max" in key:
                        specs["performance"]["top_speed"] = self._parse_number(value)
                    elif "0-100" in key or "0-60" in key or "acceleration" in key:
                        specs["performance"]["acceleration_0_100"] = value

        # Chercher les motorisations disponibles
        engine_links = soup.select("a[href*='engine'], a[href*='specs']")
        for link in engine_links:
            engine_name = link.get_text(strip=True)
            if engine_name and re.search(r"\d+\.\d+|TSI|TDI|HDI|dCi|eTSI|TFSI", engine_name, re.I):
                specs["engines"].append(engine_name)

        return specs

    async def collect_models(self, brand_name: str) -> List[ModelData]:
        """Collecte tous les modèles pour une marque"""
        logger.info(f"Collecte des modèles AutoEvolution pour {brand_name}...")

        # Construire l'URL de la marque
        brand_slug = brand_name.lower().replace(" ", "-").replace(".", "")
        brand_url = f"{self.CARS_URL}{quote(brand_slug)}.html"

        model_list = await self.get_brand_models(brand_url)
        models = []

        for model_info in model_list[:50]:  # Limiter pour les tests
            model_name = model_info["name"]
            model_url = model_info["url"]

            # Récupérer les générations
            generations = await self.get_model_generations(model_url)

            if not generations:
                # Pas de générations, créer un modèle simple
                model = ModelData(
                    brand_name=brand_name,
                    name=model_name,
                    image_url=model_info.get("image_url"),
                    source="AutoEvolution",
                    source_url=model_url
                )
                models.append(model)
            else:
                # Créer un modèle par génération
                for gen in generations:
                    # Récupérer les specs détaillées
                    specs = await self.get_model_specs(gen["url"])

                    model = ModelData(
                        brand_name=brand_name,
                        name=model_name,
                        generation=gen["name"],
                        year_start=gen.get("year_start"),
                        year_end=gen.get("year_end"),
                        is_current=gen.get("is_current", False),
                        image_url=gen.get("image_url"),
                        images=specs.get("images", []),
                        description=specs.get("description", ""),
                        length=specs.get("dimensions", {}).get("length"),
                        width=specs.get("dimensions", {}).get("width"),
                        height=specs.get("dimensions", {}).get("height"),
                        wheelbase=specs.get("dimensions", {}).get("wheelbase"),
                        trunk_capacity=specs.get("dimensions", {}).get("trunk_capacity"),
                        weight=specs.get("dimensions", {}).get("weight"),
                        top_speed=specs.get("performance", {}).get("top_speed"),
                        acceleration_0_100=specs.get("performance", {}).get("acceleration_0_100"),
                        available_engines=specs.get("engines", []),
                        source="AutoEvolution",
                        source_url=gen["url"]
                    )
                    models.append(model)

            await asyncio.sleep(0.5)  # Respecter le rate limiting

        logger.info(f"✓ {len(models)} modèles/générations collectés pour {brand_name}")
        return models

    async def collect_all_brands_with_models(self, max_models_per_brand: int = 20) -> Tuple[List[BrandData], List[ModelData]]:
        """Collecte toutes les marques avec leurs modèles principaux"""
        logger.info("=== Collecte complète AutoEvolution ===")

        brands = await self.collect_brands()
        all_models = []

        for brand in brands[:30]:  # Limiter pour les tests
            try:
                models = await self.collect_models(brand.name)
                all_models.extend(models[:max_models_per_brand])
                logger.info(f"  ✓ {brand.name}: {len(models)} modèles")
            except Exception as e:
                logger.error(f"  ✗ Erreur pour {brand.name}: {e}")

            await asyncio.sleep(1)  # Pause entre marques

        return brands, all_models

    def _guess_country(self, brand_name: str) -> str:
        """Devine le pays d'origine d'une marque"""
        countries = {
            # France
            "Renault": "France", "Peugeot": "France", "Citroën": "France",
            "Citroen": "France", "DS": "France", "Alpine": "France", "Bugatti": "France",

            # Allemagne
            "Volkswagen": "Allemagne", "VW": "Allemagne", "Audi": "Allemagne",
            "BMW": "Allemagne", "Mercedes": "Allemagne", "Mercedes-Benz": "Allemagne",
            "Porsche": "Allemagne", "Opel": "Allemagne", "Smart": "Allemagne",

            # Italie
            "Fiat": "Italie", "Alfa Romeo": "Italie", "Lancia": "Italie",
            "Ferrari": "Italie", "Lamborghini": "Italie", "Maserati": "Italie",
            "Pagani": "Italie",

            # Japon
            "Toyota": "Japon", "Lexus": "Japon", "Honda": "Japon", "Acura": "Japon",
            "Nissan": "Japon", "Infiniti": "Japon", "Mazda": "Japon",
            "Mitsubishi": "Japon", "Subaru": "Japon", "Suzuki": "Japon",
            "Daihatsu": "Japon",

            # Corée
            "Hyundai": "Corée du Sud", "Kia": "Corée du Sud", "Genesis": "Corée du Sud",

            # USA
            "Ford": "États-Unis", "Chevrolet": "États-Unis", "Dodge": "États-Unis",
            "Jeep": "États-Unis", "RAM": "États-Unis", "Chrysler": "États-Unis",
            "Buick": "États-Unis", "Cadillac": "États-Unis", "GMC": "États-Unis",
            "Lincoln": "États-Unis", "Tesla": "États-Unis",

            # UK
            "Land Rover": "Royaume-Uni", "Jaguar": "Royaume-Uni",
            "Aston Martin": "Royaume-Uni", "Bentley": "Royaume-Uni",
            "Rolls-Royce": "Royaume-Uni", "McLaren": "Royaume-Uni",
            "Lotus": "Royaume-Uni", "MINI": "Royaume-Uni", "Mini": "Royaume-Uni",

            # Suède
            "Volvo": "Suède", "Polestar": "Suède", "Koenigsegg": "Suède",

            # Autres
            "SEAT": "Espagne", "Cupra": "Espagne",
            "Skoda": "République tchèque", "Škoda": "République tchèque",
            "Dacia": "Roumanie",
            "BYD": "Chine", "Geely": "Chine", "NIO": "Chine", "MG": "Chine",
        }

        # Recherche exacte
        if brand_name in countries:
            return countries[brand_name]

        # Recherche partielle
        for key, value in countries.items():
            if key.lower() in brand_name.lower():
                return value

        return "Inconnu"

    def _parse_dimension(self, value: str) -> Optional[int]:
        """Parse une dimension en mm"""
        match = re.search(r"(\d[\d\s,.]*)", value)
        if match:
            num_str = match.group(1).replace(" ", "").replace(",", "")
            try:
                return int(float(num_str))
            except:
                pass
        return None

    def _parse_number(self, value: str) -> Optional[int]:
        """Parse un nombre"""
        match = re.search(r"(\d+)", value)
        if match:
            return int(match.group(1))
        return None

    async def close(self):
        """Ferme le client HTTP"""
        await self.client.aclose()


async def test_autoevolution():
    """Test du scraper AutoEvolution"""
    scraper = AutoEvolutionScraper()

    try:
        # Test: récupérer les marques
        brands = await scraper.collect_brands()
        print(f"\nMarques trouvées: {len(brands)}")
        for b in brands[:10]:
            print(f"  - {b.name} ({b.country})")

        # Test: récupérer les modèles d'une marque
        if brands:
            models = await scraper.collect_models("Toyota")
            print(f"\nModèles Toyota: {len(models)}")
            for m in models[:5]:
                print(f"  - {m.name} {m.generation or ''} ({m.year_start}-{m.year_end or 'présent'})")
                if m.length:
                    print(f"    Dimensions: {m.length}x{m.width}x{m.height} mm")

    finally:
        await scraper.close()


if __name__ == "__main__":
    asyncio.run(test_autoevolution())
