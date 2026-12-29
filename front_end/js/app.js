/**
 * Freelance Radar dashboard controller.
 */

import {
    getMetadata,
    getPeriods,
    getAnalytics,
    getPeriodMetadata
} from "./supabase.js";

/**
 * Single source of truth for mutable dashboard data.
 */
const state = {
    metadata: null,         // global metadata (analysis_metadata.json)
    periodMetadata: null,   // metadata.json inside the selected period folder
    reports: [],            // available report rows for the selected type
    selectedType: "monthly",
    selectedPeriod: null,
    analytics: [],          // skill records for the selected report
    searchQuery: "",
    sortField: "demand",
    sortDirection: "desc",
    currentPage: 1,
    pageSize: 25
};

const els = {};

/* ==========================================================================
   Initialization
   ========================================================================== */

function cacheElements() {
    els.status = document.getElementById("status");
    els.errorBanner = document.getElementById("error-banner");
    els.typeSelect = document.getElementById("type-select");
    els.periodSelect = document.getElementById("period-select");

    els.statJobsValue = document.getElementById("stat-jobs-value");
    els.statJobsSub = document.getElementById("stat-jobs-sub");
    els.statSkillsValue = document.getElementById("stat-skills-value");
    els.statCoverageValue = document.getElementById("stat-coverage-value");
    els.statCoverageBar = document.getElementById("stat-coverage-bar");
    els.statReportsValue = document.getElementById("stat-reports-value");
    els.statReportsSub = document.getElementById("stat-reports-sub");

    els.topDemandChart = document.getElementById("top-demand-chart");
    els.keyAnalytics = document.getElementById("key-analytics");
    els.metadataGrid = document.getElementById("metadata-grid");

    els.table = document.getElementById("analytics-table");
    els.tableBody = document.getElementById("table-body");
    els.searchInput = document.getElementById("search-input");
    els.pageSizeSelect = document.getElementById("page-size-select");
    els.paginationInfo = document.getElementById("pagination-info");
    els.pageInfo = document.getElementById("page-info");
    els.prevBtn = document.getElementById("prev-btn");
    els.nextBtn = document.getElementById("next-btn");
    els.totalRecords = document.getElementById("total-records");
}

function attachEventListeners() {
    els.typeSelect.addEventListener("change", handleTypeChange);
    els.periodSelect.addEventListener("change", handlePeriodChange);
    els.searchInput.addEventListener("input", handleSearchInput);
    els.pageSizeSelect.addEventListener("change", handlePageSizeChange);
    els.prevBtn.addEventListener("click", handlePrevPage);
    els.nextBtn.addEventListener("click", handleNextPage);
    els.table.addEventListener("click", handleSortClick);
}

async function init() {
    cacheElements();
    attachEventListeners();
    setStatus("Loading reports…", "loading");

    try {
        await loadMetadata();
    } catch (error) {
        setStatus("Data unavailable", "error");
        showError(`Could not load analyzer metadata: ${error.message}`);
        return;
    }

    await loadReportsForType(state.selectedType);
}

/* ==========================================================================
   Data loading
   ========================================================================== */

async function loadMetadata() {
    state.metadata = await getMetadata();
    renderStatistics();
    renderMetadataSection();
}

/**
 * Rebuilds the period selector from state.reports.
 */
function updatePeriodSelector() {
    const select = els.periodSelect;
    select.innerHTML = "";

    if (state.reports.length === 0) {
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = "No reports available";
        select.appendChild(placeholder);
        select.disabled = true;
        return;
    }

    for (const report of state.reports) {
        const option = document.createElement("option");
        option.value = report.period;
        option.textContent = report.period;
        select.appendChild(option);
    }

    select.disabled = false;
}

async function loadReportsForType(type) {
    state.selectedType = type;
    hideError();
    setStatus("Loading reports…", "loading");

    let reports;
    try {
        reports = await getPeriods(type);
    } catch (error) {
        state.reports = [];
        state.analytics = [];
        state.periodMetadata = null;
        state.selectedPeriod = null;
        updatePeriodSelector();
        renderMarketSignals();
        renderTableAndPagination();
        setStatus("Data unavailable", "error");
        showError(`Could not load report list: ${error.message}`);
        return;
    }

    state.reports = reports;
    updatePeriodSelector();

    if (reports.length === 0) {
        state.analytics = [];
        state.periodMetadata = null;
        state.selectedPeriod = null;
        renderMarketSignals();
        renderTableAndPagination();
        setStatus("No reports available", "empty");
        return;
    }

    state.selectedPeriod = reports[0].period;
    els.periodSelect.value = state.selectedPeriod;

    await loadSelectedReport();
}

