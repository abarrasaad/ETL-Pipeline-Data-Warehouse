import pandas as pd
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert
from utils.logger import logger

def charger_dimension(df: pd.DataFrame, table_name: str, engine):
    """
    Charge une table de dimension dans PostgreSQL.
    J'utilise la stratégie 'replace' pour écraser et recharger la table à chaque run.
    """
    df.to_sql(
        name=table_name,
        con=engine,
        schema='dwh_mexora',
        if_exists='replace',
        index=False,
        method='multi',
        chunksize=1000
    )
    logger.info(f"[LOAD] {table_name} : {len(df)} lignes chargées (replace)")

def charger_faits(df: pd.DataFrame, engine):
    """
    Charge la table de faits avec une stratégie UPSERT.
    Si la ligne existe déjà (même id_vente), je la mets à jour au lieu de la dupliquer.
    """
    metadata = MetaData()
    # Je récupère la structure exacte de la table directement depuis PostgreSQL
    table_fait_ventes = Table('fait_ventes', metadata, schema='dwh_mexora', autoload_with=engine)

    with engine.connect() as conn:
        # Je découpe les données par blocs de 5000 pour optimiser la mémoire et la vitesse
        for i in range(0, len(df), 5000):
            chunk = df.iloc[i:i+5000]
            records = chunk.to_dict('records')
            
            stmt = insert(table_fait_ventes).values(records)
            
            # Définition de la règle d'Upsert (mise à jour de toutes les colonnes sauf la clé primaire)
            update_dict = {c.key: c for c in stmt.excluded if c.key != 'id_vente'}
            
            stmt = stmt.on_conflict_do_update(
                index_elements=['id_vente'],
                set_=update_dict
            )
            
            conn.execute(stmt)
            conn.commit()
            
    logger.info(f"[LOAD] fait_ventes : {len(df)} lignes traitées avec succès en UPSERT")