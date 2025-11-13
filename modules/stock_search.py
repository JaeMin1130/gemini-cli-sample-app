"""
Stock Search & Discovery Module
Combines search functionality from both apps
"""

import pandas as pd
import logging
import os
from . import kis_auth as ka

logger = logging.getLogger(__name__)

all_stocks_df = None

def load_stock_database(base_dir):
    """Load stock master data from Excel files"""
    global all_stocks_df
    
    try:
        # Stock files path - in the project root
        kospi_path = os.path.join(base_dir, 'kospi_code.xlsx')
        kosdaq_path = os.path.join(base_dir, 'kosdaq_code.xlsx')
        
        # Check if files exist
        if not os.path.exists(kospi_path):
            logger.warning(f"⚠ KOSPI file not found: {kospi_path}")
            logger.info("  Please copy kospi_code.xlsx to project root")
            df_kospi = pd.DataFrame()
        else:
            df_kospi = pd.read_excel(kospi_path)
            df_kospi.rename(columns={'한글명': 'name', '단축코드': 'code'}, inplace=True)
            logger.info(f"✓ Loaded {len(df_kospi)} KOSPI stocks")
        
        if not os.path.exists(kosdaq_path):
            logger.warning(f"⚠ KOSDAQ file not found: {kosdaq_path}")
            logger.info("  Please copy kosdaq_code.xlsx to project root")
            df_kosdaq = pd.DataFrame()
        else:
            df_kosdaq = pd.read_excel(kosdaq_path)
            df_kosdaq.rename(columns={'한글종목명': 'name', '단축코드': 'code'}, inplace=True)
            logger.info(f"✓ Loaded {len(df_kosdaq)} KOSDAQ stocks")
        
        # Combine
        if df_kospi.empty and df_kosdaq.empty:
            logger.error("❌ No stock data available")
            all_stocks_df = pd.DataFrame()
            return
            
        dfs_to_concat = []
        if not df_kospi.empty:
            dfs_to_concat.append(df_kospi[['code', 'name']])
        if not df_kosdaq.empty:
            dfs_to_concat.append(df_kosdaq[['code', 'name']])
            
        all_stocks_df = pd.concat(dfs_to_concat, ignore_index=True)
        all_stocks_df['code'] = all_stocks_df['code'].astype(str).str.zfill(6)
        all_stocks_df.dropna(subset=['code', 'name'], inplace=True)
        all_stocks_df.drop_duplicates(subset=['code'], inplace=True)
        
        logger.info(f"✓ Successfully loaded {len(all_stocks_df)} unique stocks")
    
    except Exception as e:
        logger.error(f"❌ Error loading stock database: {e}")
        all_stocks_df = pd.DataFrame()

def search_stocks(query):
    """Search for stocks by name or code"""
    global all_stocks_df
    
    if all_stocks_df is None:
        load_stock_database()
    
    if all_stocks_df.empty:
        logger.warning("⚠ Stock database is empty")
        return []
    
    if not query or len(query) == 0:
        return []
    
    query_lower = query.lower()
    
    try:
        # Search by name
        name_matches = all_stocks_df['name'].str.lower().str.contains(query_lower, na=False)
        # Search by code (starts with)
        code_matches = all_stocks_df['code'].astype(str).str.startswith(query.zfill(6))
        
        results = all_stocks_df[name_matches | code_matches].head(50)
        
        logger.info(f"Search '{query}' found {len(results)} results")
        return results.to_dict('records')
    
    except Exception as e:
        logger.error(f"Search error: {e}")
        return []

def get_stock_details(stock_code):
    """Fetch real-time stock details from KIS API"""
    try:
        # Clean stock code
        clean_code = str(stock_code).zfill(6)
        
        # Import here to avoid circular imports
        from .kis_api.inquire_price import inquire_price
        
        logger.info(f"Fetching details for stock {clean_code}")
        
        details_df = inquire_price(
            env_dv="real",
            fid_cond_mrkt_div_code="J",
            fid_input_iscd=clean_code
        )
        
        if details_df.empty:
            logger.warning(f"⚠ Stock {clean_code} not found")
            raise ValueError(f"Stock {clean_code} not found")
        
        logger.info(f"✓ Retrieved details for {clean_code}")
        return details_df.iloc[0].to_dict()
    
    except Exception as e:
        logger.error(f"Error fetching stock details: {e}")
        raise

def get_all_stocks():
    """Get all stocks in database"""
    global all_stocks_df
    
    if all_stocks_df is None:
        load_stock_database()
    
    return all_stocks_df
