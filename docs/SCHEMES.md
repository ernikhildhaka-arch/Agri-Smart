# Government scheme directory

## What farmers can use now

Run `python manage.py migrate` and sign in at [/schemes/](http://127.0.0.1:8000/schemes/). The installation snapshot has 32 national guides and 35 regional or local guides. It includes services, group programmes and seasonal notices. Some programmes require selection by a local agency. It does not cover every Indian government scheme.

The search starts with the profile state or district. An explicit search overrides the profile. **Clear filters** shows all states. The location lookup runs locally and sends no farmer data to an API. Multiple matches prompt a state choice. A city or PIN identifies a likely state. It cannot establish district eligibility, residence, land ownership or an open application window. For a shared town name, enter the state or use a six-digit PIN.

Each guide gives a starting document list and an application route. The review date refers to the public information source. A guide may link to a programme notice, a department, a PDF or a registration portal. Confirm current rules, required documents and deadlines with the issuing department. The app collects no identity documents or applications.

## Where the data comes from

The initial snapshot lives in [catalogue.json](../apps/schemes/catalogue.json). Each record includes its own source. National coverage draws on the Ministry of Agriculture's [programme overview](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2222808&lang=1&reg=3) and [farmer support summary](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2203203&lang=1&reg=3), along with programme sources such as [PM-KISAN](https://pmkisan.gov.in/), [crop insurance](https://pmfby.gov.in/) and [e-NAM](https://www.enam.gov.in/web/stakeholders-Involved/farmers). Regional links are in [portals.json](../apps/schemes/portals.json). Use the official [myScheme state directory](https://www.myscheme.gov.in/search/state/all-states) and [all-category search](https://www.myscheme.gov.in/search) for wider coverage.

## Updating the database

**Without API access**, an administrator can use Django admin under Schemes. Leave the reference blank for an independently maintained entry. For a bulk update, copy the relevant records into a separate JSON file and check them against current official notices. Keep the installation snapshot unchanged.

```powershell
.\.venv\Scripts\python.exe manage.py sync_schemes --file apps/schemes/catalogue.json --dry-run
.\.venv\Scripts\python.exe manage.py sync_schemes --file reviewed-guides.json --dry-run
.\.venv\Scripts\python.exe manage.py sync_schemes --file reviewed-guides.json
```

**For automatic imports**, configure a reviewed data source first. No credentials, live provider connection or scheduled task ship with the application.

1. Request access to the [myScheme API collection on API Setu](https://directory.apisetu.gov.in/api-collection/myscheme). Check the available Search and Get Schemes endpoints, permitted reuse, authentication, pagination and quotas for the approved account. Confirm separate access for additional state feeds if needed.
2. Build a provider adapter against the approved response format. Fetch all result pages, retrieve current published details, match existing guides by stable IDs and map the fields below. Review new translations, changes in benefits, official links, dates and document requirements before publishing. Route incomplete or conflicting updates to a reviewer. Keep applicant and identity data out of this feed.
3. Publish the reviewed JSON array at an HTTPS endpoint you control. Set `SCHEMES_FEED_URL` to that endpoint in the server's `.env`. Set `SCHEMES_FEED_TOKEN` only if the endpoint accepts a bearer token. Keep provider keys in the adapter's secret store. A directory page or a raw vendor response will not work as the feed. A scheduled export to a local file also works with `--file`.
4. Run the preview and inspect the counts. Run the import once, then verify a sample of new and changed guides in both languages.

```powershell
.\.venv\Scripts\python.exe manage.py sync_schemes --dry-run
.\.venv\Scripts\python.exe manage.py sync_schemes
```

5. In Windows Task Scheduler, create a daily task after the reviewed export is ready. Use the project folder as **Start in**, its absolute `.venv\Scripts\python.exe` path as **Program**, and `manage.py sync_schemes` as **Arguments**. For a local export use `manage.py sync_schemes --file "C:\path\to\reviewed-guides.json"`. Select the account that can read the configuration and write the database. Avoid concurrent runs. Check task history for failures and monitor source freshness separately. A successful run with an unchanged feed cannot discover new programmes.

### Feed contract

Use a nonempty UTF-8 JSON array. The first object in [the snapshot](../apps/schemes/catalogue.json) is a complete example. Each object replaces the imported fields of one record.

| Field | Rule |
| --- | --- |
| `reference` | Unique stable slug, up to 80 characters. Preserve the existing ID when updating a guide. |
| `state` | Empty string for a national programme, canonical English name in [REGIONS](../apps/schemes/locations.py) for a state or territory, or `North East` for the eight-state region. |
| `category` | One of the English keys in [CATEGORIES](../apps/schemes/directory.py). |
| `name`, `benefits`, `eligibility`, `documents`, `steps` | Required plain English strings. |
| `hi` | Object with those same five keys and reviewed Hindi text. |
| `official_url`, `apply_url` | Official source required. Portal link optional. HTTPS hosts under `.gov.in` or `.nic.in` only. |
| `verified_at` | Actual source review date in YYYY-MM-DD format, no future dates. |
| `closes_on` | Optional last application date in YYYY-MM-DD format. Omit or use null when unknown. |
| `published` | Optional Boolean, defaults to true. Send a full updated record with false to withdraw a guide. |

Imports validate the whole batch before writing and use one transaction. Duplicate IDs and invalid records fail the batch. Only strictly newer review dates replace existing records. For an urgent same-day correction, edit the record in admin. Missing IDs remain untouched. Expired records disappear after the closing day in India. The app keeps the last successful data if a fetch fails. The remote importer has a 20-second socket timeout, refuses redirects and caps input at 16 MiB.

## Location data and attribution

[GeoNames](https://www.geonames.org/) supplies the [India postal data](https://download.geonames.org/export/zip/IN.zip) and [India place names](https://download.geonames.org/export/dump/IN.zip) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local index normalises names, groups PINs and localities by region, adjusts Leh and Kargil, and prioritises districts and larger towns. Additional aliases handle common spellings and Hindi input. Place names and boundaries can change.

To refresh, save the two archives as `postal-IN.zip` and `places-IN.zip` respectively. Run the following commands from the project root. Review and deploy the rebuilt index with the application, then restart the workers to clear the cached lookup.

```powershell
.\.venv\Scripts\python.exe manage.py build_scheme_locations postal-IN.zip places-IN.zip
.\.venv\Scripts\python.exe manage.py test apps.schemes
```
