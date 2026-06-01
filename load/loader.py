import pandas as pd
from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert
from utils.logger import logger

def charger_dimension(df: pd.DataFrame, table_name: str, engine):
    """
    Charge une table de dimension dans PostgreSQL.
    On utilise TRUNCATE CASCADE pour vider la table sans détruire sa structure (PK/FK),
    puis on utilise 'append' pour insérer les données.
    """
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE dwh_mexora.{table_name} CASCADE;"))

    df.to_sql(
        name=table_name,
        con=engine,
        schema='dwh_mexora',
        if_exists='append', 
        index=False,
        method='multi',
        chunksize=1000
    )
    logger.info(f"[LOAD] {table_name} : {len(df)} lignes chargées (truncate + append)")

def charger_faits(df: pd.DataFrame, engine):
    """
    Charge la table de faits avec une stratégie UPSERT.
    Si la ligne existe déjà (même id_vente), on la met à jour.
    """
    logger.info("Début du traitement de la table fait_ventes...")
    
    df_clean = df.copy()

    # 1. FIX ENCODING CRITIQUE (livr -> livré)
    # On force la conversion en minuscule et on nettoie les espaces
    if 'statut_commande' in df_clean.columns:
        df_clean['statut_commande'] = df_clean['statut_commande'].astype(str).str.strip().str.lower()
        
        # Remplacement robuste : on cherche la racine du mot pour esquiver le caractère corrompu
        df_clean.loc[df_clean['statut_commande'].str.contains('livr', na=False), 'statut_commande'] = 'livré'
        df_clean.loc[df_clean['statut_commande'].str.contains('annul', na=False), 'statut_commande'] = 'annulé'
        df_clean.loc[df_clean['statut_commande'].str.contains('retourn', na=False), 'statut_commande'] = 'retourné'

    # 2. SUPPRESSION DES LIGNES ORPHELINES (FK manquantes)
    colonnes_obligatoires = ['id_region', 'id_client', 'id_produit', 'id_date']
    df_clean = df_clean.dropna(subset=colonnes_obligatoires)

    # 3. CONVERSION DES NaN (Pandas) vers NULL (PostgreSQL)
    records = df_clean.to_dict('records')
    clean_records = []
    for row in records:
        clean_row = {}
        for k, v in row.items():
            if pd.isna(v):
                clean_row[k] = None
            else:
                clean_row[k] = v
        clean_records.append(clean_row)

    # 4. INSERTION UPSERT
    metadata = MetaData()
    table_fait_ventes = Table('fait_ventes', metadata, schema='dwh_mexora', autoload_with=engine)

    with engine.connect() as conn:
        # Découpage des données par blocs de 5000 pour optimiser la vitesse
        for i in range(0, len(clean_records), 5000):
            chunk = clean_records[i:i+5000]
            
            stmt = insert(table_fait_ventes).values(chunk)
            
            update_dict = {c.key: c for c in stmt.excluded if c.key != 'id_vente'}
            
            stmt = stmt.on_conflict_do_update(
                index_elements=['id_vente'],
                set_=update_dict
            )
            
            conn.execute(stmt)
            conn.commit()
            
    logger.info(f"[LOAD] fait_ventes : {len(clean_records)} lignes traitées avec succès en UPSERT")