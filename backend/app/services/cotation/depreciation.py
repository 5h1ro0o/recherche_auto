"""
Modèle de dépréciation temporelle

Calcule la courbe de dépréciation d'un véhicule en se basant sur
les données réelles du marché français.
"""

import numpy as np
from typing import Dict, List, Optional
from datetime import datetime

from .market_data import (
    DEPRECIATION_CURVES, BRAND_SEGMENTS, REAL_PRICES_2024,
    MILEAGE_FACTOR_PER_10K, FUEL_TYPE_FACTOR, get_price_new
)


class DepreciationModel:
    """
    Modèle de dépréciation basé sur les données réelles du marché.

    Calcule la perte de valeur en fonction de:
    - L'âge du véhicule
    - Le segment (premium perd plus en valeur absolue, sportive tient mieux en %)
    - Le kilométrage
    - Le type de carburant
    """

    def __init__(self):
        self.current_year = datetime.now().year

    def get_depreciation_curve(
        self,
        brand: str,
        model: str,
        fuel_type: str = "Essence",
        price_new: int = 0,
        years: int = 15,
    ) -> Dict:
        """
        Calcule la courbe de dépréciation complète.

        Returns:
            Dict avec:
            - curve: liste de points {year, age, value, depreciation_pct, annual_loss}
            - summary: résumé statistique
        """
        if price_new == 0:
            price_new = get_price_new(brand, model)

        segment = BRAND_SEGMENTS.get(brand, "generaliste")
        base_curve = DEPRECIATION_CURVES.get(segment, DEPRECIATION_CURVES["generaliste"])
        fuel_factor = FUEL_TYPE_FACTOR.get(fuel_type, 1.0)

        ages = sorted(base_curve.keys())
        curve_points = []
        previous_value = price_new

        for age in range(0, years + 1):
            # Interpolation de la valeur résiduelle
            residual_pct = float(np.interp(age, ages, [base_curve[a] for a in ages]))

            # Ajustement carburant (le diesel décote plus rapidement)
            if fuel_type == "Diesel" and age > 3:
                residual_pct *= 0.97  # -3% supplémentaire pour le diesel après 3 ans
            elif fuel_type == "Électrique" and age > 5:
                residual_pct *= 0.95  # Décote techno pour l'électrique ancien

            value = int(price_new * residual_pct * fuel_factor)
            value = max(500, value)
            depreciation_pct = round((1 - value / price_new) * 100, 1)
            annual_loss = previous_value - value

            curve_points.append({
                "age": age,
                "year": self.current_year - age,  # Année correspondante si acheté aujourd'hui
                "value": value,
                "residual_pct": round(residual_pct * 100, 1),
                "depreciation_pct": depreciation_pct,
                "annual_loss": annual_loss,
            })

            previous_value = value

        # Calculs de résumé
        year1_loss = price_new - curve_points[1]["value"] if len(curve_points) > 1 else 0
        year3_loss = price_new - curve_points[3]["value"] if len(curve_points) > 3 else 0
        year5_value = curve_points[5]["value"] if len(curve_points) > 5 else 0
        year10_value = curve_points[10]["value"] if len(curve_points) > 10 else 0

        # Coût annuel de dépréciation moyen sur 5 ans
        avg_annual_cost_5y = year3_loss / 3 if year3_loss > 0 else 0

        return {
            "curve": curve_points,
            "summary": {
                "price_new": price_new,
                "brand": brand,
                "model": model,
                "segment": segment,
                "fuel_type": fuel_type,
                "year1_loss": year1_loss,
                "year1_loss_pct": round(year1_loss / price_new * 100, 1) if price_new > 0 else 0,
                "year3_value": curve_points[3]["value"] if len(curve_points) > 3 else 0,
                "year3_loss_pct": round(year3_loss / price_new * 100, 1) if price_new > 0 else 0,
                "year5_value": year5_value,
                "year5_loss_pct": round((1 - year5_value / price_new) * 100, 1) if price_new > 0 else 0,
                "year10_value": year10_value,
                "avg_annual_cost_5y": int(avg_annual_cost_5y),
                "best_buy_age": self._find_best_buy_age(curve_points),
            }
        }

    def compare_depreciation(
        self,
        vehicles: List[Dict],
        years: int = 10,
    ) -> Dict:
        """
        Compare la dépréciation de plusieurs véhicules.

        Args:
            vehicles: Liste de dicts {brand, model, fuel_type, price_new}
            years: Nombre d'années à comparer

        Returns:
            Dict avec les courbes comparatives
        """
        comparisons = []

        for vehicle in vehicles:
            curve = self.get_depreciation_curve(
                brand=vehicle.get("brand", ""),
                model=vehicle.get("model", ""),
                fuel_type=vehicle.get("fuel_type", "Essence"),
                price_new=vehicle.get("price_new", 0),
                years=years,
            )

            comparisons.append({
                "label": f"{vehicle.get('brand', '')} {vehicle.get('model', '')}",
                "curve": curve["curve"],
                "summary": curve["summary"],
            })

        return {
            "comparisons": comparisons,
            "years": years,
        }

    def get_optimal_purchase_analysis(
        self,
        brand: str,
        model: str,
        fuel_type: str = "Essence",
        price_new: int = 0,
    ) -> Dict:
        """
        Analyse du meilleur moment pour acheter/vendre.

        Calcule:
        - Meilleur âge d'achat (rapport qualité/prix optimal)
        - Meilleur moment pour revendre
        - Coût de possession annuel par tranche d'âge
        """
        depreciation = self.get_depreciation_curve(brand, model, fuel_type, price_new, years=15)
        curve = depreciation["curve"]
        price_new = depreciation["summary"]["price_new"]

        # Coût de possession par tranche
        ownership_costs = []
        for start_age in range(0, 10):
            for hold_years in [1, 2, 3, 4, 5]:
                end_age = start_age + hold_years
                if end_age >= len(curve):
                    break

                buy_price = curve[start_age]["value"]
                sell_price = curve[end_age]["value"]
                total_loss = buy_price - sell_price
                annual_cost = total_loss / hold_years

                ownership_costs.append({
                    "buy_age": start_age,
                    "sell_age": end_age,
                    "hold_years": hold_years,
                    "buy_price": buy_price,
                    "sell_price": sell_price,
                    "total_loss": total_loss,
                    "annual_cost": int(annual_cost),
                    "annual_cost_pct": round(annual_cost / buy_price * 100, 1) if buy_price > 0 else 0,
                })

        # Trier par coût annuel
        ownership_costs.sort(key=lambda x: x["annual_cost"])

        return {
            "depreciation": depreciation,
            "ownership_costs": ownership_costs,
            "best_deals": ownership_costs[:5],
            "recommendation": self._generate_recommendation(ownership_costs, brand, model),
        }

    def _find_best_buy_age(self, curve: List[Dict]) -> int:
        """
        Trouve le meilleur âge d'achat (quand la dépréciation annuelle ralentit).
        Typiquement entre 3 et 5 ans.
        """
        if len(curve) < 5:
            return 3

        # Chercher quand la perte annuelle passe sous 8%
        for point in curve[1:]:
            annual_loss_pct = point["annual_loss"] / max(1, point["value"] + point["annual_loss"])
            if annual_loss_pct < 0.08 and point["age"] >= 2:
                return point["age"]

        return 3  # Par défaut

    def _generate_recommendation(self, costs: List[Dict], brand: str, model: str) -> str:
        """Génère une recommandation textuelle"""
        if not costs:
            return "Données insuffisantes pour une recommandation."

        best = costs[0]
        segment = BRAND_SEGMENTS.get(brand, "generaliste")

        rec = f"Pour un {brand} {model}, "
        if best["buy_age"] == 0:
            rec += "l'achat neuf est intéressant si vous gardez le véhicule longtemps. "
        elif best["buy_age"] <= 2:
            rec += f"l'achat en occasion récente ({best['buy_age']} an{'s' if best['buy_age'] > 1 else ''}) offre le meilleur rapport. "
        else:
            rec += f"l'achat à {best['buy_age']} ans offre le meilleur coût de possession ({best['annual_cost']}€/an de dépréciation). "

        if segment in ("premium", "luxe"):
            rec += "Les véhicules premium décotent fortement les 3 premières années: un achat d'occasion est recommandé."
        elif segment == "japonais_fiable":
            rec += "Les marques japonaises conservent bien leur valeur: l'achat neuf reste pertinent."
        elif segment == "electrique":
            rec += "Les véhicules électriques décotent rapidement en raison de l'évolution technologique rapide."
        elif segment == "sportive":
            rec += "Les sportives de prestige conservent excellemment leur valeur."

        return rec
