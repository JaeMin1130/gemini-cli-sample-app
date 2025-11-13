"""
DART API Module
Handles all interactions with the DART API using OpenDartReader.
"""

import pandas as pd
import logging
import yaml
import os
import dart_fss as dart

logger = logging.getLogger(__name__)

DART_API_KEY = None

def initialize_dart_api():
    """
    Initializes the DART API by loading the API key from the config file.
    """
    global DART_API_KEY
    try:
        config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'kis_devlp.yaml')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        DART_API_KEY = config.get('dart_api_key')

        if DART_API_KEY is None or DART_API_KEY == "YOUR_DART_API_KEY":
            logger.warning("DART API key is not set in config/kis_devlp.yaml. Please get a key from opendart.fss.or.kr.")
            return False
        
        dart.set_api_key(api_key=DART_API_KEY)
        logger.info("✓ DART API initialized successfully.")
        return True

    except Exception as e:
        logger.error(f"❌ Error initializing DART API: {e}")
        return False

def get_dividend_data(year: str, stock_codes: list = None) -> pd.DataFrame:
    """
    Fetches dividend information for a given year.
    
    Args:
        year (str): The business year (e.g., "2023").
        stock_codes (list, optional): A list of stock codes to filter for. 
                                      If None, fetches for all companies.

    Returns:
        pd.DataFrame: A DataFrame containing dividend information.
                      Columns might include 'corp_code', 'stock_code', 'se', 'thstrm', 'frmtrm', 'lwfr'.
    """
    if DART_API_KEY is None:
        if not initialize_dart_api():
            return pd.DataFrame()

    try:
        # Fetch all dividend data for the specified year
        # The 'reprt_code' for business report is '11011'
        all_dividends = dart.api.info.alot_matter_dvd_sttus(bsns_year=year, reprt_code='11011')
        
        if all_dividends is None:
            logger.warning(f"No dividend data found for the year {year}.")
            return pd.DataFrame()

        df = pd.DataFrame(all_dividends)

        # Filter for specific stock codes if provided
        if stock_codes and not df.empty:
            df = df[df['stock_code'].isin(stock_codes)]

        return df

    except Exception as e:
        logger.error(f"Error fetching dividend data from DART: {e}")
        return pd.DataFrame()

# Example usage (for testing)
if __name__ == '__main__':
    if initialize_dart_api():
        # Example: Get dividend data for 2023 for Samsung Electronics and SK Hynix
        test_codes = ['005930', '000660']
        dividends = get_dividend_data(year="2023", stock_codes=test_codes)
        
        if not dividends.empty:
            print("Dividend Data:")
            print(dividends)
        else:
            print("Could not retrieve dividend data.")
