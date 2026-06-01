# =============================================================================
# Mexora ETL — Configuration Globale
# =============================================================================

# Paramètres de la Dimension Temps
DIM_TEMPS_START = '2022-01-01'
DIM_TEMPS_END = '2025-12-31'

# Règles Métier : Seuils de segmentation client (CA sur 12 mois)
SEGMENT_GOLD_THRESHOLD = 15000.0
SEGMENT_SILVER_THRESHOLD = 5000.0

# Paramètres financiers
TVA_RATE = 0.20  # TVA marocaine standard à 20%