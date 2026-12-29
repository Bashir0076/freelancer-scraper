/**
 * Supabase data-access layer for Freelance Radar.
 *
 * Bucket layout inside the "analytics" bucket:
 *   analysis_metadata.json              -- global metadata (bucket root)
 *   monthly/<period>/metadata.json      -- per-period metadata
 *   monthly/<period>/analytics.json     -- per-period skill records
 *   yearly/<period>/metadata.json
 *   yearly/<period>/analytics.json
 */

const CONFIG = {
    url: "https://zhrgryayukvyylismfcs.supabase.co",
    key: "sb_publishable_6rvhPadK6I_GIgqG-I0E6A_LB5qHLuA",
    bucket: "analytics"
};

const METADATA_PATH = "analysis_metadata.json";

/**
 * Fetch a URL and return its parsed JSON body.
 *
 * @param {string} url
 * @param {Object} [options] - fetch() options
 * @returns {Promise<any>}
 */
async function fetchJson(url, options = {}) {
    const res = await fetch(url, { cache: "no-store", ...options });

    if (!res.ok) {
        let detail = "";
        try {
            detail = (await res.json()).message || "";
        } catch (ignored) {
            // Response body was not JSON.
        }
        throw new Error(
            detail ? `${detail} (HTTP ${res.status})` : `HTTP ${res.status}`
        );
    }

    return res.json();
}

/**
 * Public Storage URL for a file path inside the bucket.
 *
 * @param {string} path
 * @returns {string}
 */
function publicFileUrl(path) {
    return `${CONFIG.url}/storage/v1/object/public/${CONFIG.bucket}/${path.replace(/^\/+/, "")}`;
}

/**
 * Fetch the global analyzer metadata (bucket root).
 *
 * @returns {Promise<Object>}
 */
export async function getMetadata() {
    return fetchJson(`${publicFileUrl(METADATA_PATH)}?t=${Date.now()}`);
}

/**
 * List period folders inside <type>/ using Supabase's Storage list API.
 * Listing errors are allowed to propagate so the UI can distinguish a
 * failed request from a successful listing with no reports.
 *
 * @param {"monthly" | "yearly"} type
 * @returns {Promise<Array<{type: string, period: string, storage_path: string}>>}
 */
async function listPeriods(type) {
    if (type !== "monthly" && type !== "yearly") {
        throw new Error(`Unsupported report type: ${type}`);
    }

    const url = `${CONFIG.url}/storage/v1/object/list/${CONFIG.bucket}`;
    const headers = {
        apikey: CONFIG.key,
        Authorization: `Bearer ${CONFIG.key}`,
        "Content-Type": "application/json"
    };

    const pageSize = 1000;
    const rows = [];
    let offset = 0;

    while (true) {
        const page = await fetchJson(url, {
            method: "POST",
            headers,
            body: JSON.stringify({
                prefix: `${type}/`,
                limit: pageSize,
                offset,
                sortBy: { column: "name", order: "asc" }
            })
        });

        if (!Array.isArray(page)) {
            throw new Error("Unexpected response while listing report periods");
        }

        rows.push(...page);
        if (page.length < pageSize) break;
        offset += page.length;
    }

    const periodPattern = type === "monthly" ? /^\d{4}-\d{2}$/ : /^\d{4}$/;
    const periods = new Set();

    for (const row of rows) {
        if (!row || row.id !== null || typeof row.name !== "string") continue;

        // Storage normally returns the immediate child name, but normalize
        // a prefixed name as well to avoid constructing duplicated paths.
        let name = row.name.trim().replace(/^\/+|\/+$/g, "");
        if (name.startsWith(`${type}/`)) name = name.slice(type.length + 1);

        // Ignore files and nested paths; only period directories are valid.
        if (!name || name.includes("/") || !periodPattern.test(name)) continue;
        periods.add(name);
    }

    return [...periods]
        .sort((a, b) => b.localeCompare(a))
        .map(period => ({
            type,
            period,
            storage_path: `${type}/${period}/analytics.json`
        }));
}

async function derivePeriodsFromMetadata(type) {
    let metadata;
    try {
        metadata = await getMetadata();
    } catch (error) {
        return [];
    }

    if (!metadata || typeof metadata !== "object") return [];

    const catalogKey = type === "monthly" ? "monthly_periods" : "yearly_periods";
    const catalog = metadata[catalogKey];
    const periodPattern = type === "monthly" ? /^\d{4}-\d{2}$/ : /^\d{4}$/;

    if (Array.isArray(catalog)) {
        return [...new Set(catalog
            .filter(period => typeof period === "string" && periodPattern.test(period)))]
            .sort((a, b) => b.localeCompare(a))
            .map(period => ({
                type,
                period,
                storage_path: `${type}/${period}/analytics.json`
            }));
    }

    if (!metadata.analyzed_at) return [];

    const date = new Date(metadata.analyzed_at);
    if (Number.isNaN(date.getTime())) return [];

    const period = type === "monthly"
        ? `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, "0")}`
        : String(date.getUTCFullYear());

    const count = type === "monthly" ? metadata.monthly_reports : metadata.yearly_reports;
    if (!count || count < 1) return [];

    return [{
        type,
        period,
        storage_path: `${type}/${period}/analytics.json`
    }];
}

/**
 * Fetch available reports for a given type.
 *
 * Prefers live Storage folder listing. If listing is unavailable or empty,
 * uses the period catalogs in root metadata, falling back to the timestamp
 * heuristic only for metadata generated before period catalogs were added.
 *
 * @param {"monthly" | "yearly"} type
 * @returns {Promise<Array<{type: string, period: string, storage_path: string}>>}
 */
export async function getPeriods(type) {
    let listed = [];
    try {
        listed = await listPeriods(type);
    } catch (error) {
        // Catalog metadata remains usable if Storage listing is forbidden or unavailable.
    }

    const catalog = await derivePeriodsFromMetadata(type);

    const byPeriod = new Map();
    for (const report of [...listed, ...catalog]) {
        byPeriod.set(report.period, report);
    }

    return [...byPeriod.values()].sort((a, b) =>
        b.period.localeCompare(a.period)
    );
}

/**
 * Download a report's skill records.
 *
 * @param {{storage_path: string}} report
 * @returns {Promise<Array<Object>>}
 */
export async function getAnalytics(report) {
    if (!report || !report.storage_path) {
        throw new Error("Report path is missing");
    }

    return fetchJson(publicFileUrl(report.storage_path));
}

/**
 * Download the per-period metadata.json that sits next to analytics.json.
 *
 * @param {{type: string, period: string}} report
 * @returns {Promise<Object>}
 */
export async function getPeriodMetadata(report) {
    if (!report || !report.type || !report.period) {
        throw new Error("Report is missing type or period");
    }

    return fetchJson(
        publicFileUrl(`${report.type}/${report.period}/metadata.json`)
    );
}