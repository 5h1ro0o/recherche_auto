# Système de Collecte d'Encyclopédie Automobile

## Vue d'ensemble

Ce système collecte des données automobiles **RÉELLES et VÉRIFIÉES** depuis plusieurs sources fiables pour construire une encyclopédie complète.

### Sources de données

| Source | Type | Données | Fiabilité |
|--------|------|---------|-----------|
| **Données de référence** | Fichier local | Marques, moteurs, transmissions vérifiés | ⭐⭐⭐⭐⭐ |
| **NHTSA API** | API officielle US | Marques, modèles officiels | ⭐⭐⭐⭐⭐ |
| **Wikidata** | API SPARQL | Marques, modèles, historique | ⭐⭐⭐⭐ |
| **AutoEvolution** | Scraping | Specs détaillées, images | ⭐⭐⭐ |

## Structure des fichiers

```
encyclopedia_collector/
├── __init__.py              # Module principal
├── base.py                  # Classes de données (BrandData, ModelData, etc.)
├── nhtsa_collector.py       # Collecteur API NHTSA (données officielles US)
├── wikidata_collector.py    # Collecteur Wikidata/Wikipedia
├── autoevolution_scraper.py # Scraper AutoEvolution
├── data_validator.py        # Validation et fusion des données
├── reference_data.py        # Données de référence VÉRIFIÉES
├── database_importer.py     # Import en base PostgreSQL
├── main_collector.py        # Orchestrateur principal
└── README.md               # Cette documentation
```

## Utilisation rapide

### 1. Import rapide (données de référence uniquement)

```bash
cd /home/user/recherche_auto/backend
python run_encyclopedia_import.py --quick --import --clear
```

Cela importe:
- ~20 marques principales avec détails complets
- ~15 moteurs courants avec avis et notes
- ~10 transmissions avec caractéristiques

### 2. Collecte complète puis import

```bash
python run_encyclopedia_import.py --full --collect --import
```

Cela:
1. Collecte depuis NHTSA (API officielle US)
2. Collecte depuis Wikidata (données Wikipedia)
3. Fusionne et valide les données
4. Sauvegarde en cache
5. Importe en base de données

### 3. Utiliser les données en cache

```bash
python run_encyclopedia_import.py --cache-only --import
```

## Données collectées

### Marques (CarBrand)

Pour chaque marque:
- Nom, pays d'origine, année de fondation
- Description détaillée
- **Notes**: réputation, fiabilité, qualité, innovation (sur 5)
- **Avantages** et **inconvénients** réels
- Spécialités, modèles populaires
- Gamme de prix, segment de marché

### Modèles (CarModel)

Pour chaque modèle:
- Marque, nom, génération
- Années de production
- Type de carrosserie, segment, catégorie
- **Dimensions**: longueur, largeur, hauteur, empattement
- Poids, capacité coffre, places
- Prix neuf/occasion
- **Performances**: consommation, CO2, vitesse max
- **Notes**: sécurité Euro NCAP, fiabilité, satisfaction
- **Points forts** et **points faibles**
- Motorisations disponibles

### Moteurs (Engine)

Pour chaque moteur:
- Nom, code constructeur
- Type (essence, diesel, hybride, électrique)
- Cylindrée, nombre de cylindres
- **Puissance** (ch et kW), **couple** (Nm)
- Consommation, émissions CO2
- Norme Euro
- Technologies embarquées
- **Note de fiabilité** (sur 5)
- **Problèmes connus**
- **Avantages** et **inconvénients**
- Applications (modèles utilisant ce moteur)

### Transmissions

Pour chaque transmission:
- Nom, type (manuelle, auto, robotisée, CVT)
- Nombre de rapports, technologie
- Fabricant
- **Note de fiabilité**
- **Problèmes connus**
- **Avantages** et **inconvénients**

## Données de référence vérifiées

Le fichier `reference_data.py` contient des données **100% vérifiées** pour:

### Marques incluses
- 🇫🇷 France: Renault, Peugeot, Citroën, DS, Alpine
- 🇩🇪 Allemagne: Volkswagen, BMW, Mercedes-Benz, Audi, Porsche
- 🇯🇵 Japon: Toyota, Lexus, Honda, Mazda
- 🇰🇷 Corée: Hyundai, Kia
- 🇺🇸 USA: Tesla, Ford
- 🇪🇺 Autres: Volvo, Skoda, SEAT, Cupra, Dacia, Fiat

### Moteurs avec avis détaillés
- **PureTech 100/130** (PSA) - ⚠️ Problèmes de fiabilité documentés
- **TCe 90/140** (Renault)
- **TSI 110/150/245** (Volkswagen)
- **Blue dCi 115** (Renault diesel)
- **TDI 150** (VW diesel)
- **Hybride Toyota 1.8/2.0**
- **Électrique Renault/Tesla**

### Transmissions
- Manuelles (BVM5, BVM6)
- Automatiques (ZF 8HP, Aisin)
- Robotisées (DSG7, DSG6, EDC7)
- CVT Toyota

## API du collecteur

```python
from encyclopedia_collector import EncyclopediaCollector

# Créer le collecteur
collector = EncyclopediaCollector(use_cache=True)

# Collecter les données
await collector.collect_all(
    include_nhtsa=True,
    include_wikidata=True,
    include_autoevolution=False  # Lent
)

# Sauvegarder en cache
collector.save_to_cache()

# Accéder aux données
print(f"{len(collector.brands)} marques")
print(f"{len(collector.models)} modèles")
print(f"{len(collector.engines)} moteurs")

# Importer en base
from encyclopedia_collector.database_importer import import_from_collector
from app.db import SessionLocal

db = SessionLocal()
import_from_collector(collector, db, clear_existing=True)
```

## Extension du système

### Ajouter une nouvelle source

1. Créer un fichier `new_source_collector.py`
2. Hériter de `BaseCollector`
3. Implémenter les méthodes `collect_brands()`, `collect_models()`, etc.
4. Ajouter la source dans `main_collector.py`

### Ajouter des données de référence

Modifier `reference_data.py` pour ajouter:
- Nouvelles marques dans `get_verified_brands()`
- Nouveaux moteurs dans `get_verified_engines()`
- Nouvelles transmissions dans `get_verified_transmissions()`

## Validation des données

Le système valide automatiquement:
- Noms non vides
- Années cohérentes (pas dans le futur, début < fin)
- Dimensions réalistes (voiture normale)
- Puissances et couples raisonnables
- Émissions CO2 dans les plages normales

Les données invalides sont signalées mais pas rejetées (warnings).

## Performance

| Opération | Durée estimée |
|-----------|---------------|
| Import rapide (référence) | ~5 secondes |
| Collecte NHTSA | ~2-5 minutes |
| Collecte Wikidata | ~1-2 minutes |
| Collecte AutoEvolution | ~30+ minutes |
| Import en base | ~10-30 secondes |

## Dépannage

### Erreur de connexion NHTSA/Wikidata
Les APIs sont parfois lentes. Le système réessaie automatiquement.

### Données manquantes
Utiliser `--quick` pour les données de référence qui sont toujours disponibles.

### Erreur d'import
Vérifier que les migrations Alembic sont à jour:
```bash
alembic upgrade head
```
