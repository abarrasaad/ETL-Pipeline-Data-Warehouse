import logging
from datetime import datetime
from utils.logger import logger

# Importation de nos modules
from extract.extractor import extract_commandes, extract_produits, extract_clients, extract_regions
from transform.clean_commandes import transform_commandes
from transform.clean_clients import transform_clients

# FIX 1: Import depuis 'load' et non 'transform' (selon la structure exigée)
from load.build_dimensions import (build_dim_temps, build_dim_produit, build_dim_client, 
                                   build_dim_region, build_dim_livreur, build_fait_ventes)

def run_pipeline():
    start = datetime.now()
    logger.info("=" * 60)
    logger.info("DÉMARRAGE PIPELINE ETL MEXORA (PHASE 2)")
    logger.info("=" * 60)

    try:
        # --- 1. EXTRACT ---
        logger.info("--- PHASE EXTRACT ---")
        df_commandes_raw = extract_commandes('data/commandes_mexora.csv')
        df_produits_raw = extract_produits('data/produits_mexora.json')
        df_clients_raw = extract_clients('data/clients_mexora.csv')
        df_regions_raw = extract_regions('data/regions_maroc.csv')

        # --- 2. TRANSFORM ---
        logger.info("--- PHASE TRANSFORM ---")
        df_commandes = transform_commandes(df_commandes_raw, 'data/regions_maroc.csv')
        df_clients = transform_clients(df_clients_raw)
        
        # FIX 2: Suppression de l'appel isolé à calculer_segments_clients car c'est géré dans build_dim_client

        # --- 3. BUILD DIMENSIONS & FACTS ---
        logger.info("--- PHASE BUILD SCHÉMA EN ÉTOILE ---")
        dim_temps = build_dim_temps('2022-01-01', '2025-12-31')
        dim_produit = build_dim_produit(df_produits_raw) 
        
        # FIX 3: On passe df_commandes au lieu de df_segments
        dim_client = build_dim_client(df_clients, df_commandes)
        dim_region = build_dim_region(df_regions_raw)
        
        df_commandes_raw.rename(columns={'id_livreur': 'id_livreur_nk'}, inplace=True)
        dim_livreur = build_dim_livreur(df_commandes_raw)
        
        fait_ventes = build_fait_ventes(df_commandes, dim_temps, dim_client, dim_produit, dim_region, dim_livreur)

        # --- 4. LOAD ---
        logger.info("--- PHASE LOAD ---")
        
        from sqlalchemy import create_engine
        from load.loader import charger_dimension, charger_faits
        
        # À ADAPTER AVEC TES IDENTIFIANTS POSTGRESQL LOCAUX
        engine = create_engine("postgresql://postgres:password@localhost:5432/mexora_dwh")
        
        # Chargement des dimensions
        charger_dimension(dim_temps, 'dim_temps', engine)
        charger_dimension(dim_client, 'dim_client', engine)
        charger_dimension(dim_produit, 'dim_produit', engine)
        charger_dimension(dim_region, 'dim_region', engine)
        charger_dimension(dim_livreur, 'dim_livreur', engine)
        
        # charger_faits(fait_ventes, engine) # Décommenter après la création des tables SQL (Phase 3)

        duree = (datetime.now() - start).seconds
        logger.info("=" * 60)
        logger.info(f"PIPELINE TERMINÉ AVEC SUCCÈS EN {duree} SECONDES")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"ERREUR CRITIQUE DU PIPELINE: {e}", exc_info=True)
        raise

if __name__ == '__main__':
    run_pipeline()