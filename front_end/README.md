# Freelance Radar

Freelance Radar is a freelance-market intelligence dashboard. It presents
the analytics produced by an existing Python scraper + analyzer pipeline.

The scraper and analyzer are not part of this repository. This repository
contains only the frontend, which reads the analyzer's JSON outputs from
a single Supabase Storage bucket.

## Directory structure

    freelance-radar/
    ├── index.html
    ├── css/
    │   └── style.css
    ├── js/
    │   ├── app.js          # Dashboard behaviour and rendering
    │   └── supabase.js     # Data-access layer (Supabase Storage only)
    └── README.md

## Run locally

The frontend uses ES modules, so it must be served over HTTP. Opening
`index.html` through `file://` will not work.

    python3 -m http.server 8000

Then open:

    http://127.0.0.1:8000

## Configuration

`js/supabase.js` contains a single `CONFIG` object:

    const CONFIG = {
        url: "https://zhrgryayukvyylismfcs.supabase.co",
        key: "sb_publishable_6rvhPadK6I_GIgqG-I0E6A_LB5qHLuA",
        bucket: "analytics"
    };

The publishable key is browser-safe. Never put a service-role key,
secret key, or database password here.

## Bucket layout

The frontend expects this layout inside the `analytics` bucket:

    analytics/
    ├── analysis_metadata.json         # global metadata (bucket root)
    ├── monthly/
    │   └── 2026-12/
    │       ├── analytics.json         # skill records for the report
    │       └── metadata.json          # per-period metadata (not read)
    └── yearly/
        └── 2026/
            ├── analytics.json
            └── metadata.json

- `analysis_metadata.json` at the bucket root is the global metadata
  file shown in the Analyzer statistics and Metadata sections.
- Each period folder under `monthly/` or `yearly/` is a report. The
  frontend reads `analytics.json` from that folder. Per-period
  `metadata.json` files belong to the analyzer's own bookkeeping and
  are not displayed.
- Files like `skills_all.json` and `.analyzer_state.json` in the bucket
  root are ignored by the frontend.

## How periods are discovered

The frontend uses Supabase Storage's list API:

- On load, it lists the folder `monthly` inside the `analytics` bucket.
- Each subfolder name (for example `2026-12`) becomes a monthly period.
- When the user selects "Yearly", it lists `yearly` instead.
- The report path for a period is `<type>/<period>/analytics.json`.

No database table, no SQL, no catalog. Adding a new report is a matter
of uploading the file and folder to the bucket.

## Bucket access requirements

The frontend needs two kinds of access to the `analytics` bucket:

1. Public read access to individual files, so the frontend can fetch
   `analysis_metadata.json`, `monthly/<period>/analytics.json`, and
   `yearly/<period>/analytics.json` through public URLs.
2. Anonymous list access to the bucket, so the frontend can enumerate
   period folders. This uses the Storage list API with the publishable
   key.

Both are satisfied when the bucket is public. If listing fails with a
permission error, the bucket is not allowing anonymous list calls and
its access policy needs to be adjusted.

## Security

- Only the publishable key appears in frontend code.
- The publishable key grants anonymous-level access only.
- No privileged credential is ever placed in frontend files.

## Adding a new report

1. Upload `analytics.json` (and optionally `metadata.json`) to a new
   period folder, for example `monthly/2027-01/` or `yearly/2027/`.
2. Reload the dashboard. The new period appears automatically.

## Error messages you may see

- **"permission denied" / "new row violates row-level security policy"
  from the list endpoint** -- the bucket does not allow anonymous
  listing. Make the bucket public or add a read policy for the anon
  role on `storage.objects`.
- **HTTP 404 on `analysis_metadata.json`** -- the metadata file is not
  at the bucket root, or the bucket is not public.
- **"No reports available"** -- the `monthly/` or `yearly/` folder is
  empty (no period subfolders). Upload the report first.
- **"Could not download the selected report"** -- a period folder
  exists but does not contain `analytics.json`.