async function loadSelectedReport() {
    const report = state.reports.find(r => r.period === state.selectedPeriod);

    if (!report) {
        setStatus("No reports available", "empty");
        return;
    }

    setStatus("Loading reports…", "loading");
    hideError();

    try {
        const [analytics, periodMetadata] = await Promise.all([
            getAnalytics(report),
            getPeriodMetadata(report).catch(() => null)
        ]);
        state.analytics = analytics;
        state.periodMetadata = periodMetadata;
    } catch (error) {
        state.analytics = [];
        state.periodMetadata = null;
        renderMarketSignals();
        renderTableAndPagination();
        setStatus("Data unavailable", "error");
        showError(`Could not download the selected report: ${error.message}`);
        return;
    }

    state.currentPage = 1;
    state.searchQuery = "";
    els.searchInput.value = "";

    renderStatistics();
    renderMetadataSection();
    renderMarketSignals();
    renderTableAndPagination();
    updateSortIndicators();
    setStatus("Connected", "connected");
}

/* ==========================================================================
   Rendering — statistics
   ========================================================================== */

/**
 * Renders the four analyzer statistics cards.
 *
 * Cards 1–3 use per-period metadata when available, falling back to
 * global metadata for missing fields. Card 4 always uses global metadata
 * (the report count is not a per-period value).
 */
function renderStatistics() {
    const root = state.metadata || {};
    const period = state.periodMetadata || {};

    const jobsAnalyzed = period.jobs_analyzed ?? root.jobs_analyzed;
    const totalJobs = period.total_jobs ?? root.total_jobs;
    const skillsAnalyzed = period.skills_analyzed ?? root.skills_analyzed;

    els.statJobsValue.textContent = formatNumber(jobsAnalyzed);
    els.statJobsSub.textContent = `of ${formatNumber(totalJobs)} total jobs`;

    els.statSkillsValue.textContent = formatNumber(skillsAnalyzed);

    const coverage = totalJobs > 0 ? (jobsAnalyzed / totalJobs) * 100 : 0;
    els.statCoverageValue.textContent = `${coverage.toFixed(1)}%`;
    els.statCoverageBar.style.width = `${Math.min(coverage, 100)}%`;

    const monthlyReports = root.monthly_reports || 0;
    const yearlyReports = root.yearly_reports || 0;
    els.statReportsValue.textContent = formatNumber(monthlyReports + yearlyReports);
    els.statReportsSub.textContent =
        `${formatNumber(monthlyReports)} monthly · ${formatNumber(yearlyReports)} yearly`;
}

/* ==========================================================================
   Rendering — metadata
   ========================================================================== */

function renderMetadataSection() {
    const root = state.metadata;
    if (!root) return;

    const rows = [
        ["Analysis timestamp", formatTimestamp(root.analyzed_at)],
        ["Total jobs", formatNumber(root.total_jobs)],
        ["Jobs analyzed", formatNumber(root.jobs_analyzed)],
        ["Skills analyzed", formatNumber(root.skills_analyzed)],
        ["Jobs not analyzed", formatNumber(root.jobs_not_analyzed)],
        ["Private jobs", formatNumber(root.private_jobs)],
        ["New jobs since previous analysis", formatNumber(root.new_jobs_since_previous_analysis)],
        ["Previous analysis exists", root.previous_analysis_exists ? "Yes" : "No"],
        ["Monthly reports", formatNumber(root.monthly_reports)],
        ["Yearly reports", formatNumber(root.yearly_reports)]
    ];

    // Append every field from the selected period's metadata.json so
    // whatever schema it uses is visible.
    const period = state.periodMetadata;
    if (period && typeof period === "object") {
        rows.push([`Selected period: ${state.selectedPeriod}`, ""]);
        for (const [key, value] of Object.entries(period)) {
            rows.push([key, formatFieldValue(value)]);
        }
    }

    els.metadataGrid.innerHTML = rows
        .map(([label, value]) => `
            <div class="meta-item">
                <span class="meta-label">${escapeHtml(label)}</span>
                <span class="meta-value">${escapeHtml(value)}</span>
            </div>
        `)
        .join("");
}

/* ==========================================================================
   Rendering — market signals
   ========================================================================== */

function renderMarketSignals() {
    renderTopDemandChart();
    renderKeyAnalytics();
}

