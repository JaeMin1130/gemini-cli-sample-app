import pandas as pd

class MovingAverageCrossStrategy:
    """
    **이동평균 교차 전략**

    이 전략은 단기 이동평균선과 장기 이동평균선을 사용하여 추세의 시작과 끝을 파악하려는 추세 추종 전략입니다.

    **전략 로직:**
    1.  **이동평균 계산:**
        *   단기 이동평균선 (예: 50일)
        *   장기 이동평균선 (예: 200일)
    2.  **매수 신호 (골든 크로스):** 단기 이동평균선이 장기 이동평균선을 상향 돌파할 때. 이는 상승 추세의 시작으로 해석하고 매수하는 신호입니다.
    3.  **매도 신호 (데드 크로스):** 단기 이동평균선이 장기 이동평균선을 하향 돌파할 때. 이는 하락 추세의 시작으로 해석하고 매도하는 신호입니다.

    이 전략은 추세가 명확한 시장에서 효과적이지만, 횡보장에서는 잦은 매매로 인해 손실이 발생할 수 있습니다.
    """
    
    def __init__(self, short_window=50, long_window=200):
        self.short_window = short_window
        self.long_window = long_window

    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate moving averages"""
        data['short_ma'] = data['stck_clpr'].rolling(window=self.short_window).mean()
        data['long_ma'] = data['stck_clpr'].rolling(window=self.long_window).mean()
        return data

    def generate_signal(self, day_data: pd.Series, holdings: dict, stock_code: str) -> dict:
        """Generate BUY/SELL signal"""
        if day_data['short_ma'] > day_data['long_ma'] and stock_code not in holdings:
            return {'type': 'BUY', 'stock': stock_code}
        elif day_data['short_ma'] < day_data['long_ma'] and stock_code in holdings:
            return {'type': 'SELL', 'stock': stock_code}
        return {'type': 'HOLD'}
