import pandas as pd
import numpy as np
from utils.logger import logger

def charger_referentiel_villes(filepath: str) -> dict:
    """Charge le CSV des régions pour créer un dictionnaire de mapping des villes."""
    df_regions = pd.read_csv(filepath, encoding='utf-8')
    # Je crée un dictionnaire : clé = ville en minuscules, valeur = nom officiel standardisé
    mapping = dict(zip(df_regions['nom_ville_standard'].str.lower(), df_regions['nom_ville_standard']))
    # J'ajoute manuellement les abréviations communes trouvées dans mes données brutes
    mapping.update({
        'tng': 'Tanger', 'tnja': 'Tanger', 'tange': 'Tanger', 'tangier': 'Tanger',
        'casa': 'Casablanca', 'cas': 'Casablanca', 'dar el beida': 'Casablanca',
        'rbt': 'Rabat', 'fes': 'Fès', 'fez': 'Fès', 'mrk': 'Marrakech',
        'marrakesh': 'Marrakech', 'agd': 'Agadir', 'ouj': 'Oujda', 'mek': 'Meknès',
        'tet': 'Tétouan', 'knt': 'Kénitra', 'sla': 'Salé', 'nad': 'Nador',
        'moh': 'Mohammedia', 'elj': 'El Jadida', 'bnm': 'Béni Mellal'
    })
    return mapping

def transform_commandes(df: pd.DataFrame, path_referentiel_villes: str) -> pd.DataFrame:
    """
    Applique l'ensemble des règles de nettoyage métier sur les commandes.
    """
    initial_len = len(df)
    
    # --- R1 : Suppression des doublons ---
    # Je garde la dernière occurrence car elle représente la transaction finale en cas de bug système
    df = df.drop_duplicates(subset=['id_commande'], keep='last').copy()
    logger.info(f"[TRANSFORM] R1 doublons : {initial_len - len(df)} lignes supprimées")

    # --- R2 : Standardisation des dates ---
    # Convertit les formats mixtes (ex: Nov 15 2024, 15/11/2024) vers YYYY-MM-DD
    df['date_commande'] = pd.to_datetime(df['date_commande'], format='mixed', dayfirst=True, errors='coerce')
    dates_invalides = df['date_commande'].isna().sum()
    df = df.dropna(subset=['date_commande']).copy()
    # Je m'assure que la date de livraison est aussi au bon format
    df['date_livraison'] = pd.to_datetime(df['date_livraison'], format='mixed', dayfirst=True, errors='coerce')
    logger.info(f"[TRANSFORM] R2 dates : {dates_invalides} dates invalides supprimées")

    # --- R3 : Harmonisation des villes ---
    mapping_villes = charger_referentiel_villes(path_referentiel_villes)
    df['ville_livraison'] = df['ville_livraison'].astype(str).str.strip().str.lower()
    df['ville_livraison'] = df['ville_livraison'].map(mapping_villes).fillna('Non renseignée')

    # --- R4 : Standardisation des statuts ---
    mapping_statuts = {
        'livré': 'livré', 'livre': 'livré', 'LIVRE': 'livré', 'DONE': 'livré',
        'annulé': 'annulé', 'annule': 'annulé', 'KO': 'annulé',
        'en_cours': 'en_cours', 'OK': 'en_cours',
        'retourné': 'retourné', 'retourne': 'retourné'
    }
    df['statut'] = df['statut'].replace(mapping_statuts)
    invalides = ~df['statut'].isin(['livré', 'annulé', 'en_cours', 'retourné'])
    nb_statuts_invalides = invalides.sum()
    if nb_statuts_invalides > 0:
        logger.warning(f"[TRANSFORM] R4 statuts : {nb_statuts_invalides} valeurs non reconnues -> passées en 'inconnu'")
        df.loc[invalides, 'statut'] = 'inconnu'

    # --- R5 : Suppression des quantités <= 0 ---
    avant_qte = len(df)
    df['quantite'] = pd.to_numeric(df['quantite'], errors='coerce')
    df = df[df['quantite'] > 0].copy()
    logger.info(f"[TRANSFORM] R5 quantités : {avant_qte - len(df)} lignes supprimées (quantité <= 0 ou invalide)")

    # --- R6 : Suppression des prix à 0 (commandes test) ---
    avant_prix = len(df)
    df['prix_unitaire'] = pd.to_numeric(df['prix_unitaire'], errors='coerce')
    df = df[df['prix_unitaire'] > 0].copy()
    logger.info(f"[TRANSFORM] R6 prix : {avant_prix - len(df)} commandes test supprimées (prix <= 0)")

    # --- R7 : Remplacement des livreurs manquants ---
    nb_manquants = df['id_livreur'].isna().sum()
    df['id_livreur'] = df['id_livreur'].fillna('-1')
    logger.info(f"[TRANSFORM] R7 livreurs : {nb_manquants} valeurs manquantes remplacées par '-1'")

    logger.info(f"[TRANSFORM] Commandes finalisées : {initial_len} -> {len(df)} lignes ({(initial_len - len(df))} supprimées au total)")
    
    return df