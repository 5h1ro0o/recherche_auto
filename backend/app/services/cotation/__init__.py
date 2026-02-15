"""
Module de cotation automobile avec modèle prédictif ML

Ce module fournit:
- Estimation du prix actuel d'un véhicule
- Courbe de dépréciation passée
- Prédiction du prix futur
- Intervalles de confiance
"""

from .pricing_model import PricingModel
from .depreciation import DepreciationModel

__all__ = ['PricingModel', 'DepreciationModel']
