"""
Classes de base et structures de données pour le collecteur d'encyclopédie
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime
import hashlib


@dataclass
class BrandData:
    """Données d'une marque automobile"""
    name: str
    country: str
    founded_year: Optional[int] = None
    description: Optional[str] = None
    logo_url: Optional[str] = None

    # Notes et évaluations
    reputation_score: Optional[int] = None  # Sur 100
    reliability_rating: Optional[int] = None  # Sur 5
    quality_rating: Optional[int] = None  # Sur 5
    innovation_rating: Optional[int] = None  # Sur 5

    # Caractéristiques
    advantages: List[str] = field(default_factory=list)
    disadvantages: List[str] = field(default_factory=list)
    specialties: List[str] = field(default_factory=list)
    popular_models: List[str] = field(default_factory=list)
    price_range: Optional[str] = None
    market_segment: Optional[str] = None

    # Métadonnées
    source: Optional[str] = None
    source_url: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def get_id(self) -> str:
        """Génère un ID unique basé sur le nom"""
        return hashlib.md5(self.name.lower().encode()).hexdigest()[:16]


@dataclass
class ModelData:
    """Données d'un modèle de voiture"""
    brand_name: str
    name: str
    generation: Optional[str] = None

    # Période de production
    year_start: Optional[int] = None
    year_end: Optional[int] = None
    is_current: bool = False

    # Catégorie
    body_type: Optional[str] = None
    segment: Optional[str] = None
    category: Optional[str] = None

    # Description
    description: Optional[str] = None
    image_url: Optional[str] = None
    images: List[str] = field(default_factory=list)

    # Dimensions (mm)
    length: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    wheelbase: Optional[int] = None
    trunk_capacity: Optional[int] = None  # Litres

    # Poids et capacités
    weight: Optional[int] = None  # kg
    max_weight: Optional[int] = None  # PTAC
    seats: Optional[int] = None
    doors: Optional[int] = None

    # Prix
    price_new_min: Optional[int] = None
    price_new_max: Optional[int] = None
    price_used_avg: Optional[int] = None

    # Performances moyennes
    avg_consumption: Optional[str] = None
    co2_emissions: Optional[int] = None
    top_speed: Optional[int] = None
    acceleration_0_100: Optional[str] = None

    # Équipements
    standard_equipment: List[str] = field(default_factory=list)
    optional_equipment: List[str] = field(default_factory=list)
    safety_features: List[str] = field(default_factory=list)
    tech_features: List[str] = field(default_factory=list)

    # Évaluations
    safety_rating: Optional[int] = None  # Euro NCAP
    reliability_score: Optional[int] = None  # Sur 100
    owner_satisfaction: Optional[int] = None  # Sur 100

    # Avantages / Inconvénients
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)

    # Motorisations disponibles (noms)
    available_engines: List[str] = field(default_factory=list)
    available_transmissions: List[str] = field(default_factory=list)

    # Autres
    competitors: List[str] = field(default_factory=list)
    ideal_for: Optional[str] = None

    # Métadonnées
    source: Optional[str] = None
    source_url: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def get_id(self) -> str:
        """Génère un ID unique"""
        key = f"{self.brand_name}_{self.name}_{self.generation or ''}_{self.year_start or ''}"
        return hashlib.md5(key.lower().encode()).hexdigest()[:16]


