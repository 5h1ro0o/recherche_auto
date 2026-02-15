#!/usr/bin/env python3
"""
Script principal pour collecter et importer l'encyclopédie automobile

Usage:
    python run_encyclopedia_import.py [options]

Options:
    --collect       Collecter les données depuis les sources
    --import        Importer les données en base
    --clear         Supprimer les données existantes avant import
    --cache-only    Utiliser uniquement les données en cache
    --quick         Mode rapide (données de référence uniquement)
    --full          Mode complet (toutes les sources)

Exemples:
    # Import rapide avec données de référence uniquement
    python run_encyclopedia_import.py --quick --import --clear

    # Collecte complète puis import
    python run_encyclopedia_import.py --full --collect --import

    # Charger depuis le cache et importer
    python run_encyclopedia_import.py --cache-only --import
"""

import sys
import os
import asyncio
import argparse

# Ajouter le répertoire parent au path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db import SessionLocal
from encyclopedia_collector import EncyclopediaCollector
from encyclopedia_collector.database_importer import DatabaseImporter, import_from_collector
from encyclopedia_collector.reference_data import (
    get_verified_brands,
    get_verified_engines,
    get_verified_transmissions
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Collecte et import de l'encyclopédie automobile"
    )
    parser.add_argument(
        "--collect",
        action="store_true",
        help="Collecter les données depuis les sources externes"
    )
    parser.add_argument(
        "--import",
        dest="do_import",
        action="store_true",
        help="Importer les données dans la base de données"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Supprimer les données existantes avant import"
    )
    parser.add_argument(
        "--cache-only",
        action="store_true",
        help="Utiliser uniquement les données en cache (pas de collecte)"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Mode rapide: données de référence vérifiées uniquement"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Mode complet: toutes les sources (NHTSA, Wikidata, etc.)"
    )
    parser.add_argument(
        "--brands-limit",
        type=int,
        default=None,
        help="Limiter le nombre de marques (pour tests)"
    )

    return parser.parse_args()


async def collect_data(args) -> EncyclopediaCollector:
    """Collecte les données selon les options"""
    collector = EncyclopediaCollector(use_cache=True, cache_dir="./cache")

    if args.cache_only:
        # Charger depuis le cache
        if collector.load_from_cache():
            print("✓ Données chargées depuis le cache")
        else:
            print("✗ Aucun cache trouvé, utilisation des données de référence")
            collector.brands = get_verified_brands()
            collector.engines = get_verified_engines()
            collector.transmissions = get_verified_transmissions()
            collector.models = []

    elif args.quick:
        # Mode rapide: données de référence uniquement
        print("Mode rapide: utilisation des données de référence vérifiées")
        collector.brands = get_verified_brands()
        collector.engines = get_verified_engines()
        collector.transmissions = get_verified_transmissions()
        collector.models = []
        print(f"✓ {len(collector.brands)} marques")
        print(f"✓ {len(collector.engines)} moteurs")
        print(f"✓ {len(collector.transmissions)} transmissions")

    elif args.full or args.collect:
        # Mode complet: toutes les sources
        print("Mode complet: collecte depuis toutes les sources...")
        await collector.collect_all(
            include_nhtsa=True,
            include_wikidata=True,
            include_autoevolution=False,  # Désactivé car très lent
            brands_limit=args.brands_limit
        )
        # Sauvegarder en cache
        collector.save_to_cache()

    else:
        # Par défaut: essayer le cache, sinon données de référence
        if not collector.load_from_cache():
            print("Pas de cache, utilisation des données de référence")
            collector.brands = get_verified_brands()
            collector.engines = get_verified_engines()
            collector.transmissions = get_verified_transmissions()
            collector.models = []

    return collector


def import_data(collector: EncyclopediaCollector, clear_existing: bool = False):
    """Importe les données en base"""
    print("\n" + "=" * 60)
    print("IMPORT EN BASE DE DONNÉES")
    print("=" * 60)

    db = SessionLocal()
    try:
        stats = import_from_collector(
            collector,
            db,
            clear_existing=clear_existing
        )
        print("\n✓ Import terminé avec succès!")
        return stats
    except Exception as e:
        print(f"\n✗ Erreur lors de l'import: {e}")
        raise
    finally:
        db.close()


def print_summary(collector: EncyclopediaCollector):
    """Affiche un résumé des données"""
    print("\n" + "=" * 60)
    print("RÉSUMÉ DES DONNÉES")
    print("=" * 60)
    print(f"Marques: {len(collector.brands)}")
    print(f"Modèles: {len(collector.models)}")
    print(f"Moteurs: {len(collector.engines)}")
    print(f"Transmissions: {len(collector.transmissions)}")

    if collector.brands:
        print("\nMarques principales:")
        for brand in collector.brands[:15]:
            print(f"  - {brand.name} ({brand.country})")

    if collector.engines:
        print("\nMoteurs par type de carburant:")
        fuel_types = {}
        for engine in collector.engines:
            fuel_types[engine.fuel_type] = fuel_types.get(engine.fuel_type, 0) + 1
        for fuel, count in sorted(fuel_types.items(), key=lambda x: -x[1]):
            print(f"  - {fuel}: {count}")


async def main():
    args = parse_args()

    # Si aucune option, afficher l'aide
    if not (args.collect or args.do_import or args.cache_only or args.quick or args.full):
        print(__doc__)
        print("\nExemple d'utilisation rapide:")
        print("  python run_encyclopedia_import.py --quick --import --clear")
        return

    try:
        # Collecte des données
        collector = await collect_data(args)

        # Afficher le résumé
        print_summary(collector)

        # Import en base
        if args.do_import:
            import_data(collector, clear_existing=args.clear)

        print("\n✓ Opération terminée!")

    except KeyboardInterrupt:
        print("\n\nOpération annulée par l'utilisateur")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Erreur: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
