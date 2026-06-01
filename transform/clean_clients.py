import pandas as pd
import re
from datetime import date
from utils.logger import logger

def transform_clients(df: pd.DataFrame) -> pd.DataFrame:
    """
    Applique l'ensemble des règles de nettoyage métier sur les clients Mexora.
    """
    initial_len = len(df)
    
    # --- R4 : Validation du format email ---
    # Je le fais en premier car l'email propre est nécessaire pour la déduplication
    pattern_email = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    # Je mets à None les emails qui ne matchent pas la regex
    df.loc[~df['email'].str.match(pattern_email, na=False), 'email'] = None
    logger.info(f"[TRANSFORM] R4 emails : {df['email'].isna().sum()} emails invalides ou manquants détectés")

    # --- R1 : Déduplication ---
    # Je normalise l'email (minuscules, pas d'espaces) pour être sûr de choper les doublons
    df['email_norm'] = df['email'].str.lower().str.strip()
    avant_dedup = len(df)
    # Je trie par date d'inscription et je garde la plus récente
    df = df.sort_values('date_inscription').drop_duplicates(subset=['email_norm'], keep='last').copy()
    logger.info(f"[TRANSFORM] R1 doublons : {avant_dedup - len(df)} clients en doublon supprimés")

    # --- R2 : Standardisation du sexe ---
    mapping_sexe = {
        'm': 'm', 'f': 'f', '1': 'm', '0': 'f',
        'homme': 'm', 'femme': 'f', 'male': 'm', 'female': 'f', 'h': 'm'
    }
    df['sexe'] = df['sexe'].str.lower().str.strip().map(mapping_sexe).fillna('inconnu')
    logger.info("[TRANSFORM] R2 sexe : Valeurs standardisées vers 'm', 'f' ou 'inconnu'")

    # --- R3 : Validation des dates de naissance (âge entre 16 et 100 ans) ---
    df['date_naissance'] = pd.to_datetime(df['date_naissance'], errors='coerce')
    today = pd.Timestamp(date.today())
    
    # Calcul de l'âge
    df['age'] = (today - df['date_naissance']).dt.days // 365
    
    # J'invalide les âges absurdes (erreurs de saisie type 1890 ou 2030)
    ages_invalides = ((df['age'] < 16) | (df['age'] > 100)).sum()
    df.loc[(df['age'] < 16) | (df['age'] > 100), 'date_naissance'] = pd.NaT
    
    # Création des tranches d'âge pour faciliter l'analyse dans le dashboard
    df['tranche_age'] = pd.cut(
        df['age'].fillna(0),
        bins=[0, 18, 25, 35, 45, 55, 65, 200],
        labels=['<18', '18-24', '25-34', '35-44', '45-54', '55-64', '65+'],
        right=False
    )
    logger.info(f"[TRANSFORM] R3 dates de naissance : {ages_invalides} âges invalides supprimés")
    
    logger.info(f"[TRANSFORM] Clients finalisés : {initial_len} -> {len(df)} lignes")
    return df

def calculer_segments_clients(df_commandes: pd.DataFrame) -> pd.DataFrame:
    """
    Calcule le segment client (Gold/Silver/Bronze) basé sur le CA cumulé
    des 12 derniers mois.
    """
    from datetime import timedelta
    
    # --- R5 : Segmentation client calculée ---
    date_limite = pd.Timestamp(date.today() - timedelta(days=365))
    
    # Je ne prends que les commandes livrées sur les 12 derniers mois
    df_recents = df_commandes[
        (pd.to_datetime(df_commandes['date_commande']) >= date_limite) &
        (df_commandes['statut'] == 'livré')
    ].copy()
    
    # Calcul du Montant TTC
    df_recents['montant_ttc'] = df_recents['quantite'].astype(float) * df_recents['prix_unitaire'].astype(float)
    
    # Agrégation du CA par client
    ca_par_client = df_recents.groupby('id_client')['montant_ttc'].sum().reset_index()
    ca_par_client.columns = ['id_client', 'ca_12m']
    
    def segmenter(ca):
        if ca >= 15000: return 'Gold'
        elif ca >= 5000: return 'Silver'
        else: return 'Bronze'
        
    ca_par_client['segment_client'] = ca_par_client['ca_12m'].apply(segmenter)
    logger.info(f"[TRANSFORM] R5 Segmentation calculée pour {len(ca_par_client)} clients actifs (CA sur 12 mois)")
    
    return ca_par_client[['id_client', 'segment_client']]