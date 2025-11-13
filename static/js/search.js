document.addEventListener("DOMContentLoaded", () => {
  // --- DOM Element References ---
  const searchInput = document.getElementById("stock-search");
  const resultsContainer = document.getElementById("results"); // Autocomplete results
  const stockDetailsContainer = document.getElementById("stock-details"); // Main details card
  const stockNameHeader = document.getElementById("stock-name"); // H2 for stock name
  const detailsContent = document.querySelector(".detail-grid"); // Container for dynamic detail items
  const errorMessageDiv = document.getElementById("error-message");
  const successMessageDiv = document.getElementById("success-message");
  const searchLoadingSpinner = document.getElementById("search-loading-spinner"); // New spinner for search
  const detailsLoadingSpinner = document.getElementById("details-loading-spinner"); // New spinner for details
  const backtestBtn = document.getElementById("backtest-btn");

  let selectedStock = null;

  // --- Utility Functions (adapted from reference and existing) ---
  function show(element) {
    element.style.display = "block";
  }
  function hide(element) {
    element.style.display = "none";
  }

  // Ensure stock details are hidden on initial load
  hide(stockDetailsContainer);

  function displayError(message, containerElement) {
    containerElement.textContent = message;
    show(containerElement);
    setTimeout(() => hide(containerElement), 5000);
  }

  function displaySuccess(message, containerElement) {
    containerElement.textContent = message;
    show(containerElement);
    setTimeout(() => hide(containerElement), 3000);
  }

  function showLoading(isLoading, spinnerElement) {
    if (isLoading) show(spinnerElement);
    else hide(spinnerElement);
  }

  function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
      const later = () => {
        clearTimeout(timeout);
        func(...args);
      };
      clearTimeout(timeout);
      timeout = setTimeout(later, wait);
    };
  }

  function formatValue(value, key) {
    if (value === null || value === undefined || value === "") {
      return "N/A";
    }

    // Check if the value is a date string (e.g., "YYYYMMDD")
    // This regex checks for 8 digits.
    if (typeof value === "string" && value.match(/^\d{8}$/)) {
      const year = value.substring(0, 4);
      const month = value.substring(4, 6);
      const day = value.substring(6, 8);
      return `${year}-${month}-${day}`;
    }

    const num = parseFloat(value);
    if (isNaN(num)) return value; // Return as is if not a number

    // Specific formatting for certain keys
    if (key.includes("prpr") || key.includes("oprc") || key.includes("hgpr") || key.includes("lwpr") || key.includes("avls")) {
      return num.toLocaleString("ko-KR"); // Format as number with commas
    }
    if (key.includes("vol") || key.includes("qty") || key.includes("pbmn")) {
      // Added 'qty' and 'pbmn' for volume/amount
      return num.toLocaleString("ko-KR"); // Format as number with commas
    }
    if (key.includes("ctrt") || key.includes("rate")) {
      // Added 'rate' for percentage rates
      return num.toFixed(2) + "%"; // Percentage with 2 decimal places
    }
    if (key.includes("per") || key.includes("pbr") || key.includes("eps") || key.includes("bps")) {
      return num.toFixed(2); // Two decimal places for PER/PBR/EPS/BPS
    }
    return value; // Default to raw value
  }

  // --- Search Functionality ---
  const searchStocksDebounced = debounce(async (query) => {
    if (query.length < 1) {
      hide(resultsContainer);
      return;
    }

    showLoading(true, searchLoadingSpinner);
    hide(resultsContainer);
    resultsContainer.innerHTML = "";
    hide(errorMessageDiv);

    try {
      const response = await fetch(`/api/search-stocks?q=${encodeURIComponent(query)}`);
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || "Search failed");
      }
      const stocks = await response.json();
      displaySearchResults(stocks);
    } catch (error) {
      displayError(`Search error: ${error.message}`, errorMessageDiv);
    } finally {
      showLoading(false, searchLoadingSpinner);
    }
  }, 300);

  searchInput.addEventListener("input", (e) => {
    searchStocksDebounced(e.target.value.trim());
  });

  function displaySearchResults(results) {
    resultsContainer.innerHTML = "";

    if (results.length === 0) {
      resultsContainer.innerHTML = '<div class="result-item" style="color: #999;">No results found</div>';
      show(resultsContainer);
      return;
    }

    results.slice(0, 10).forEach((stock) => {
      const div = document.createElement("div");
      div.className = "result-item";
      div.innerHTML = `<strong>${stock.code}</strong> - ${stock.name}`;
      div.onclick = () => selectStock(stock);
      resultsContainer.appendChild(div);
    });

    show(resultsContainer);
  }

  async function selectStock(stock) {
    selectedStock = stock;
    searchInput.value = `${stock.code} - ${stock.name}`;
    hide(resultsContainer);
    hide(errorMessageDiv);
    hide(successMessageDiv);

    stockNameHeader.textContent = `${stock.name} (${stock.code})`;
    detailsContent.innerHTML = "";
    showLoading(true, detailsLoadingSpinner);
    hide(stockDetailsContainer); // Hide details container until content is ready

    try {
      const response = await fetch(`/api/stock/${stock.code}`);
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || "Failed to fetch details");
      }
      const details = await response.json();

      displayStockDetails(details);
      show(stockDetailsContainer); // Show details container after content is rendered
      displaySuccess(`Stock ${stock.name} loaded successfully!`, successMessageDiv);

      // Set session storage for backtest button
      backtestBtn.onclick = () => {
        sessionStorage.setItem(
          "selectedStock",
          JSON.stringify({
            code: stock.code,
            name: stock.name,
          })
        );
        window.location.href = "/backtest";
      };
    } catch (error) {
      displayError(`Error fetching stock details: ${error.message}`, errorMessageDiv);
      hide(stockDetailsContainer); // Keep details hidden on error
    } finally {
      showLoading(false, detailsLoadingSpinner);
    }
  }

  function displayStockDetails(details) {
    const fieldsToShow = {
      // ===== 핵심 시세 정보 (Core Price Information) =====
      stck_oprc: "시가", // Open
      stck_prpr: "현재가", // Current Price
      prdy_vrss: "전일대비", // Change
      prdy_ctrt: "등락률(%)", // Change Rate %
      stck_hgpr: "고가", // High
      stck_lwpr: "저가", // Low
      stck_mxpr: "상한가", // Upper Limit
      stck_llam: "하한가", // Lower Limit
      stck_sdpr: "기준가", // Base Price
      stck_sspr: "전일 종가", // Previous Close

      // ===== 거래량 및 시장 정보 (Volume & Market Information) =====
      acml_vol: "누적 거래량", // Volume
      acml_tr_pbmn: "누적 거래대금", // Trading Value
      vol_tnrt: "거래회전율", // Turnover Ratio
      prdy_vrss_vol_rate: "전일대비 거래량 증감률", // Volume Change Rate
      hts_avls: "시가총액(천만원)", // Market Cap
      stac_month: "결산 월",
      rprs_mrkt_kor_name: "시장구분", // Market Name (e.g., KOSPI, KOSDAQ)
      bstp_kor_isnm: "업종명", // Industry

      // ===== 재무 지표 (Financial Ratios) =====
      per: "PER", // Price-to-Earnings Ratio
      pbr: "PBR", // Price-to-Book Ratio
      // 'eps': 'EPS', // Earnings per Share
      // 'bps': 'BPS', // Book Value per Share

      // ===== 52주 및 기간별 최고/최저가 (52-Week & Period High/Low) =====
      w52_hgpr: "52주 최고가", // 52 Week High
      w52_hgpr_date: "52주 최고가일", // 52 Week High Date
      w52_lwpr: "52주 최저가", // 52 Week Low
      w52_lwpr_date: "52주 최저가일", // 52 Week Low Date
      w52_hgpr_vrss_prpr_ctrt: "52주 최고가 대비 등락률", // Change from 52W High
      w52_lwpr_vrss_prpr_ctrt: "52주 최저가 대비 등락률", // Change from 52W Low
      d250_hgpr: "250일 최고가", // 250-Day High
      d250_lwpr: "250일 최저가", // 250-Day Low

      // ===== 투자자별 매매동향 (Investor Trading Trends - simplified) =====
      frgn_hldn_qty: "외국인 보유수량", // Foreign Holdings
      frgn_ntby_qty: "외국인 순매수수량", // Foreign Net Buy Quantity
      hts_frgn_ehrt: "외국인 보유비율", // Foreign Ownership Ratio
      pgtr_ntby_qty: "프로그램 순매수수량", // Program Net Buy Quantity

      // ===== 기타 중요 정보 (Other Important Information) =====
      crdt_able_yn: "신용거래 가능 여부", // Margin Trading Available
      invt_caful_yn: "투자유의 여부", // Investment Caution
      mrkt_warn_cls_code: "시장경고", // Market Warning Code
      mang_issu_cls_code: "관리종목", // Managed Issue Code
      temp_stop_yn: "거래정지 여부", // Temporary Halt
    };

    // Helper to convert snake_case to Title Case
    function formatLabel(key) {
      if (fieldsToShow[key]) {
        return fieldsToShow[key];
      }
      // Fallback for any keys not explicitly defined (should not happen if fieldsToShow is comprehensive)
      return key
        .split("_")
        .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
        .join(" ");
    }

    let tableHTML = '<table class="stock-details-table">';
    tableHTML += "<tbody>"; // No explicit <thead> for this layout

    let rowContent = "";
    let itemCount = 0;

    // Iterate only over fieldsToShow keys
    for (const key in fieldsToShow) {
      if (details.hasOwnProperty(key) && details[key] !== undefined && details[key] !== null) {
        let value = formatValue(details[key], key);
        let valueClass = "";
        if (key === "prdy_vrss" || key === "prdy_ctrt") {
          const numericValue = parseFloat(details[key]);
          if (numericValue > 0) valueClass = "positive";
          if (numericValue < 0) valueClass = "negative";
        }

        rowContent += `
                    <th>${formatLabel(key)}</th>
                    <td class="${valueClass}">${value}</td>
                `;
        itemCount++;

        // If we have two items, close the row and start a new one
        if (itemCount % 2 === 0) {
          tableHTML += `<tr>${rowContent}</tr>`;
          rowContent = "";
        }
      }
    }

    // Add any remaining item if itemCount is odd
    if (itemCount % 2 !== 0) {
      rowContent += `<th></th><td></td>`; // Fill empty cell to complete the row
      tableHTML += `<tr>${rowContent}</tr>`;
    }

    tableHTML += "</tbody></table>";
    detailsContent.innerHTML = tableHTML;
  }

  // Close autocomplete when clicking outside
  document.addEventListener("click", (e) => {
    if (e.target !== searchInput && !resultsContainer.contains(e.target)) {
      hide(resultsContainer);
    }
  });
});
