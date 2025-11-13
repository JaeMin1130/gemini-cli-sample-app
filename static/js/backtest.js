document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Elements ---
    const stockSearchInput = document.getElementById('stock-search');
    const searchResultsContainer = document.getElementById('search-results');
    const portfolioListContainer = document.getElementById('portfolio-list');
    const totalWeightEl = document.getElementById('total-weight');
    const weightErrorEl = document.getElementById('weight-error');
    const backtestForm = document.getElementById('backtest-form');
    const runBtn = document.getElementById('run-backtest-btn');
    
    const errorMsgEl = document.getElementById('error-message');
    const successMsgEl = document.getElementById('success-message');
    const runningEl = document.getElementById('running');
    const resultsEl = document.getElementById('results');
    const chartContainer = document.getElementById('chart-container');
    const reportContainer = document.getElementById('report-container');

    // --- State ---
    let portfolio = {}; // e.g., { '005930': { name: 'Samsung', weight: 50 } }
    let searchAbortController = null;

    // --- Functions ---

    /**
     * Renders the report data into a table
     * @param {Array<Array<string>>} reportData - An array of [key, value] pairs for report metrics
     */
    const renderReportTable = (reportData) => {
        let tableHtml = '<table class="report-table">';
        for (const [key, value] of reportData) {
            tableHtml += `
                <tr>
                    <th>${key}</th>
                    <td>${value}</td>
                </tr>
            `;
        }
        tableHtml += '</table>';
        reportContainer.innerHTML = tableHtml;
    };

    const noStocksMessage = document.getElementById('no-stocks-message');

    /**
     * Renders the portfolio list based on the current state
     */
    const renderPortfolio = () => {
        // Clear only the stock items, not the "no stocks" message
        portfolioListContainer.querySelectorAll('.portfolio-item').forEach(el => el.remove());

        const hasStocks = Object.keys(portfolio).length > 0;
        noStocksMessage.classList.toggle('hidden', hasStocks);
        portfolioListContainer.classList.toggle('is-empty', !hasStocks);

        if (hasStocks) {
            for (const code in portfolio) {
                const stock = portfolio[code];
                const item = document.createElement('div');
                item.className = 'portfolio-item';
                item.dataset.stockCode = code;
                item.innerHTML = `
                    <div class="portfolio-item-info">
                        <div class="name">${stock.name}</div>
                        <div class="code">${code}</div>
                    </div>
                    <div class="weight-input-wrapper">
                        <input type="number" class="weight-input" value="${stock.weight}" min="0" max="100" step="1">
                        <span class="percent-sign">%</span>
                    </div>
                    <button type="button" class="remove-stock-btn">&times;</button>
                `;
                portfolioListContainer.appendChild(item);
            }
        }
        updateTotalWeight();
    };

    /**
     * Updates the total weight display and checks for errors
     */
    const updateTotalWeight = () => {
        const total = Object.values(portfolio).reduce((sum, stock) => sum + stock.weight, 0);
        totalWeightEl.textContent = total;
        if (total > 100) {
            totalWeightEl.style.color = '#e74c3c';
            weightErrorEl.classList.remove('hidden');
            runBtn.disabled = true;
        } else {
            totalWeightEl.style.color = 'inherit';
            weightErrorEl.classList.add('hidden');
            runBtn.disabled = Object.keys(portfolio).length === 0;
        }
    };

    /**
     * Adds a stock to the portfolio
     * @param {string} code - Stock code
     * @param {string} name - Stock name
     */
    const addStockToPortfolio = (code, name) => {
        if (portfolio[code]) {
            alert('Stock is already in the portfolio.');
            return;
        }
        portfolio[code] = { name, weight: 0 };
        renderPortfolio();
    };

    // --- Event Listeners ---

    /**
     * Handle search input
     */
    stockSearchInput.addEventListener('input', async (e) => {
        const query = e.target.value.trim();

        if (searchAbortController) {
            searchAbortController.abort();
        }
        searchAbortController = new AbortController();

        if (query.length < 1) {
            searchResultsContainer.classList.add('hidden');
            return;
        }

        try {
            const response = await fetch(`/api/search-stocks?q=${encodeURIComponent(query)}`, {
                signal: searchAbortController.signal
            });
            const data = await response.json();
            
            searchResultsContainer.innerHTML = data.map(stock => `
                <div class="result-item" data-code="${stock.code}" data-name="${stock.name}">
                    <strong>${stock.code}</strong> - ${stock.name}
                </div>
            `).join('');
            searchResultsContainer.classList.remove('hidden');
        } catch (error) {
            if (error.name !== 'AbortError') {
                console.error('Search fetch error:', error);
            }
        }
    });

    /**
     * Handle clicking on a search result
     */
    searchResultsContainer.addEventListener('click', (e) => {
        const item = e.target.closest('.result-item');
        if (item) {
            const { code, name } = item.dataset;
            addStockToPortfolio(code, name);
            stockSearchInput.value = '';
            searchResultsContainer.classList.add('hidden');
        }
    });

    /**
     * Handle portfolio list interactions (remove stock, update weight)
     */
    portfolioListContainer.addEventListener('click', (e) => {
        if (e.target.classList.contains('remove-stock-btn')) {
            const item = e.target.closest('.portfolio-item');
            const stockCode = item.dataset.stockCode;
            delete portfolio[stockCode];
            renderPortfolio();
        }
    });

    portfolioListContainer.addEventListener('input', (e) => {
        if (e.target.classList.contains('weight-input')) {
            const item = e.target.closest('.portfolio-item');
            const stockCode = item.dataset.stockCode;
            const newWeight = parseInt(e.target.value, 10) || 0;
            portfolio[stockCode].weight = newWeight;
            updateTotalWeight();
        }
    });

    /**
     * Handle form submission
     */
    backtestForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const strategy = document.getElementById('strategy').value;
        const rebalancing_frequency = document.getElementById('rebalancing-freq').value;

        if (strategy === 'none' && rebalancing_frequency === 'none') {
            alert('If "Strategy" is set to "None", you must select a "Rebalancing Period" (e.g., Monthly, Quarterly).');
            return;
        }
        
        const totalWeight = Object.values(portfolio).reduce((sum, stock) => sum + stock.weight, 0);
        if (totalWeight > 100) {
            alert('Total portfolio weight cannot exceed 100%.');
            return;
        }
        if (totalWeight <= 0) {
            alert('Please add stocks to your portfolio and assign weights.');
            return;
        }

        // Hide messages and results, show spinner
        errorMsgEl.classList.add('hidden');
        successMsgEl.classList.add('hidden');
        resultsEl.classList.add('hidden');
        runningEl.classList.remove('hidden');
        runBtn.disabled = true;
        runBtn.textContent = 'Running...';

        const formData = {
            portfolio: portfolio,
            initial_investment: parseInt(document.getElementById('initial-investment').value, 10),
            start_date: document.getElementById('start-date').value,
            end_date: document.getElementById('end-date').value,
            strategy: document.getElementById('strategy').value,
            periodic_investment: {
                frequency: document.getElementById('periodic-investment-freq').value,
                amount: parseInt(document.getElementById('periodic-investment-amount').value, 10) || 0
            },
            rebalancing_frequency: document.getElementById('rebalancing-freq').value
        };

        try {
            const response = await fetch('/run-backtest', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(formData)
            });

            const data = await response.json();

            if (data.success) {
                renderReportTable(data.report);
                chartContainer.innerHTML = `<img src="${data.plot_url}" alt="Portfolio Performance Chart">`;
                resultsEl.classList.remove('hidden');
                successMsgEl.textContent = 'Backtest completed successfully!';
                successMsgEl.classList.remove('hidden');
            } else {
                errorMsgEl.textContent = 'Error: ' + (data.error || 'An unknown error occurred.');
                errorMsgEl.classList.remove('hidden');
            }
        } catch (error) {
            errorMsgEl.textContent = 'A network error occurred. Please try again. ' + error.message;
            errorMsgEl.classList.remove('hidden');
        } finally {
            runningEl.classList.add('hidden');
            runBtn.disabled = false;
            runBtn.textContent = 'Run Portfolio Backtest';
        }
    });

    // --- Initial Render ---
    // Check sessionStorage for a stock passed from the search page
    const stockFromSearch = sessionStorage.getItem('selectedStock');
    if (stockFromSearch) {
        try {
            const stock = JSON.parse(stockFromSearch);
            if (stock && stock.code && stock.name) {
                addStockToPortfolio(stock.code, stock.name);
            }
        } catch (e) {
            console.error('Error parsing selectedStock from sessionStorage:', e);
        } finally {
            sessionStorage.removeItem('selectedStock'); // Clear it after use
        }
    }
    renderPortfolio();
});