@dataclass
class EngineData:
    """Données d'un moteur"""
    name: str
    manufacturer: Optional[str] = None
    code: Optional[str] = None

    # Type
    fuel_type: str = "Essence"
    engine_type: Optional[str] = None  # Thermique, Électrique, Hybride
    aspiration: Optional[str] = None  # Atmosphérique, Turbo, Compresseur

    # Caractéristiques techniques
    displacement: Optional[int] = None  # cm³
    cylinders: Optional[int] = None
    configuration: Optional[str] = None  # En ligne, V, Boxer
    valves: Optional[int] = None

    # Puissance et couple
    power_hp: Optional[int] = None
    power_kw: Optional[int] = None
    torque_nm: Optional[int] = None
    max_torque_rpm: Optional[str] = None

    # Performances
    top_speed: Optional[int] = None
    acceleration_0_100: Optional[str] = None

    # Consommation et émissions
    consumption_urban: Optional[str] = None
    consumption_extra_urban: Optional[str] = None
    consumption_combined: Optional[str] = None
    co2_emissions: Optional[int] = None
    euro_norm: Optional[str] = None

    # Électrique/Hybride
    battery_capacity: Optional[str] = None
    electric_range: Optional[int] = None
    charging_time: Optional[str] = None

    # Technologies
    technologies: List[str] = field(default_factory=list)

    # Fiabilité
    reliability_rating: Optional[int] = None  # Sur 5
    maintenance_cost: Optional[str] = None
    known_issues: List[str] = field(default_factory=list)

    # Avantages / Inconvénients
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)

    # Autres
    ideal_for: Optional[str] = None
    description: Optional[str] = None
    applications: List[str] = field(default_factory=list)  # Modèles utilisant ce moteur

    # Métadonnées
    source: Optional[str] = None
    source_url: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def get_id(self) -> str:
        """Génère un ID unique"""
        key = f"{self.manufacturer or ''}_{self.name}_{self.code or ''}"
        return hashlib.md5(key.lower().encode()).hexdigest()[:16]


@dataclass
class TransmissionData:
    """Données d'une transmission"""
    name: str
    type: str  # Manuelle, Automatique, Robotisée, CVT

    # Caractéristiques
    gears: Optional[int] = None
    technology: Optional[str] = None  # Double embrayage, Convertisseur, etc.
    manufacturer: Optional[str] = None

    # Description
    description: Optional[str] = None

    # Performances
    shift_speed: Optional[str] = None
    efficiency: Optional[str] = None

    # Fiabilité
    reliability_rating: Optional[int] = None  # Sur 5
    maintenance_cost: Optional[str] = None
    known_issues: List[str] = field(default_factory=list)

    # Avantages / Inconvénients
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)

    # Autres
    ideal_for: Optional[str] = None
    typical_applications: List[str] = field(default_factory=list)

    # Métadonnées
    source: Optional[str] = None
    source_url: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def get_id(self) -> str:
        """Génère un ID unique"""
        key = f"{self.name}_{self.type}_{self.gears or ''}"
        return hashlib.md5(key.lower().encode()).hexdigest()[:16]


@dataclass
class ReviewData:
    """Données d'un avis"""
    entity_type: str  # brand, model, engine, transmission
    entity_name: str

    # Source
    source: str
    source_url: Optional[str] = None
    author: Optional[str] = None

    # Contenu
    title: Optional[str] = None
    content: str = ""

    # Évaluations (sur 5)
    overall_rating: Optional[int] = None
    reliability_rating: Optional[int] = None
    quality_rating: Optional[int] = None
    value_rating: Optional[int] = None
    comfort_rating: Optional[int] = None
    performance_rating: Optional[int] = None

    # Points positifs/négatifs
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)

    # Contexte
    ownership_duration: Optional[str] = None
    mileage: Optional[int] = None
    usage_type: Optional[str] = None

    # Métadonnées
    review_date: Optional[datetime] = None
    verified: bool = False
    helpful_count: int = 0

    def get_id(self) -> str:
        """Génère un ID unique"""
        key = f"{self.entity_type}_{self.entity_name}_{self.source}_{self.author or ''}"
        return hashlib.md5(key.encode()).hexdigest()[:16]


class BaseCollector:
    """Classe de base pour les collecteurs de données"""

    def __init__(self, name: str):
        self.name = name
        self.brands: Dict[str, BrandData] = {}
        self.models: Dict[str, ModelData] = {}
        self.engines: Dict[str, EngineData] = {}
        self.transmissions: Dict[str, TransmissionData] = {}
        self.reviews: List[ReviewData] = []

    async def collect_brands(self) -> List[BrandData]:
        """À implémenter dans les sous-classes"""
        raise NotImplementedError

    async def collect_models(self, brand_name: str) -> List[ModelData]:
        """À implémenter dans les sous-classes"""
        raise NotImplementedError

    async def collect_engines(self) -> List[EngineData]:
        """À implémenter dans les sous-classes"""
        raise NotImplementedError

    async def collect_transmissions(self) -> List[TransmissionData]:
        """À implémenter dans les sous-classes"""
        raise NotImplementedError

    async def collect_reviews(self, entity_type: str, entity_name: str) -> List[ReviewData]:
        """À implémenter dans les sous-classes"""
        raise NotImplementedError