function renderTopDemandChart() {
    if (state.analytics.length === 0) {
        els.topDemandChart.innerHTML =
            '<p class="empty">No data available for this report.</p>';
        return;
    }

    const sorted = [...state.analytics]
        .filter(skill => typeof skill.demand === "number")
        .sort((a, b) => b.demand - a.demand)
        .slice(0, 8);

    if (sorted.length === 0) {
        els.topDemandChart.innerHTML =
            '<p class="empty">No demand data available.</p>';
        return;
    }

    const maxDemand = sorted[0].demand || 1;

    els.topDemandChart.innerHTML = sorted
        .map(skill => {
            const width = (skill.demand / maxDemand) * 100;
            return `
                <div class="bar-row">
                    <span class="bar-label" title="${escapeHtml(skill.name)}">${escapeHtml(skill.name)}</span>
                    <div class="bar-track">
                        <div class="bar-fill" style="width: ${width.toFixed(2)}%"></div>
                    </div>
                    <span class="bar-value">${formatNumber(skill.demand)}</span>
                </div>
            `;
        })
        .join("");
}

function renderKeyAnalytics() {
    if (state.analytics.length === 0) {
        els.keyAnalytics.innerHTML =
            '<p class="empty">No data available for this report.</p>';
        return;
    }

    const topDemand = findMax(state.analytics, "demand");
    const topPrice = findMax(state.analytics, "median_price");
    const topRatio = findMax(state.analytics, "demand_to_offer");

    const items = [];

    if (topDemand) {
        items.push({
            label: "Highest demand",
            skill: topDemand.name,
            value: formatNumber(topDemand.demand)
        });
    }
    if (topPrice) {
        items.push({
            label: "Highest median price",
            skill: topPrice.name,
            value: formatPrice(topPrice.median_price)
        });
    }
    if (topRatio) {
        items.push({
            label: "Highest demand-to-bid ratio",
            skill: topRatio.name,
            value: formatPercent(topRatio.demand_to_offer)
        });
    }

    els.keyAnalytics.innerHTML = items
        .map(item => `
            <div class="key-item">
                <span class="key-label">${escapeHtml(item.label)}</span>
                <span class="key-skill">${escapeHtml(item.skill)}</span>
                <span class="key-value">${escapeHtml(item.value)}</span>
            </div>
        `)
        .join("");
}

/* ==========================================================================
   Rendering — table and pagination
   ========================================================================== */

function getFilteredAndSortedAnalytics() {
    let data = state.analytics;

    if (state.searchQuery) {
        const query = state.searchQuery.toLowerCase();
        data = data.filter(skill =>
            String(skill.name).toLowerCase().includes(query)
        );
    }

    if (state.sortField) {
        const field = state.sortField;
        const direction = state.sortDirection === "asc" ? 1 : -1;

        data = [...data].sort((a, b) => {
            const av = a[field];
            const bv = b[field];

            const aIsNumber = typeof av === "number" && !Number.isNaN(av);
            const bIsNumber = typeof bv === "number" && !Number.isNaN(bv);

            if (aIsNumber && bIsNumber) return (av - bv) * direction;
            if (!aIsNumber && !bIsNumber) {
                return String(av).localeCompare(String(bv)) * direction;
            }
            return aIsNumber ? -1 : 1;
        });
    }

    return data;
}

