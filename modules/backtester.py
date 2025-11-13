"""
Portfolio Backtesting Engine Module
Supports dual-mode operation: rebalancing and signal-based trading.
"""

# Standard library imports
import base64
import logging
import time
from datetime import datetime
from io import StringIO
import pandas as pd
import numpy as np

# Third-party imports
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# Local application imports
from . import kis_auth as ka
from .kis_api.inquire_daily_itemchartprice import inquire_daily_itemchartprice

logger = logging.getLogger(__name__)

class PortfolioBacktester:
    """
    Simulates strategies on a portfolio of stocks with two modes:
    1. Filtered Rebalancing: Rebalances periodically, using the strategy as a filter for buys.
    2. Signal-Based Trading: Trades each stock individually based on strategy signals.
    """
    
    def __init__(self, portfolio_weights, strategy, initial_cash, 
                 periodic_investment=None, rebalancing_frequency='none', 
                 transaction_cost_pct=0.0015):
        
        self.portfolio_weights = {k: v/100 for k, v in portfolio_weights.items()}
        self.strategy = strategy
        self.initial_cash = initial_cash
        self.periodic_investment = periodic_investment or {'frequency': 'none', 'amount': 0}
        self.rebalancing_frequency = rebalancing_frequency
        self.transaction_cost = transaction_cost_pct
        
        # Portfolio & State Tracking
        self.cash = initial_cash
        self.holdings = {}
        self.trades = []
        self.portfolio_history = []
        self.last_rebalance_date = None
        self.last_investment_date = None
        self.prepared_data = {}

    def _get_single_stock_data(self, stock_code, start_date, end_date):
        """Fetches and prepares historical data for a single stock."""
        logger.info(f"Fetching data for {stock_code}...")
        all_dfs = []
        current_end = datetime.strptime(end_date, '%Y-%m-%d')
        actual_start = datetime.strptime(start_date, '%Y-%m-%d')
        while current_end >= actual_start:
            temp_start = current_end - pd.Timedelta(days=99)
            if temp_start < actual_start: temp_start = actual_start
            try:
                _, df_chunk = inquire_daily_itemchartprice(
                    env_dv="real",
                    fid_cond_mrkt_div_code="J", fid_input_iscd=stock_code,
                    fid_input_date_1=temp_start.strftime('%Y%m%d'),
                    fid_input_date_2=current_end.strftime('%Y%m%d'),
                    fid_period_div_code="D", fid_org_adj_prc="0"
                )
                if df_chunk.empty: break
                all_dfs.append(df_chunk)
                current_end = temp_start - pd.Timedelta(days=1)
                time.sleep(0.1)
            except Exception as e:
                logger.error(f"Error fetching chunk for {stock_code}: {e}")
                break
        if not all_dfs: return None
        df = pd.concat(all_dfs).drop_duplicates(subset=['stck_bsop_date'])
        df['stck_bsop_date'] = pd.to_datetime(df['stck_bsop_date'], format='%Y%m%d')
        df = df.set_index('stck_bsop_date').sort_index()
        for col in ['stck_clpr', 'stck_oprc', 'stck_hgpr', 'stck_lwpr']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        return df

    def _prepare_all_data(self, start_date, end_date):
        """Fetches, aligns, and prepares data for all stocks in the portfolio."""
        price_data_cols = {}
        for stock_code in self.portfolio_weights.keys():
            stock_df = self._get_single_stock_data(stock_code, start_date, end_date)
            if stock_df is not None and not stock_df.empty:
                if self.strategy:
                    self.prepared_data[stock_code] = self.strategy.prepare_data(stock_df.copy())
                else:
                    self.prepared_data[stock_code] = stock_df.copy()
                price_data_cols[stock_code] = self.prepared_data[stock_code]['stck_clpr']
        
        if not self.prepared_data:
            logger.error("Could not fetch data for any stock.")
            return None
            
        price_data = pd.DataFrame(price_data_cols).ffill().bfill()
        logger.info(f"Aligned portfolio data created with {len(price_data)} trading days.")
        return price_data

    def _execute_trade(self, date, stock_code, price, quantity):
        trade_type = 'BUY' if quantity > 0 else 'SELL'
        abs_quantity = abs(quantity)
        cost = price * abs_quantity
        fee = cost * self.transaction_cost
        if trade_type == 'BUY':
            if self.cash < cost + fee: return
            self.cash -= (cost + fee)
            self.holdings[stock_code] = self.holdings.get(stock_code, 0) + abs_quantity
        elif trade_type == 'SELL':
            if self.holdings.get(stock_code, 0) < abs_quantity: return
            self.cash += (cost - fee)
            self.holdings[stock_code] -= abs_quantity
            if self.holdings[stock_code] == 0: del self.holdings[stock_code]
        self.trades.append({'date': date, 'type': trade_type, 'stock': stock_code, 'price': price, 'quantity': abs_quantity, 'fee': fee})
        logger.info(f"{date.date()}: {trade_type} {abs_quantity} of {stock_code} @ {price:,.0f}")

    def _rebalance_with_filter(self, date, prices):
        logger.info(f"--- Rebalancing portfolio on {date.date()} ---")
        portfolio_value = self.get_portfolio_value(prices)
        
        for stock_code, target_weight in self.portfolio_weights.items():
            if stock_code not in prices or pd.isna(prices[stock_code]): continue

            target_value = portfolio_value * target_weight
            current_value = self.holdings.get(stock_code, 0) * prices[stock_code]
            value_diff = target_value - current_value
            quantity_diff = int(value_diff / prices[stock_code])
            
            if self.strategy and quantity_diff > 0:
                stock_row = self.prepared_data[stock_code].loc[date]
                signal = self.strategy.generate_signal(stock_row, self.holdings, stock_code)
                if signal['type'] == 'SELL':
                    logger.info(f"Skipping BUY for {stock_code} due to SELL signal.")
                    continue
            
            if quantity_diff != 0:
                self._execute_trade(date, stock_code, prices[stock_code], quantity_diff)
        
        self.last_rebalance_date = date

    def _trade_on_signals(self, date, prices):
        for stock_code in self.portfolio_weights.keys():
            if stock_code not in self.prepared_data or date not in self.prepared_data[stock_code].index:
                continue
            
            stock_row = self.prepared_data[stock_code].loc[date]
            signal = self.strategy.generate_signal(stock_row, self.holdings, stock_code)
            
            if signal['type'] == 'BUY' and self.holdings.get(stock_code, 0) == 0:
                investment_amount = self.cash * 0.10
                quantity = int(investment_amount / stock_row['stck_clpr'])
                if quantity > 0:
                    self._execute_trade(date, stock_code, stock_row['stck_clpr'], quantity)

            elif signal['type'] == 'SELL' and self.holdings.get(stock_code, 0) > 0:
                quantity = self.holdings[stock_code]
                self._execute_trade(date, stock_code, stock_row['stck_clpr'], -quantity)

    def get_portfolio_value(self, prices):
        holdings_value = sum(self.holdings.get(c, 0) * prices.get(c, 0) for c in self.holdings)
        return self.cash + holdings_value

    def is_event_date(self, current_date, last_event_date, frequency):
        if last_event_date is None: return True
        if frequency == 'monthly': return current_date.month != last_event_date.month
        if frequency == 'quarterly': return current_date.quarter != last_event_date.quarter
        if frequency == 'annually': return current_date.year != last_event_date.year
        return False

    def run(self, start_date, end_date):
        """Runs the full portfolio backtest simulation."""
        try: ka.auth()
        except Exception as e:
            logger.error(f"❌ KIS API authentication failed: {e}"); return None, None

        price_data = self._prepare_all_data(start_date, end_date)
        if price_data is None or price_data.empty: return None, None

        logger.info("Starting simulation...")
        
        self.portfolio_history.append({
            'date': price_data.index[0] - pd.Timedelta(days=1), 
            'total_value': self.initial_cash,
            'daily_return': 0,
            'cash_flow': self.initial_cash 
        })

        for date, prices in price_data.iterrows():
            start_of_day_value = self.portfolio_history[-1]['total_value']
            cash_flow = 0

            if self.is_event_date(date, self.last_investment_date, self.periodic_investment['frequency']):
                if self.portfolio_history[-1]['date'] < date: # Ensure not on first day
                    self.cash += self.periodic_investment['amount']
                    cash_flow = self.periodic_investment['amount']
                    self.last_investment_date = date
                    logger.info(f"{date.date()}: Added periodic investment of {cash_flow:,.0f} KRW.")

            if self.rebalancing_frequency != 'none':
                if self.is_event_date(date, self.last_rebalance_date, self.rebalancing_frequency):
                    self._rebalance_with_filter(date, prices)
            else:
                if self.strategy:
                    self._trade_on_signals(date, prices)
            
            end_of_day_value = self.get_portfolio_value(prices)
            
            denominator = start_of_day_value + cash_flow
            daily_return = (end_of_day_value / denominator) - 1 if denominator != 0 else 0
            
            self.portfolio_history.append({
                'date': date, 
                'total_value': end_of_day_value,
                'daily_return': daily_return,
                'cash_flow': cash_flow
            })

        logger.info("✓ Simulation finished.")
        return self.generate_report(price_data)

    def generate_report(self, price_data):
        """Generates a consolidated performance report with structured, time-weighted metrics."""
        if len(self.portfolio_history) < 2: return None, None
        history_df = pd.DataFrame(self.portfolio_history).set_index('date')
        history_df = history_df.iloc[1:] # Remove the pre-run day

        history_df['cumulative_return'] = (1 + history_df['daily_return']).cumprod()
        total_return_pct = (history_df['cumulative_return'].iloc[-1] - 1) * 100

        num_days = (history_df.index[-1] - history_df.index[0]).days
        num_years = num_days / 365.25
        cagr = (history_df['cumulative_return'].iloc[-1] ** (1 / num_years) - 1) * 100 if num_years > 0 else total_return_pct

        history_df['peak_return'] = history_df['cumulative_return'].cummax()
        history_df['drawdown'] = (history_df['cumulative_return'] - history_df['peak_return']) / history_df['peak_return']
        max_drawdown_pct = history_df['drawdown'].min() * 100

        yearly_returns = history_df['cumulative_return'].resample('A').last().pct_change().dropna()
        best_year_pct = yearly_returns.max() * 100 if not yearly_returns.empty else 0
        worst_year_pct = yearly_returns.min() * 100 if not yearly_returns.empty else 0

        # --- Fair Benchmark Calculation (with cash flows) ---
        benchmark_daily_returns = (price_data.pct_change() * list(self.portfolio_weights.values())).sum(axis=1)
        
        # Calculate benchmark value over time for the plot
        benchmark_values = []
        benchmark_sod_value = self.initial_cash 
        for date, row in history_df.iterrows():
            cash_flow = row['cash_flow']
            daily_return = benchmark_daily_returns.get(date, 0)
            benchmark_eod_value = (benchmark_sod_value + cash_flow) * (1 + daily_return)
            benchmark_values.append(benchmark_eod_value)
            benchmark_sod_value = benchmark_eod_value
        benchmark_series = pd.Series(benchmark_values, index=history_df.index)

        # Calculate benchmark's Time-Weighted Return (TWR) for the report metric
        benchmark_twr_series = (1 + benchmark_daily_returns[history_df.index]).cumprod()
        buy_and_hold_return_pct = (benchmark_twr_series.iloc[-1] - 1) * 100 if not benchmark_twr_series.empty else 0
        
        # Determine strategy name for the report
        strategy_name = "None (Pure Rebalancing)"
        if self.strategy:
            strategy_name = self.strategy.__class__.__name__

        # --- Assemble Report Dictionary ---
        final_value = history_df['total_value'].iloc[-1]
        total_additional_investment = history_df['cash_flow'].sum()
        net_profit = final_value - self.initial_cash - total_additional_investment
        
        report_list = [
            ("Initial Capital", f"{self.initial_cash:,.0f} KRW"),
            ("Total Additional Investment", f"{total_additional_investment:,.0f} KRW"),
            ("Final Portfolio Value", f"{final_value:,.0f} KRW"),
            ("Net Profit", f"{net_profit:,.0f} KRW"),
            ("Total Return (Time-Weighted)", f"{total_return_pct:+.2f}%"),
            ("Buy & Hold Benchmark Return", f"{buy_and_hold_return_pct:+.2f}%"),
            ("Annualized Return (CAGR)", f"{cagr:+.2f}%"),
            ("Max Drawdown (MDD)", f"{max_drawdown_pct:,.2f}%"),
            ("Best Year's Return", f"{best_year_pct:+.2f}%"),
            ("Worst Year's Return", f"{worst_year_pct:+.2f}%"),
            ("Strategy", strategy_name),
            ("Total Trades Executed", f"{len(self.trades)}"),
            ("Period", f"{history_df.index[0].date()} to {history_df.index[-1].date()}"),
        ]

        plot_data = self._generate_plot(history_df, benchmark_series)

        return report_list, plot_data

    def _generate_plot(self, history_df, benchmark_values):
        """Generates the performance plot as a base64 encoded SVG."""
        try:
            plt.style.use('seaborn-v0_8-darkgrid')
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 10), gridspec_kw={'height_ratios': [3, 1]})
            
            ax1.plot(history_df.index, history_df['total_value'], label='Strategy Performance', color='royalblue', linewidth=2)
            ax1.plot(benchmark_values.index, benchmark_values, label='Buy & Hold Benchmark', color='grey', linestyle='--')
            ax1.set_title('Portfolio Value Over Time', fontsize=16)
            ax1.set_ylabel('Portfolio Value (KRW)')
            ax1.legend(); ax1.grid(True)
            ax1.yaxis.set_major_formatter(FuncFormatter(lambda x, p: f'{x:,.0f}'))
            
            ax2.fill_between(history_df.index, history_df['drawdown'] * 100, 0, color='red', alpha=0.3)
            ax2.set_title('Portfolio Drawdown', fontsize=12)
            ax2.set_ylabel('Drawdown (%)')
            ax2.set_xlabel('Date')
            ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, p: f'{x:,.0f}%'))
            ax2.grid(True)

            plt.tight_layout()
            
            img_buffer = StringIO()
            plt.savefig(img_buffer, format='svg')
            plt.close(fig)
            img_buffer.seek(0)
            plot_base64 = base64.b64encode(img_buffer.getvalue().encode('utf-8')).decode('utf-8')
            return f'data:image/svg+xml;base64,{plot_base64}'
        except Exception as e:
            logger.error(f"Error generating plot: {e}"); return None
