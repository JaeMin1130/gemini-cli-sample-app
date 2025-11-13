import pandas as pd
import logging
from typing import Dict, Any, List

from modules.dart_api import get_dividend_data
from modules.kis_api.inquire_price import inquire_price

logger = logging.getLogger(__name__)

class DividendStrategy:
    """
    **배당 전략 (Dividend Strategy)**

    이 전략은 꾸준히 배당을 지급하는 기업에 투자하여 배당금 수익과 장기적인 자본 이득을 함께 추구하는 전략입니다. 일반적으로 배당수익률이 높은 기업을 우선적으로 고려합니다.

    **전략 로직:**
    1.  **데이터 수집:**
        *   DART API를 통해 기업의 최근 연도 배당금 정보를 가져옵니다. (주당 배당금)
        *   KIS API를 통해 현재 주가를 가져옵니다.
    2.  **배당수익률 계산:**
        *   배당수익률 = (주당 배당금 / 현재 주가) * 100
    3.  **종목 랭킹:**
        *   계산된 배당수익률이 높은 순서대로 종목을 정렬합니다.
        *   배당을 지급하지 않는 기업(배당수익률 0%)은 투자 대상에서 제외합니다.
    4.  **매수 신호:**
        *   배당수익률이 가장 높은 상위 N개 종목을 매수 대상으로 선정합니다.
    5.  **매도 신호:**
        *   주기적인 리밸런싱 시점에 포트폴리오를 재구성하며, 순위에서 밀려난 종목을 매도합니다.
        *   또는 배당 삭감, 기업 펀더멘털 악화 등의 이벤트 발생 시 매도할 수 있습니다.

    **장점:**
    *   정기적인 현금 흐름(배당금)을 창출할 수 있습니다.
    *   배당을 지급하는 기업은 일반적으로 재무 구조가 안정적인 경우가 많습니다.
    *   주가 하락 시 배당금이 완충 역할을 하여 변동성을 줄여줄 수 있습니다.

    **단점:**
    *   성장성이 높은 기술주 등은 배당을 지급하지 않는 경우가 많아 투자 기회를 놓칠 수 있습니다.
    *   기업이 배당을 삭감하거나 중단할 경우 주가 하락과 배당 수익 감소의 이중고를 겪을 수 있습니다.
    *   단순히 배당수익률만 높은 기업은 '배당 함정'(주가 하락으로 인해 일시적으로 수익률이 높아 보이는 경우)일 수 있으므로 주의가 필요합니다.
    """
    def __init__(self, top_n_stocks=20, year="2023"):
        self.top_n_stocks = top_n_stocks
        self.year = year # 배당 정보를 조회할 기준 연도
        self.ranked_stocks = None

    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        이 전략은 시계열 데이터 자체를 변환하기보다는,
        리밸런싱 시점에 종목 순위를 다시 매기는 방식이므로 이 메서드는 데이터를 그대로 반환합니다.
        """
        return data

    def generate_signal(self, day_data: pd.Series, holdings: Dict[str, Any], stock_code: str) -> Dict[str, Any]:
        """
        리밸런싱 시점에 `get_ranked_stocks`를 통해 선정된 종목을 매수하고,
        선정되지 않은 종목은 매도하는 로직을 백테스터에서 구현해야 합니다.
        여기서는 단순화를 위해 개별 종목에 대한 신호 생성을 보여줍니다.
        """
        if self.ranked_stocks is None:
            logger.warning("Ranked stocks not available. Please run get_ranked_stocks first.")
            return {'type': 'HOLD'}

        # 매수 대상 종목에 포함되어 있고, 현재 보유하고 있지 않다면 매수
        if stock_code in self.ranked_stocks['code'].values and stock_code not in holdings:
            return {'type': 'BUY', 'stock': stock_code}
        # 매수 대상 종목에 포함되어 있지 않고, 현재 보유하고 있다면 매도
        elif stock_code not in self.ranked_stocks['code'].values and stock_code in holdings:
            return {'type': 'SELL', 'stock': stock_code}
        
        return {'type': 'HOLD'}

    def get_ranked_stocks(self, stock_list: List[Dict[str, str]]) -> pd.DataFrame:
        """

        주어진 종목 리스트에 대해 배당수익률을 계산하고, 높은 순서대로 종목을 랭킹합니다.
        """
        stock_codes = [s['code'] for s in stock_list]
        
        # 1. DART에서 배당금 정보 가져오기
        logger.info(f"Fetching dividend data for the year {self.year}...")
        dividend_df = get_dividend_data(year=self.year, stock_codes=stock_codes)
        
        if dividend_df.empty:
            logger.warning("No dividend data found.")
            return pd.DataFrame()

        # 필요한 컬럼만 선택하고, 보통주/우선주 처리
        # 'se' 컬럼: '주당 현금배당금(원)'
        dividend_df = dividend_df[['stock_code', 'se', 'thstrm']]
        dividend_df = dividend_df[dividend_df['se'] == '주당 현금배당금(원)']
        
        # 'thstrm' (당기) 컬럼의 숫자형으로 변환, 변환 안되는 값은 0으로 처리
        dividend_df['dividend_per_share'] = pd.to_numeric(dividend_df['thstrm'], errors='coerce').fillna(0)
        
        # 배당금이 0보다 큰 종목만 필터링
        dividend_df = dividend_df[dividend_df['dividend_per_share'] > 0]
        
        if dividend_df.empty:
            logger.warning("No stocks with dividends found.")
            return pd.DataFrame()

        # 2. KIS API에서 현재가 정보 가져와서 배당수익률 계산
        yield_data = []
        logger.info(f"Calculating dividend yield for {len(dividend_df)} stocks...")
        for _, row in dividend_df.iterrows():
            stock_code = row['stock_code']
            dividend_per_share = row['dividend_per_share']
            
            try:
                price_details = inquire_price(
                    env_dv="demo",
                    fid_cond_mrkt_div_code="J",
                    fid_input_iscd=stock_code
                )
                if not price_details.empty and 'stck_prpr' in price_details.columns:
                    current_price = float(price_details.iloc[0]['stck_prpr'])
                    if current_price > 0:
                        dividend_yield = (dividend_per_share / current_price) * 100
                        yield_data.append({'code': stock_code, 'dividend_yield': dividend_yield})
            except Exception as e:
                logger.warning(f"Could not retrieve price for {stock_code}: {e}")

        yield_df = pd.DataFrame(yield_data)
        if yield_df.empty:
            logger.warning("Could not calculate dividend yield for any stock.")
            return pd.DataFrame()
            
        # 3. 배당수익률 높은 순으로 정렬
        yield_df.sort_values(by='dividend_yield', ascending=False, inplace=True)
        
        # 4. 상위 N개 종목 선택
        self.ranked_stocks = yield_df.head(self.top_n_stocks)
        logger.info(f"Top {self.top_n_stocks} dividend stocks ranked.")
        
        return self.ranked_stocks
