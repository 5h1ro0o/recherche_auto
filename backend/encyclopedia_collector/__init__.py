"""
Système de collecte de données automobiles RÉELLES et EXHAUSTIVES

Ce package collecte des données depuis plusieurs sources vérifiables :
- NHTSA (National Highway Traffic Safety Administration) - Données officielles US
- Wikidata/Wikipedia - Données structurées vérifiées par la communauté
- AutoEvolution - Spécifications techniques détaillées
- Car-Specs - Données complémentaires

Toutes les données sont croisées et validées avant insertion.
"""

from .main_collector import EncyclopediaCollector
from .data_validator import DataValidator

__all__ = ['EncyclopediaCollector', 'DataValidator']
__version__ = '1.0.0'