function renderTableAndPagination() {
    const filtered = getFilteredAndSortedAnalytics();
    const totalFiltered = filtered.length;
    const totalPages = Math.max(1, Math.ceil(totalFiltered / state.pageSize));

    if (state.currentPage > totalPages) state.currentPage = totalPages;
    if (state.currentPage < 1) state.currentPage = 1;

    const start = (state.currentPage - 1) * state.pageSize;
    const pageData = filtered.slice(start, start + state.pageSize);

    if (pageData.length === 0) {
        let message = "No skills to display.";
        if (state.analytics.length === 0) {
            message = "No report data available.";
        } else if (state.searchQuery) {
            message = "No skills match your search.";
        }
        els.tableBody.innerHTML =
            `<tr><td colspan="10" class="empty">${escapeHtml(message)}</td></tr>`;
    } else {
        els.tableBody.innerHTML = pageData
            .map(skill => `
                <tr>
                    <td class="cell-skill">${escapeHtml(skill.name)}</td>
                    <td class="num">${formatNumber(skill.demand)}</td>
                    <td class="num">${formatPrice(skill.median_price)}</td>
                    <td class="num">${formatPrice(skill.median_offer)}</td>
                    <td class="num">${formatNumber(skill.total_offers)}</td>
                    <td class="num">${formatPercent(skill.demand_to_offer)}</td>
                    <td class="num">${formatNumber(skill.demand_rank)}</td>
                    <td class="num">${formatNumber(skill.median_price_rank)}</td>
                    <td class="num">${formatNumber(skill.median_offer_rank)}</td>
                    <td class="num">${formatNumber(skill.demand_to_offer_rank)}</td>
                </tr>
            `)
            .join("");
    }

    if (totalFiltered === 0) {
        els.paginationInfo.textContent = "Showing 0 of 0 records";
    } else {
        const end = Math.min(start + state.pageSize, totalFiltered);
        els.paginationInfo.textContent =
            `Showing ${formatNumber(start + 1)}–${formatNumber(end)} ` +
            `of ${formatNumber(totalFiltered)} records`;
    }

    els.pageInfo.textContent = `Page ${state.currentPage} of ${totalPages}`;
    els.totalRecords.textContent =
        `Total: ${formatNumber(state.analytics.length)} records`;
    els.prevBtn.disabled = state.currentPage <= 1;
    els.nextBtn.disabled = state.currentPage >= totalPages;
}

function updateSortIndicators() {
    els.table.querySelectorAll("th[data-sort]").forEach(th => {
        th.classList.remove("sorted-asc", "sorted-desc");
        if (th.dataset.sort === state.sortField) {
            th.classList.add(
                state.sortDirection === "asc" ? "sorted-asc" : "sorted-desc"
            );
        }
    });
}

/* ==========================================================================
   Event handlers
   ========================================================================== */

async function handleTypeChange() {
    await loadReportsForType(els.typeSelect.value);
}

async function handlePeriodChange() {
    state.selectedPeriod = els.periodSelect.value;
    await loadSelectedReport();
}

function handleSearchInput() {
    state.searchQuery = els.searchInput.value;
    state.currentPage = 1;
    renderTableAndPagination();
}

function handlePageSizeChange() {
    state.pageSize = Number(els.pageSizeSelect.value);
    state.currentPage = 1;
    renderTableAndPagination();
}

function handlePrevPage() {
    if (state.currentPage > 1) {
        state.currentPage--;
        renderTableAndPagination();
    }
}

function handleNextPage() {
    state.currentPage++;
    renderTableAndPagination();
}

function handleSortClick(event) {
    const th = event.target.closest("th[data-sort]");
    if (!th) return;

    const field = th.dataset.sort;

    if (state.sortField === field) {
        state.sortDirection = state.sortDirection === "asc" ? "desc" : "asc";
    } else {
        state.sortField = field;
        state.sortDirection = "desc";
    }

    state.currentPage = 1;
    renderTableAndPagination();
    updateSortIndicators();
}

/* ==========================================================================
   Status and error helpers
   ========================================================================== */

function setStatus(text, variant) {
    els.status.textContent = text;
    els.status.className = `status status-${variant}`;
}

function showError(message) {
    els.errorBanner.textContent = message;
    els.errorBanner.hidden = false;
}

function hideError() {
    els.errorBanner.hidden = true;
}

/* ==========================================================================
   Formatting helpers
   ========================================================================== */

function escapeHtml(value) {
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function formatNumber(value, decimals = 0) {
    if (value === null || value === undefined) return "—";
    const num = Number(value);
    if (Number.isNaN(num)) return "—";
    return num.toLocaleString("en-US", {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
    });
}

function formatPrice(value) {
    return formatNumber(value, 2);
}

function formatPercent(value) {
    if (value === null || value === undefined) return "—";
    const num = Number(value);
    if (Number.isNaN(num)) return "—";
    return `${(num * 100).toFixed(2)}%`;
}

function formatTimestamp(isoString) {
    if (!isoString) return "—";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return "—";
    return date.toLocaleString();
}

/**
 * Generic field formatter for per-period metadata display.
 */
function formatFieldValue(value) {
    if (value === null || value === undefined) return "—";
    if (typeof value === "number") return formatNumber(value);
    if (typeof value === "boolean") return value ? "Yes" : "No";
    return String(value);
}

function findMax(records, field) {
    let best = null;
    for (const record of records) {
        const value = record[field];
        if (typeof value !== "number" || Number.isNaN(value)) continue;
        if (best === null || value > best[field]) {
            best = record;
        }
    }
    return best;
}

/* ==========================================================================
   Bootstrap
   ========================================================================== */

init();