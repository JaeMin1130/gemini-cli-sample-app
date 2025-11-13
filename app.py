import os
import sys

# # Set the current working directory to the script's directory
# script_dir = os.path.dirname(os.path.abspath(__file__))
# os.chdir(script_dir)

# # Add modules to path
# sys.path.insert(0, script_dir)

from flask import Flask, render_template, request, jsonify
from datetime import datetime
import logging

# Import shared modules
from modules.kis_auth import auth, getTREnv
from modules.stock_search import search_stocks, get_stock_details, load_stock_database
from modules.kis_api.kis_kospi_code_mst import kospi_master_download, get_kospi_master_dataframe
from modules.kis_api.kis_kosdaq_code_mst import kosdaq_master_download, get_kosdaq_master_dataframe
from modules.backtester import PortfolioBacktester
from strategy.rsi_strategy import RsiStrategy
from strategy.moving_average_cross_strategy import MovingAverageCrossStrategy
from strategy.mean_reversion_strategy import MeanReversionBollingerBandsStrategy

# Logging setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False
app.config['TEMPLATES_AUTO_RELOAD'] = True

# Define paths for master data Excel files
base_dir = os.getcwd()
file_dir = base_dir + r"\files"
kospi_excel_path = os.path.join(file_dir, 'kospi_code.xlsx')
kosdaq_excel_path = os.path.join(file_dir, 'kosdaq_code.xlsx')

# Initialize KIS Auth and load stock database once at application startup
with app.app_context():
    try:
        auth()
        logger.info("✓ KIS API authenticated successfully")
        
        # Always download and process KOSPI master data at startup
        logger.info("Downloading and processing KOSPI master data...")
        kospi_master_download(file_dir)
        df_kospi = get_kospi_master_dataframe(file_dir)
        df_kospi.to_excel(kospi_excel_path, index=False)
        logger.info(f"✓ KOSPI master data refreshed and saved to {kospi_excel_path}")

        # Always download and process KOSDAQ master data at startup
        logger.info("Downloading and processing KOSDAQ master data...")
        kosdaq_master_download(file_dir)
        df_kosdaq = get_kosdaq_master_dataframe(file_dir)
        df_kosdaq.to_excel(kosdaq_excel_path, index=False)
        logger.info(f"✓ KOSDAQ master data refreshed and saved to {kosdaq_excel_path}")

        os.chdir(base_dir)

        load_stock_database(file_dir)
        logger.info("✓ Stock database loaded successfully")
    except Exception as e:
        logger.error(f"❌ Application initialization failed: {e}")
        # Depending on severity, you might want to sys.exit(1) here
        # For now, we'll just log and let the app try to run,
        # but functionality relying on these might fail.

STRATEGIES = {
    "RsiStrategy": "RSI Strategy",
    "MovingAverageCrossStrategy": "Moving Average Cross",
    "MeanReversionBollingerBandsStrategy": "Mean Reversion (Bollinger Bands)",
}

# ============= HOME & NAVIGATION ROUTES =============
@app.route('/')
def index():
    """Main dashboard"""
    return render_template('index.html', strategies=STRATEGIES)

# ============= SEARCH & DISCOVERY ROUTES =============
@app.route('/search')
def search_page():
    """Stock search page"""
    current_date = datetime.now().strftime('%Y-%m-%d')
    return render_template('search.html', current_date=current_date)

@app.route('/api/search-stocks')
def api_search_stocks():
    """Search endpoint for stock discovery"""
    query = request.args.get('q', '')
    try:
        results = search_stocks(query)
        return jsonify(results)
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/stock/<stock_code>')
def api_get_stock(stock_code):
    """Get detailed stock information"""
    try:
        details = get_stock_details(stock_code)
        return jsonify(details)
    except Exception as e:
        logger.error(f"Error fetching stock {stock_code}: {e}")
        return jsonify({"error": str(e)}), 500

# ============= BACKTESTING ROUTES =============
@app.route('/backtest')
def backtest_page():
    """Backtesting page"""
    current_date = datetime.now().strftime('%Y-%m-%d')
    return render_template('backtest.html',
                          strategies=STRATEGIES,
                          current_date=current_date)

@app.route('/run-backtest', methods=['POST'])
def run_backtest():
    """Runs the new portfolio backtest and returns results."""
    try:
        data = request.get_json()
        
        # Extract data from the request
        portfolio_data = data.get('portfolio', {})
        initial_investment = data.get('initial_investment', 10_000_000) # Default to 10M if not provided
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        strategy_name = data.get('strategy')
        periodic_investment = data.get('periodic_investment')
        rebalancing_frequency = data.get('rebalancing_frequency')

        if not all([portfolio_data, start_date, end_date, strategy_name]):
            return jsonify({"error": "Missing required parameters.", "success": False}), 400
        
        if strategy_name == 'none' and rebalancing_frequency == 'none':
            return jsonify({"error": "If strategy is 'None', a rebalancing frequency must be selected.", "success": False}), 400

        # Prepare portfolio weights
        portfolio_weights = {code: details['weight'] for code, details in portfolio_data.items()}

        strategy_instance = None
        if strategy_name != 'none':
            # Strategy mapping
            strategy_class_map = {
                "RsiStrategy": RsiStrategy,
                "MovingAverageCrossStrategy": MovingAverageCrossStrategy,
                "MeanReversionBollingerBandsStrategy": MeanReversionBollingerBandsStrategy,
            }
            strategy_class = strategy_class_map.get(strategy_name)
            if not strategy_class:
                return jsonify({"error": "Invalid strategy selected.", "success": False}), 400
            strategy_instance = strategy_class()

        # Initialize and run the portfolio backtester
        backtester = PortfolioBacktester(
            portfolio_weights=portfolio_weights,
            strategy=strategy_instance,
            initial_cash=initial_investment,
            periodic_investment=periodic_investment,
            rebalancing_frequency=rebalancing_frequency
        )
        
        report, plot_url = backtester.run(start_date, end_date)

        if report is None:
            return jsonify({"error": "Backtest failed to produce a report. Check logs for details.", "success": False}), 500

        return jsonify({
            "report": report,
            "plot_url": plot_url,
            "success": True
        })

    except Exception as e:
        logger.error(f"Portfolio backtest error: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})

if __name__ == '__main__':
    app.run(debug=True, port=5000, threaded=True)
