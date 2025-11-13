
import sys
from typing import Tuple
import logging
import pandas as pd

# --- MODIFIED FOR BACKTESTER PROJECT ---
# Use a relative import to get the auth module from the same package.
from .. import kis_auth as ka
# --- END MODIFICATION ---

logging.basicConfig(level=logging.INFO)

API_URL = "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice"

def inquire_daily_itemchartprice(
    env_dv: str,
    fid_cond_mrkt_div_code: str,
    fid_input_iscd: str,
    fid_input_date_1: str,
    fid_input_date_2: str,
    fid_period_div_code: str,
    fid_org_adj_prc: str
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Fetches daily/weekly/monthly/yearly stock price data.
    Up to 100 candles per request.
    """
    # Parameter validation
    if not all([env_dv, fid_cond_mrkt_div_code, fid_input_iscd, fid_input_date_1, fid_input_date_2, fid_period_div_code, fid_org_adj_prc]):
        raise ValueError("All parameters are required.")

    tr_id = "FHKST03010100"

    params = {
        "FID_COND_MRKT_DIV_CODE": fid_cond_mrkt_div_code,
        "FID_INPUT_ISCD": fid_input_iscd,
        "FID_INPUT_DATE_1": fid_input_date_1,
        "FID_INPUT_DATE_2": fid_input_date_2,
        "FID_PERIOD_DIV_CODE": fid_period_div_code,
        "FID_ORG_ADJ_PRC": fid_org_adj_prc
    }
    
    res = ka._url_fetch(API_URL, tr_id, "", params)
    
    if res and res.isOK():
        output1 = pd.DataFrame([res.getBody().output1]) if hasattr(res.getBody(), 'output1') else pd.DataFrame()
        output2 = pd.DataFrame(res.getBody().output2) if hasattr(res.getBody(), 'output2') else pd.DataFrame()
        return (output1, output2)
    else:
        if res:
            res.printError(url=API_URL)
        return (pd.DataFrame(), pd.DataFrame())
