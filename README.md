# Agri Smart AI

Agri Smart AI is a Django application for farmers in India. Farmers can manage fields and expenses, compare crop recommendations, monitor irrigation and find government schemes by location. The interface supports English and Hindi.

| Start here | Sections |
| --- | --- |
| Administer the platform | [Staff control panel](#staff-control-panel) · [Delete records](#delete-records-in-the-control-panel) · [Effects on related records](#moving-and-deleting-records) |
| Run the app | [Quick start](#run-locally-on-windows) · [Government schemes](#find-government-schemes) · [IoT demo](#try-the-field-dashboard) · [Hardware](#field-hardware) |
| Understand the design | [Architecture](#system-architecture) · [Folder structure](#folder-structure) · [Database](#database-design) · [All eleven apps](#application-and-route-reference) |
| Follow a workflow | [Browser and language](#browser-and-language-design) · [Device API](#device-api-and-data-flow) · [Monitoring](#monitoring-and-alerts) · [Model training](#crop-recommendations-and-leaf-screening) · [Scheme updates](#scheme-search-and-update-design) |
| Maintain the project | [Configuration](#configuration) · [Deployment and recovery](#deployment-and-recovery) · [Verification](#verify-the-installation) |

**You can try both field demos without an ESP32, a trained model or external API keys.** Start with the local setup below. For hardware, read the [field setup and safety guide](docs/FIELD_SETUP.md) before connecting any equipment.

## Run locally on Windows

Use PowerShell from the project root. The project has been tested with Python 3.13. If the project already has a working `.venv`, skip the first command.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

Open [Agri Smart AI](http://127.0.0.1:8000/), [register](http://127.0.0.1:8000/accounts/register/) or [sign in](http://127.0.0.1:8000/accounts/login/), then add a farm under **My Farm**. Enter the current crop so the dashboard can select its example moisture range.

## Explore the application

### Find government schemes

After signing in, open [Government Schemes](http://127.0.0.1:8000/schemes/). Try `Karnal`, `Maharashtra` or `411001`. Search for a topic like `drip` or `insurance`, then expand a guide for eligibility, documents and application steps. Clear filters to browse across states.

Migrations install **67 bilingual guides** covering 32 national and 35 regional or local programmes and services. Location search covers all 28 states and 8 union territories. If a town name matches several states, choose the correct one. A location match alone cannot establish eligibility. Check the official source for district rules, required documents and application dates.

The directory is a selection. For wider coverage, use the linked [myScheme directory](https://www.myscheme.gov.in/search). The local guides work without a live government API connection.

**Updating the guides.** Preview a reviewed JSON file with the command below. The bundled catalogue is a working example. To import changes, substitute the path to your reviewed file and remove `--dry-run`.

```powershell
.\.venv\Scripts\python.exe manage.py sync_schemes --file apps/schemes/catalogue.json --dry-run
```

For daily updates, connect an approved source through an adapter that produces the required JSON, then schedule `manage.py sync_schemes`. The adapter and schedule require separate setup. See [scheme sources and automatic updates](docs/SCHEMES.md).

### Try the field dashboard

Open [IoT Monitoring](http://127.0.0.1:8000/iot/) and select **Add a field sensor or rover**. Choose a farm and give each device a distinct zone name.

| Device | What to try | Expected result |
| --- | --- | --- |
| **Demo · Irrigation** | Select **Dry**, **Target**, then **Standing water** once each on a new device. | The relay changes from ON to OFF. The last sample raises a high-water alert. The three intervals total `00:02:45`. |
| **Demo · Four-plant rover** | Select **Scan next 4 plants** twice. | Stop 1 covers plants 1–4 and stop 2 covers plants 5–8. Select **Use moisture** on a plant to fill in part of the crop form. |

The demo buttons add simulated samples immediately. **Download CSV** exports the device history, including a `simulated` flag. Keep simulated records separate from field measurements when preparing training data.

For a rice example, set **Current crop** to Rice in **My Farm**. Select **Normal**, **Rising water** and **Standing water** on a demo irrigation device. Compare the one-hour, 24-hour and seven-day water charts. Set the high-water limit and rapid-rise threshold separately for each field under **My Farm**.

Each irrigation demo includes simulated nitrogen, phosphorus, potassium, pH, moisture and particle fractions. The app calculates a soil texture, displays the planted crop from the field profile and shows an experimental crop ranking when a trained model is available. The fertilizer panel links to crop-specific agronomy references. The rover demo also produces insect observations by row and plant.

## System architecture

One Django application serves the website and the device API. Its eleven apps share a SQLite database. Farmers use a browser session, while each live ESP32 sends readings with a device key. The field demos run inside Django, so they work without hardware.

```mermaid
flowchart TB
    Browser["Farmer or staff browser"]
    Node["FieldNode ESP32"]
    Rover["CaneRover ESP32"]
    Relay["Pump relay"]

    subgraph App["Django application"]
        Staff["Staff control panel"]
        Web["Web views and templates"]
        API["Device upload API"]
        Farm["Farm records, advice and reports"]
        Monitor["Readings, alerts and history"]
        Guides["Scheme search"]
        Web --> Farm
        Web --> Monitor
        Web --> Guides
        API --> Monitor
    end

    Browser <-->|Session| Web
    Browser <-->|Staff session and permissions| Staff
    Staff <-->|Management and reports| DB
    Node -->|Local control| Relay
    Node -->|JSON| API
    Rover -->|JSON| API
    Farm <--> DB[("SQLite")]
    Monitor <--> DB
    Guides -->|Read guides| DB
    Guides --> Places["Offline location index"]
    Farm -.-> Models["Local crop and leaf models"]
    Monitor -.-> Models
    Farm -.-> External["OpenWeather and Gemini"]
    Source["Reviewed JSON file or HTTPS feed"] -.-> Sync["sync_schemes command"]
    Sync -->|Validated updates| DB
```

Solid arrows show the main data and control paths. Dotted arrows mark optional integrations. The [route reference](#application-and-route-reference) maps each feature to its Django app.

| Layer | Technology | Where to start |
| --- | --- | --- |
| Browser | Django templates, CSS, JavaScript, Canvas and SVG | [Shared template](templates/base.html) and [browser scripts](static/js/) |
| Application | Python, Django views, forms, middleware and management commands | [URL configuration](config/urls.py) and [application modules](apps/) |
| Data | Django ORM, SQLite, JSON, compressed location data and CSV | [Database configuration](config/settings.py) and [data guide](data/README.md) |
| Analysis | Scikit-learn, joblib, NumPy and Pillow | [Crop models](apps/crop_recommendation/ml/) and [leaf analysis](apps/iot/vision.py) |
| Reports | ReportLab, HarfBuzz and streaming CSV responses | [PDF generator](apps/dashboard/reports.py) and [device exports](apps/iot/views.py) |
| Field devices | ESP32, Arduino C++, Wi-Fi and JSON uploads | [Firmware](firmware/) and [field setup](docs/FIELD_SETUP.md) |

The [Python dependencies](requirements.txt) cover the web application, reporting and model training. The Arduino toolchain is separate.

## Database design

Django models define the records. Migrations create and update the tables in the SQLite database configured in [settings.py](config/settings.py). The diagram shows how application records relate to Django's built-in user account. A circle marks an optional link and a fork marks the side that can contain many records.

```mermaid
erDiagram
    User ||--o| FarmerProfile : has
    User ||--o{ Farm : owns
    User ||--o{ Expense : records
    User ||--o{ Recommendation : receives
    Farm ||--o{ Device : hosts
    Device ||--o{ IoTReading : reports
    Device ||--o{ IoTAlert : raises
    Farm |o--o{ IoTReading : sampled_at
    Farm |o--o{ IoTAlert : concerns
```

The scheme catalogue and public contact inbox are independent tables. Django also maintains its own authentication, permission, session, admin log and migration tables.

| Model | Key data and relationships | Lifetime |
| --- | --- | --- |
| [FarmerProfile](apps/accounts/models.py) | One account, phone, state, district, category and role | Registration creates the profile. The profile view can create a missing one. |
| [Farm](apps/land/models.py) | Owner, name, acres, soil type, irrigation method, location, current crop, GPS circle and two alert thresholds | Each owner can maintain several fields. |
| [Expense](apps/expenses/models.py) | Farmer, category, amount, date and note. Indexes pair farmer with date or category. | Belongs to the account. Deleting a field leaves expenses intact. |
| [Recommendation](apps/crop_recommendation/models.py) | Farmer, submitted inputs, crop, optional confidence, source and creation time | A saved result is a snapshot. It has no foreign key to a farm or reading. |
| [Device](apps/iot/models.py) | Current farm, unique device ID, display name, mode flags, key digest, status and last contact | Moving a device updates its current farm. Its public device ID stays the same. |
| [IoTReading](apps/iot/models.py) | Device, field at capture, crop snapshot, receipt time, sample ID, simulation flag, measurements, runtime and optional soil or scan JSON | A supplied sample ID is unique within its device. Multiple samples without IDs are possible. |
| [IoTAlert](apps/iot/models.py) | Device, field, topic, severity, message, creation time and resolution flag | Resolution retains the row. Monitoring displays unresolved alerts for the current field. |
| [Scheme](apps/schemes/models.py) | Optional unique reference, state, category, bilingual content, links, review date, closing date and publication flag | Shared by all users. The state and category form a combined index. |
| [ContactMessage](apps/dashboard/models.py) | Name, email, optional subject, message and receipt time | Stored for staff review, independent of account registration. |
| [Bulletin](apps/dashboard/models.py) | English and optional Hindi content, state, publication flag and expiry date | Published notices appear through their expiry day, nationwide or in the selected state. |
| [MarketPrice](apps/dashboard/models.py) | Market, state, crop, date, rupees per quintal, source URL and publication flag | One quote per market, state, crop and date. Staff enter these quotes manually. |
| Django LogEntry | Acting user, timestamp, action, object label and ID | Admin changes and deletions create events. An event cannot restore deleted data. |

### Moving and deleting records

- **Move a device.** If a sensor moves from Field A to Field B, its existing readings still identify Field A. The monitoring card shows Field B. The device CSV includes retained readings across fields owned by that farmer.
- **Remove a device.** The confirmation form checks the device ID. Deleting the device cascades to its readings and alerts, including history from previous placements.
- **Delete a farm.** Django removes devices currently attached to it and their history. For a device that already moved away, readings tied to the deleted farm lose their field link and drop out of owner-filtered exports. Alerts tied to the deleted farm are removed.
- **Delete a user.** The profile, farms, expenses and recommendations cascade with the account. Public contact messages and the shared guide catalogue remain independent.

Export the history you need before deletion. A CSV contains observations and cannot restore a device key, farm settings or alert history.

## Browser and language design

The project uses server-rendered HTML. [Django routing](config/urls.py) delegates a path to an app's `urls.py`. Views handle permissions, validate form input and call the ORM or a service function. [The shared page template](templates/base.html) provides navigation, messages and page blocks.

```mermaid
sequenceDiagram
    actor Farmer
    participant Browser
    participant Web as Django view
    participant DB as SQLite
    Farmer->>Browser: Open My Farm
    Browser->>Web: GET /farm/ with session cookie
    Web->>DB: Select farms owned by this account
    DB-->>Web: Matching fields
    Web-->>Browser: Render list and edit links
    Farmer->>Browser: Edit a field and submit
    Browser->>Web: POST edit form with CSRF token
    Web->>DB: Look up the field under the current owner
    alt Field unavailable to this account
        Web-->>Browser: 404
    else Form validation fails
        Web-->>Browser: Redisplay form with errors
    else Valid change
        Web->>DB: Save updated farm
        Web-->>Browser: Redirect to /farm/
    end
```

| Component | Responsibility |
| --- | --- |
| [Language middleware](apps/dashboard/language.py) | Reads the session preference, falls back to the language cookie and activates English or Hindi for the request. |
| [Template tags](apps/dashboard/templatetags/agri_i18n.py) and [context processor](apps/dashboard/context_processors.py) | Make translations and the selected language available to page templates. |
| [Stylesheets](static/css/) | `app.css` provides the shared layout. `field.css` and `schemes.css` cover monitoring and the directory. |
| [Farmer portal](static/js/portal.js) | [Portal styles](static/css/portal.css) provide the responsive menu, field photography, animated weather scene and pointer-based 3D effects. Reduced-motion preferences disable motion effects. |
| [Admin interface](static/js/control.js) | [Control panel styles](static/css/control.css) support the admin theme switch, navigation rail, activity charts, tables and deletion screens. |
| [Dashboard charts](static/js/dashboard-charts.js) | Reads aggregate data embedded by Django and draws expense charts on HTML canvases. |
| [Monitoring refresh](static/js/field.js) | Fetches the monitoring page, replaces zone cards, preserves open controls and checks for new alerts. A failed refresh marks the last known values. |
| [Field configuration](static/js/field-config.js) | Builds a private FieldNode configuration in the browser using registration values and selected sensor options. Wi-Fi and server placeholders still need local values. |
| [Form validation messages](static/js/hindi-validation.js) | Supplies Hindi feedback for browser validation. Django validates submitted data on the server. |

The language switch posts to `/language/toggle/`, saves the choice in the session and sets the `agri_language` cookie. The return path is checked against the current host. Use `?format=raw` on a CSV download for stable machine-readable columns. API field names and units stay the same in both languages.

Hindi PDFs use HarfBuzz and an installed Devanagari font. Windows uses Nirmala UI. Set `HINDI_FONT` to a suitable TrueType font on other systems. Add new shared labels to [hi.json](apps/dashboard/hi.json) and run `python manage.py test apps.dashboard` to check coverage.

## Application and route reference

### Staff control panel

Open [the control panel](http://127.0.0.1:8000/control-panel/) with an active Django staff account. Use **Change password** after receiving a new login. Credentials belong to the local database and are excluded from source control. For a fresh installation run `python manage.py migrate` and `python manage.py createsuperuser`.

- **Overview and reports** show real device activity for seven or thirty days. Download daily counts and reported pump minutes as CSV. Demo readings are excluded.
- **Field operations** shows the latest reading at each device's current placement. Select a farm to check local weather. Use the map link for fields that have coordinates. Device registration and key rotation stay in the owner's IoT workflow.
- **AI & datasets** checks local files and runs an evaluation on the bundled dataset. Publishing a model remains a separate training command.
- **Notices and market prices** are drafts until published. A notice with no state goes to everyone. Dated market prices include a source link. Match state names to farmer profiles. The dashboard shows the six most recent matching price records.
- **Access** uses Django staff status and model permissions. Superusers manage accounts, groups, aggregate pages and CSV exports. Grant staff only the permissions needed for their work. Model permissions cover all records in that model. The original [Django admin](http://127.0.0.1:8000/admin/) remains available.

The [admin implementation](apps/dashboard/control.py) uses a separate Django AdminSite. Staff can open **Control panel** from the farmer sidebar. Its navigation shows the sections available to the signed-in account.

| Workspace | How to use it |
| --- | --- |
| [Accounts](http://127.0.0.1:8000/control-panel/auth/user/) and [Farmer profiles](http://127.0.0.1:8000/control-panel/accounts/farmerprofile/) | Manage sign-in, active status and staff permissions under Accounts. Use Farmer profiles for state, district, phone and category. |
| [Field operations](http://127.0.0.1:8000/control-panel/operations/) | Filter devices by farm, inspect the last report and check weather. **Refresh now** reloads the readings. Open a reading to inspect the saved soil or rover data. |
| [AI and datasets](http://127.0.0.1:8000/control-panel/models/) | Inspect local file availability, service configuration and prediction counts. Evaluation does not replace a deployed model. |
| [Reports](http://127.0.0.1:8000/control-panel/reports/) | Compare the top five crops and states, period expenses and sensor activity. The downloadable report contains daily activity totals. |
| [Schemes](http://127.0.0.1:8000/control-panel/schemes/scheme/), [Notices](http://127.0.0.1:8000/control-panel/dashboard/bulletin/) and [Market prices](http://127.0.0.1:8000/control-panel/dashboard/marketprice/) | Review content, dates and sources before publishing. Clear **Published** to withdraw an item while retaining it. |
| [Contact inbox](http://127.0.0.1:8000/control-panel/dashboard/contactmessage/) and [Activity log](http://127.0.0.1:8000/control-panel/admin/logentry/) | Review messages and admin events. The log tracks administrative changes, not every farmer action or sensor upload. |

### Delete records in the control panel

**Deletion is permanent.** Back up the database before large removals. Stop any physical equipment concerned before deleting its device, farm or owner. Removing a database record does not send a motor stop command.

1. Open the relevant list. Choose **Accounts** to remove a login or **Farms** to remove one field. Search for the owner and verify the record.
2. For one item, choose **Delete** beside its name. For several items, tick their checkboxes, choose **Delete selected** from the action menu and select **Go**.
3. Review the summary, record names and related items on the confirmation page. For a large selection, check the counts even when the displayed list is shortened.
4. Choose **No, take me back** to cancel or **Yes, I’m sure** to permanently delete the selection. Opening a confirmation page leaves the database unchanged.

The control panel supports deletion across all its record lists. Superusers can remove other accounts, groups, sensor history, predictions, contact messages and activity entries. Staff with delegated permissions need delete access to the target and the affected related records. If a required permission is missing, Django blocks the operation. Both admin sites protect the signed-in account. Including it in a bulk selection blocks the whole batch.

| Selected record | Effect |
| --- | --- |
| Account | Deletes the profile, owned farms, attached devices and history, expenses, recommendations and admin events attributed to that account. To suspend access while keeping data, clear **Active** instead. |
| Farmer profile | Removes the profile fields only. Opening Profile can create a new blank profile for the same login. |
| Farm or device | Review [placement and deletion rules](#moving-and-deleting-records), especially if a device has changed fields. |
| Sensor reading | Removes that sample and its embedded scan or soil details. Charts and exports reflect the change. Existing alerts, device last-contact time and saved recommendations remain. |
| Alert | Removes the event. A later reading can trigger another alert. Resolving an alert preserves its history. |
| Scheme | A subsequent feed import can recreate a deleted reference. Unpublish it to preserve the reference. |
| Group | Removes the group and its permission assignments. Member accounts remain. |
| Activity entry | Removes that historical event. Django records the deletion as a new event. |

### Farmer routes

[config/urls.py](config/urls.py) mounts all eleven Django apps. An ID written as `<pk>` is a database primary key. The device upload path uses a separate public `device_id`. Browser forms use session authentication and CSRF protection. Registration, login and public pages are accessible before sign-in.

| App and implementation | Browser routes | Responsibilities and data flow |
| --- | --- | --- |
| [accounts](apps/accounts/views.py) | `/accounts/register/`, `/accounts/login/`, `/accounts/logout/`, `/accounts/profile/` | Registration validates a Django user form, creates a profile, signs the user in and redirects to the dashboard. Profile edits cover phone, state, district and category. Sign-out uses POST. |
| [dashboard](apps/dashboard/views.py) | `/dashboard/`, `/report/download/`, `/language/toggle/` | Aggregates field area and expense totals, groups spending by month and category, and shows the last five expenses and most recent recommendation. The report view retrieves weather and returns a PDF. |
| [land](apps/land/views.py) | `/farm/`, `/farm/add/`, `/farm/<pk>/edit/`, `/farm/<pk>/delete/` | Assigns ownership on creation and scopes queries to the owner. [FarmForm](apps/land/forms.py) accepts all three GPS settings together or leaves all three blank. The recorded crop determines the dashboard moisture range. |
| [expenses](apps/expenses/views.py) | `/expenses/`, `/expenses/add/`, `/expenses/<pk>/edit/`, `/expenses/<pk>/delete/` | Stores spending against the farmer. The list accepts `category`, `start` and `end`. Its total and category breakdown cover all of the farmer's records, even when the list is filtered. |
| [profit](apps/profit/services.py) | `/profit/` | Calculates an estimate from the submitted yield, unit price, area and costs. The result is shown for that request. The calculator does not import the expense ledger. |
| [soil](apps/soil/services.py) | `/soil/` | Applies fixed demonstration rules to NPK, pH and moisture. It displays nutrient bands, soil condition and guidance without creating a test record. |
| [crop_recommendation](apps/crop_recommendation/views.py) | `/crops/`, `/crops/?mode=soil` | Accepts manual inputs or fills the form from an owned device. A valid submission runs the selected predictor, builds guidance and saves available results. [Model details](#crop-recommendations-and-leaf-screening) cover both modes. |
| [iot](apps/iot/views.py) | `/iot/`, `/iot/?period=7d` | Combines device registration, simulations, live readings, per-field alerts, rover observations and CSV exports. See [all device actions](#iot-routes). |
| [weather](apps/weather/views.py) | `/weather/?location=Karnal` | Selects the requested location, first farm location, profile district, profile state or Delhi, in that order. Returns current conditions, available forecast days and weather messages. |
| [schemes](apps/schemes/views.py) | `/schemes/`, `/schemes/?location=411001&q=drip` | Resolves a state, filters the local catalogue and links to official application routes. See [search and imports](#scheme-search-and-update-design). |
| [chatbot](apps/chatbot/views.py) | `/assistant/` | Accepts a question via POST and displays the answer on the same page. [The reply service](apps/chatbot/services.py) calls the configured provider or returns local guidance. There is no conversation history table. |

### Public pages and staff access

The [public templates](templates/public/) cover `/`, `/about/`, `/guide/`, `/contact/`, `/privacy/` and `/terms/`. A valid contact form saves a message, displays confirmation and redirects back to the form. It does not send an email.

Django staff with the required permissions can manage users, groups, farms, devices, readings, alerts, contact messages and schemes at `/admin/`. The profile's role field alone does not grant Django staff permissions. Create a local administrator with `python manage.py createsuperuser` when needed.

### Calculations and reports

**Profit estimate.** The [profit form](apps/profit/forms.py) accepts positive land area and nonnegative yield, costs and price. Keep the yield and price units consistent.

```text
total cost       = seeds + fertilizer + pesticides + labour + irrigation + other
revenue          = total yield × price per yield unit
net profit       = revenue − total cost
profit per acre  = net profit ÷ area in acres
```

For a two-acre field with 40 quintals of produce at ₹2,000 per quintal and ₹50,000 in costs, the estimate is ₹80,000 revenue, ₹30,000 net profit and ₹15,000 profit per acre.

**Soil guidance.** The standalone soil page labels a nutrient input below 30 as low, 30 to under 70 as adequate and 70 or above as high. It uses pH boundaries of 6.0 and 7.8 and checks whether moisture exceeds 60%. These are the application's demonstration thresholds. They lack a calibrated nutrient unit or crop-specific dose calculation. The separate [fertilizer guidance service](apps/crop_recommendation/services.py) uses crop names, optional soil-test ratings and reference links.

**Report generation.** [ReportLab](apps/dashboard/reports.py) builds the PDF on request from the farmer's fields, weather, expense summary, up to ten recent expenses and up to five crop suggestions. Its weather lookup uses the first farm location, profile district or Delhi. The browser receives the generated file as an attachment. Device telemetry has a separate streaming CSV export.

### External services and fallbacks

| Integration | Request and response | Failure behaviour |
| --- | --- | --- |
| [OpenWeather](apps/weather/services.py) | Django sends the location to the current weather and forecast endpoints with an eight-second timeout per request. Forecast entries are grouped into up to three days. | An absent key or failed current lookup produces labelled demo conditions. A failed forecast can leave the forecast list empty. |
| [Gemini](apps/chatbot/services.py) | With Gemini configured, Django sends the question and response instructions, including the selected language. The request timeout is 20 seconds. | Missing credentials, unsupported providers or handled request failures use local topic-based guidance. The local reply can include the profile state. |
| [Scheme feed](apps/schemes/management/commands/sync_schemes.py) | A separate command reads a reviewed local file or fetches an HTTPS feed. Farmer searches query the local database. | Invalid batches fail before import. The previous catalogue remains available. |

Weather and assistant requests run during the page request. Provider delays can therefore affect response time. The field demos, scheme search and cost calculations work without these providers.

### Scheme search and update design

[The directory view](apps/schemes/views.py) accepts `location`, `q`, `category`, `scope` and `page`. It also accepts `city` and `state` for location searches. Without an explicit location the profile state takes priority over the district. Clearing the location allows all regions.

```mermaid
flowchart TB
    Query["Search or profile location"] --> Match["Offline name and PIN lookup"]
    Match -->|One state| Region["State, applicable region and national guides"]
    Match -->|Unknown or ambiguous| Choice["National guides and a request to clarify"]
    Match -->|Blank| All["All regions"]
    Region --> Filter["Publication, date, keyword, category and scope"]
    Choice --> Filter
    All --> Filter
    Filter --> Page["12 guides per page"]
    Page --> Portal["Official information or application portal"]
```

An eligible North Eastern state also includes guides tagged `North East`. The search checks English and Hindi text, hides unpublished records and removes expired guides after the closing day in India. A location match provides discovery only. Personal eligibility is decided by the issuing authority.

| Maintenance task | Input and effect |
| --- | --- |
| Initial install | [The seed migration](apps/schemes/migrations/0003_seed_directory.py) reads [catalogue.json](apps/schemes/catalogue.json) and creates missing references. |
| Update guide content | [sync_schemes](apps/schemes/management/commands/sync_schemes.py) validates a nonempty JSON array, bilingual fields, review dates and official links. It creates new IDs and updates existing IDs only for a newer review date. Missing IDs are retained. A newer record with `published=false` withdraws a guide. |
| Update location coverage | [build_scheme_locations](apps/schemes/management/commands/build_scheme_locations.py) rebuilds the compressed lookup from two GeoNames exports. Restart application workers to refresh the cached index. |
| Update state links | [portals.json](apps/schemes/portals.json) maps region codes to official resources. Review these links separately from guide imports. |

## Field hardware

The project includes two Arduino sketches for the classic ESP32 DevKit. Running both at once requires two controllers.

| Sketch | Role | Limits |
| --- | --- | --- |
| [FieldNode](firmware/FieldNode/FieldNode.ino) | Reads soil and field water probes. The controller can stop the relay at the moisture target, high water limit, run timeout or a detected fault. | Motor output is disabled by default. The seven-day chart sums reported relay time. Missing uploads can reduce the total, and a relay signal alone cannot verify water flow. |
| [CaneRover](firmware/CaneRover/CaneRover.ino) | Reads four contact probes per stop. Optional inputs report standing water, motion and unexpected flow. | The operator positions the probes and supervises movement. Powered travel is disabled by default. The sketch has no camera driver or autonomous steering. |

Both sketches compiled for the classic ESP32 with Espressif Arduino core 2.0.17. Physical operation remains unverified. **Keep motors disconnected for initial tests.** Review the [pin assignments, calibration, safety checks and example requests](docs/FIELD_SETUP.md) before using a live device.

Register live devices in **IoT Monitoring**. Save the device key when it appears. Each upload uses `POST /iot/api/<device_id>/readings/` with the `X-IOT-API-KEY` header. The dashboard shows active alerts and offers optional browser notifications while the monitoring tab stays open. There is no SMS or closed-browser delivery.

FieldNode includes drivers for a **ZTS-3002 7-in-1 probe**, **A02YYUW ultrasonic sensor** and **NEO-6M GPS**. See [wiring and commissioning](docs/FIELD_SETUP.md#digital-field-sensors) and [hardware costs](docs/HARDWARE_INDIA.md). Choose the connected sensors when registering a live irrigation zone and download its private `secrets.h`. Analog inputs remain the default. GPS matching is for portable monitoring. Soil texture and insect identification still require separate observations.

Use **Remove zone** beside the CSV link to review and permanently delete a device, its readings and its alerts. The farm remains available. Stop live hardware first.

### FieldNode control loop

[FieldNode.ino](firmware/FieldNode/FieldNode.ino) polls [sensor drivers](firmware/FieldNode/Sensors.h) and checks the relay independently of the upload task. [Protocols.h](firmware/FieldNode/Protocols.h) decodes the digital sensor messages. The firmware checks sensor validity, water limit, output enablement, timeout, network acknowledgement, the physical interlock and moisture limits before energising the relay.

| Firmware behaviour | Current implementation |
| --- | --- |
| Sampling | The loop includes a 50 ms delay. It queues a sample about every ten seconds, on relay transitions and on qualifying fault changes. |
| Upload | A single pending sample can be replaced by a newer one. Failed intervals are logged and can be lost. [Network.h](firmware/FieldNode/Network.h) accepts HTTP 200 and 201 as acknowledgements. |
| Relay safeguards | The sketch defines a 60-second run limit, 120-second soak interval and 25-second acknowledgement window. These are firmware defaults for the demo design. |
| Portable mode | A compile-time check prevents relay output with GPS mode enabled. Uploads pause without a fresh position. |

### CaneRover scan cycle

[CaneRover.ino](firmware/CaneRover/CaneRover.ino) waits for the scan button, checks four probe values and builds a single JSON payload. An invalid probe cancels the snapshot. A pending payload is retried every five seconds until acknowledged. The next batch number is saved per row on the ESP32.

The first plant number in each batch is `4 × (batch − 1) + 1`. Batch 2 therefore represents plants 5–8. The dashboard shows up to twelve recent stops for the current field. A farmer can add pest, disease or insect observations to a live scan or upload a leaf photo when the model is available. Automatic species recognition and autonomous navigation are outside the current firmware.

## Device API and data flow

A farmer registers a device against a farm using one of four modes. `demo` and `demo-rover` receive simulated samples from the website. `live` and `live-rover` receive JSON from hardware. Django generates a random device ID and shows the live key on the setup page. It stores a SHA-256 digest of the key. Rotation replaces the digest immediately.

### Upload sequence

```mermaid
sequenceDiagram
    participant ESP as ESP32
    participant API as Django views
    participant Service as Monitoring service
    participant DB as SQLite
    participant UI as Farmer browser
    ESP->>API: POST JSON with device key
    API->>DB: Look up live device and current farm
    alt Unknown device or incorrect key
        API-->>ESP: 401
    else Invalid sample or ambiguous field
        API-->>ESP: 400
    else Valid sample
        API->>Service: Ingest sample for matched farm
        Service->>DB: Insert reading with device and sample ID
        alt Sample already stored
            DB-->>Service: Duplicate key
            Service-->>API: Roll back duplicate write
            API-->>ESP: 200 duplicate
        else New reading
            Service->>DB: Update device and alerts in same transaction
            Service-->>API: Saved reading
            API-->>ESP: 201 with field, crop and active alerts
        end
    end
    UI->>API: GET /iot/ using farmer session
    API->>DB: Read owned devices and current field history
    API-->>UI: HTML with refreshed cards and charts
```

### Request contract

Send `POST /iot/api/<device_id>/readings/` with `Content-Type: application/json` and `X-IOT-API-KEY: <device-key>`. The [upload view](apps/iot/views.py) checks a live device key in place of browser CSRF validation. A legacy live device without a digest can use the configured shared key. New devices use individual keys.

**Example for a fixed irrigation sensor**

```json
{
  "sample_id": "field01-00042",
  "soil_moisture": 48.5,
  "water_level": 32,
  "water_depth_cm": 6.4,
  "pump_on": false,
  "runtime_ms": 3200,
  "reason": "target"
}
```

This interval includes 3.2 seconds of relay time. The relay was off at the moment of capture. Each new interval needs its own ID. Reuse the original ID only when retrying the same sample.

**Example for a four-plant rover**

```json
{
  "sample_id": "row03-stop02",
  "scan": {
    "row": 3,
    "batch": 2,
    "movement": false,
    "flow": false,
    "plants": [
      {"moisture": 55, "wet": false},
      {"moisture": 58, "wet": false},
      {"moisture": 60, "wet": true},
      {"moisture": 54, "wet": false}
    ]
  }
}
```

| Input | Validation and meaning |
| --- | --- |
| `sample_id` | Optional string of 1–48 letters, digits, underscores or hyphens. Required for positive runtime. Without an ID, retries can create extra readings. |
| `soil_moisture`, `water_level`, `humidity` | Numeric percentages from 0 to 100. Field water is expressed relative to the calibrated probe range. |
| `water_depth_cm`, `temperature` | Depth from 0 to 450 cm requires `water_level` in the same sample. Air temperature accepts −50 to 70 °C. |
| `pump_on`, `runtime_ms`, `reason` | A pump report requires a Boolean state. Runtime is an integer from 0 to 60,000 ms for this interval. The [reason map](apps/iot/services.py) includes target, timeout, fault and offline states. |
| Soil measurements | NPK inputs use `nitrogen`, `phosphorus` and `potassium`. Accepted `npk_unit` values are `mg/kg`, `kg/ha` and `ppm`. Optional channels include `ph`, `soil_temperature_c` and `ec_us_cm`. Units are recorded without conversion. |
| Soil texture | Supply `soil_type` or a `texture` object containing sand, silt and clay percentages totalling 100. The server classifies texture from the fractions. |
| Position | GPS mode requires `latitude` and `longitude`. Optional `accuracy_m` defaults to zero. Fixed placements reject coordinates. |
| `scan` | Integer row and batch from 1 to 10,000. Exactly four plants, each with at least one observation. A plant can carry moisture, wetness, pest, disease or insect information. Movement and flow flags describe the stop. |

The API returns **201** for a new reading with its ID, device ID, matched field, recorded crop, timestamp and alerts. An already stored device and sample ID returns **200** with `{"duplicate": true}`. Invalid data or field placement returns **400**, invalid credentials return **401**, and a non-POST request returns **405**.

### Field placement and history

[Field matching](apps/iot/field.py) searches only the device owner's mapped farms. A GPS fix and its accuracy margin must fit entirely inside one farm circle without touching another candidate. Missing, ambiguous and out-of-range fixes are rejected. With GPS disabled the current manual placement is used.

The server stores the crop recorded on the matched farm at upload time. It does not identify the planted crop from GPS, moisture or a photo. A water-only update leaves the previous soil sample available. The soil panel takes its measurements from one sample to avoid combining nutrient and moisture readings from different times.

[CSV export](apps/iot/views.py) streams rows oldest first using UTC timestamps. Each irrigation reading produces one row. Each rover scan expands into four rows with row, stop and plant numbers. The dashboard groups runtime by local date in `Asia/Kolkata`.

## Monitoring and alerts

The [monitoring service](apps/iot/services.py) saves each reading, updates device status and evaluates alerts within one database transaction. Demo samples use the same processing path with `simulated=True`. Live devices receive timestamps when Django records the sample.

| Signal | Rule used by the application |
| --- | --- |
| Soil moisture | Compare against the saved crop's example range. The default for unrecognised crops is 35–60%. |
| High water | Raise a field alert at or above the farm's `water_limit`. The default is 80% of the probe range. |
| Rapid rise | Compare against the lowest prior value in the last five minutes. The default rise is 10 percentage points. A falling reading, missing prior sample or high-water alert clears the rise alert. |
| Pump | Raise an alert for timeout, fault or interlock, or when the pump reports ON at a water or moisture cutoff. |
| Insect report | Record the reported type and available row and plant numbers. The owner can acknowledge an insect alert. A motion sensor alone cannot identify an insect. |
| Stale data | A live sample older than 45 seconds is stale. The soil panel also rejects a fault sample for automatic ranking. |

**Charts.** The water graph accepts `1h`, `24h` or `7d`. For more than 240 readings it keeps the first and last points and the minimum and maximum within time buckets. The runtime chart sums `runtime_ms` over seven calendar days for the current field and device. Missing reports can leave gaps.

**Browser notifications.** [field.js](static/js/field.js) polls the monitoring page every 15 seconds when eligible. It pauses while hidden unless notifications are enabled. Alerts can still be stored while the browser is closed. Notification delivery requires the page to be open.

## IoT routes

The farm owner uses these routes through the website. Live uploads use the [device API](#device-api-and-data-flow).

| Method | Route | Action |
| --- | --- | --- |
| POST | `/iot/register/` | Register a demo or live device on a farm |
| POST | `/iot/<pk>/simulate/` | Add a sample to a demo device |
| POST | `/iot/<pk>/placement/` | Assign a device to another field or enable GPS matching |
| GET / POST | `/iot/<pk>/remove/` | Review the zone, then confirm removal as its owner |
| POST | `/iot/alerts/<pk>/acknowledge/` | Acknowledge an insect alert by alert ID |
| GET | `/iot/<pk>/history.csv` | Export a device's history |
| POST | `/iot/<pk>/rotate/` | Replace a live device key and invalidate the previous one |
| POST | `/iot/review/<pk>/` | Record a manual pest, disease or insect observation for a live rover reading |
| POST | `/iot/leaf/<pk>/` | Screen a leaf photo for a selected plant in a rover reading |

For review and photo uploads, `<pk>` identifies a reading. For simulation, history and key replacement, it identifies a device.

## Crop recommendations and leaf screening

Open **Crop Recommendation** to enter measurements manually, or start from an irrigation reading or a saved rover scan. A moisture probe supplies one input. Use a soil test for nitrogen, phosphorus, potassium and pH.

| Mode | Inputs | If the model is unavailable |
| --- | --- | --- |
| Soil, weather and season | Six soil inputs plus temperature, humidity, rainfall, region, season and irrigation method | The app shows a labelled rule-based example. |
| Soil only | Nitrogen, phosphorus, potassium, pH, moisture and soil type | The app displays an unavailable message and skips saving the result. |
| Leaf photo screening | A JPEG or PNG associated with a plant in a rover scan | The upload option appears after a separate leaf model has been trained and saved. |

To evaluate both crop models, run the first command. Run the second to train again and replace the local model file. Back up any model you want to keep.

```powershell
.\.venv\Scripts\python.exe manage.py train_crops
.\.venv\Scripts\python.exe manage.py train_crops --save
```

The bundled dataset has 10,000 rows and ten crop classes. On the 2,000-row test split, the full model achieved **80.0% accuracy** and **43.5% balanced accuracy**. The soil-only model achieved **35.2% accuracy**, below the 37.0% obtained by always choosing rice. Treat the soil-only ranking as a demonstration. The dataset's origin and measurement units remain unverified.

See [Indian farm data and model training](docs/INDIA_DATA.md) for public sources, local validation, class-level results and the `train_leaves` command. The [data directory](data/README.md) contains separate templates for field observations and labelled training data. Git excludes trained model files, so a fresh checkout needs local training to enable these features.

### Training and prediction design

```mermaid
flowchart LR
    CSV["Labelled crop CSV"] --> Features["Validate and normalise"]
    Features --> Split["Stratified 80/20 split"]
    Split --> Full["Full classifier"]
    Split --> Soil["Soil classifier"]
    Full --> Bundle["Crop model bundle"]
    Soil --> Bundle
    Input["Form or field sample"] --> Inference["Local prediction"]
    Bundle --> Inference
    Inference --> Result["Crop, score and source"]
    Result --> Advice["Fertilizer guidance"]
    Result --> History["Saved form result"]
```

1. **Prepare data.** [Preprocessing](apps/crop_recommendation/ml/preprocessing.py) maps CSV headers to feature names, validates finite numeric values and normalises categorical values. The full pipeline uses twelve inputs. The soil pipeline uses six. Both use `Recommended_Crop` as the label.
2. **Train and evaluate.** [train_crops](apps/crop_recommendation/management/commands/train_crops.py) uses the same stratified split for both pipelines. Each uses a dictionary vectorizer and an 80-tree random forest. The command reports class metrics and balanced accuracy. With `--save`, both fitted pipelines are stored together under the `field-v1` schema.
3. **Select the source.** [The crop form](apps/crop_recommendation/views.py) can use a recent irrigation sample or one plant's moisture from a saved scan. The farmer fills missing inputs and submits the form. The full model uses the submitted weather and season values. It does not automatically copy the current forecast.
4. **Predict.** [The predictor](apps/crop_recommendation/ml/predictor.py) caches the model by path and modification time. Full inference returns a crop and score. Soil-only inference ranks the top three classes. Scores describe model output, not the probability of a successful harvest.
5. **Record the outcome.** A submitted result stores its input values and source, such as `ml`, `soil-ml` or `fallback`. A demo device adds the `demo-` prefix. Unavailable results and automatic monitoring suggestions do not create recommendation records.

### Leaf screening pipeline

[train_leaves](apps/iot/management/commands/train_leaves.py) expects one image folder per class, at least two classes and at least ten images per class. [Image processing](apps/iot/vision.py) uses a 128 × 128 representation and measures colour and edge distributions across the full image and its four quadrants. A separate 100-tree random forest uses a stratified 80/20 split.

The upload view accepts JPEG and PNG images up to 6 MB and 16 megapixels, with both sides at least 48 pixels. It attaches the predicted label and score to the selected plant in the reading's scan JSON. Validate performance with independent farms, seasons and cameras before relying on a prediction.

## Configuration

Django reads a local `.env` file from the project root. Keep existing credentials private. Leave optional API keys blank to run the local demo.

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Use a private, randomly generated value for each deployment. |
| `DEBUG`, `ALLOWED_HOSTS` | Local defaults are `True` and `localhost,127.0.0.1`. Disable debug mode outside development. |
| `ML_MODEL_PATH` | Defaults to `ml_models/crop_recommendation/model.pkl`. Load only trusted model files. |
| `OPENWEATHER_API_KEY` | Enables OpenWeather requests for current conditions and forecasts. |
| `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY` | Configure Gemini with an available model name and a private key. |
| `IOT_API_KEY` | Optional shared key for legacy devices without their own key. New registrations use individual keys. |
| `SCHEMES_FEED_URL` | Optional HTTPS endpoint serving reviewed scheme records in the [import format](docs/SCHEMES.md#feed-contract). Used by `sync_schemes` when no local file is supplied. |
| `SCHEMES_FEED_TOKEN` | Optional bearer token for the configured scheme feed. Keep it on the server. |
| `HINDI_FONT` | Optional path to a Devanagari TrueType font for Hindi PDF reports. |

## Deployment and recovery

[manage.py](manage.py) runs local development and maintenance commands. [WSGI](config/wsgi.py) and [ASGI](config/asgi.py) expose the Django application to a server. The current configuration uses one SQLite file and local model files. Ingestion, browser requests and provider calls run in the application. Model training and scheme imports run as separate commands. The repository contains no background task queue or built-in scheduler.

### Deployment checklist

1. Create the Python environment from [requirements.txt](requirements.txt). Keep the database and model directories on persistent storage. Use a private `.env` at the project root and keep device credentials out of source control.
2. Configure the deployment hostnames and private key, disable debug mode, run migrations and collect static assets. Use the deployment settings when running Django's deployment check.
3. Serve the application through a WSGI or ASGI server with HTTPS. Serve the collected static assets at the configured static URL. The development server command in the quick start is for local use.
4. Point live devices at an address they can reach. The ESP32's `127.0.0.1` refers to the board itself. Configure the expected server certificate authority for HTTPS. The sketches permit plain HTTP only when their lab setting is enabled.
5. Check login, owner-scoped farm access, dashboard rendering and demo uploads. Test a live controller with motor outputs disabled. Verify the server receipt time, last contact and new alerts before field testing.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
.\.venv\Scripts\python.exe manage.py check --deploy
```

### Data protection and capacity

- **Backups.** Take a consistent SQLite backup before migrations or bulk changes. Preserve trusted model files, training metadata and private settings separately. Test restore on a separate instance before relying on a backup.
- **Device recovery.** A lost device key cannot be read back from its digest. Rotate the key in the dashboard and update the board's private configuration. Rotation invalidates the previous key.
- **Data growth.** A sensor reporting every ten seconds can create about 8,640 readings per day before additional event reports. The chart reduces plotted points after querying the selected history. No scheduled pruning job is bundled.
- **Scaling.** Measure database write contention, page latency and storage use before adding many devices. If these become limiting, evaluate a server database, indexed time-range queries and precomputed chart summaries. These are future deployment options.

### Troubleshooting

| Symptom | Check first |
| --- | --- |
| Upload returns 401 | Confirm that the device is live and that its ID and current key belong together. |
| Upload returns 400 | Inspect the JSON error, measurement ranges, required sample ID and GPS placement. |
| Water history appears empty | Check the current farm, selected period and whether samples contain `water_level`. A moisture reading alone does not supply a water chart. |
| Soil suggestion is missing | Check sample age, fault status, nutrients, pH, moisture, texture or farm soil type, NPK unit and the trained soil model. |
| A scheme is missing | Clear the search filters and inspect state, publication status, review date and deadline. Preview the reviewed feed before importing it. |
| A Hindi report fails | Check that the configured font exists and supports Devanagari and that the report dependencies are installed. |

## Folder structure

The tree groups sibling files on one line. It omits Python package markers, individual migration files, caches and virtual environment internals. The final block shows local files created during setup, training or deployment.

```text
Agri-Smart/
├── README.md
├── manage.py                            Django command entry point
├── requirements.txt                     Python dependencies
├── .env.example                         Configuration template
├── .gitignore
├── config/
│   ├── settings.py                      Apps, middleware, database and environment
│   ├── urls.py                          Top-level URL routing
│   ├── asgi.py                          ASGI application
│   └── wsgi.py                          WSGI application
├── apps/
│   ├── accounts/
│   │   ├── forms.py, models.py, urls.py, views.py
│   │   └── migrations/
│   ├── chatbot/
│   │   └── services.py, urls.py, views.py
│   ├── crop_recommendation/
│   │   ├── forms.py, models.py, services.py, urls.py, views.py
│   │   ├── ml/
│   │   │   ├── preprocessing.py         Feature names, types and normalisation
│   │   │   └── predictor.py             Model loading, ranking and fallback
│   │   ├── management/commands/train_crops.py
│   │   └── migrations/
│   ├── dashboard/
│   │   ├── admin.py, forms.py, models.py, urls.py, views.py
│   │   ├── control.py                   Staff site, permissions, reports and deletion
│   │   ├── reports.py                   PDF generation
│   │   ├── context_processors.py, language.py, hi.json
│   │   ├── templatetags/agri_i18n.py
│   │   ├── test_language.py, test_control.py
│   │   └── migrations/
│   ├── expenses/
│   │   ├── forms.py, models.py, urls.py, views.py
│   │   └── migrations/
│   ├── iot/
│   │   ├── admin.py, models.py, urls.py, views.py
│   │   ├── services.py                  Ingestion, alerts, simulation and summaries
│   │   ├── field.py                     GPS, soil and water history
│   │   ├── rover.py                     Four-plant scans and display rows
│   │   ├── vision.py                    Leaf image features and prediction
│   │   ├── management/commands/train_leaves.py
│   │   ├── tests.py, test_field.py, test_monitoring.py, test_training.py
│   │   └── migrations/
│   ├── land/
│   │   ├── admin.py, forms.py, models.py, urls.py, views.py
│   │   └── migrations/
│   ├── profit/
│   │   └── forms.py, services.py, urls.py, views.py
│   ├── schemes/
│   │   ├── admin.py, models.py, urls.py, views.py, tests.py
│   │   ├── directory.py, locations.py   Categories and regional matching
│   │   ├── catalogue.json               Initial bilingual guides
│   │   ├── places.json.gz, portals.json Location index and government links
│   │   ├── management/commands/
│   │   │   ├── build_scheme_locations.py
│   │   │   └── sync_schemes.py
│   │   └── migrations/
│   ├── soil/
│   │   └── forms.py, services.py, urls.py, views.py
│   └── weather/
│       └── services.py, urls.py, views.py
├── templates/
│   ├── base.html                        Navigation, language switch and page blocks
│   ├── admin/base_site.html             Staff theme and permission-aware navigation
│   ├── control/
│   │   ├── overview.html, chart.html, operations.html, reports.html, models.html
│   │   └── delete.html, delete_selected.html, delete_warning.html
│   ├── public/                          landing, about, contact, guide and legal
│   ├── registration/login.html
│   ├── accounts/                        register and profile
│   ├── dashboard/home.html
│   ├── land/                            list and form
│   ├── expenses/                        list and form
│   ├── profit/predict.html
│   ├── soil/guidance.html
│   ├── crop_recommendation/             form and result
│   ├── iot/                             monitor, setup, remove, soil and water
│   ├── schemes/list.html
│   ├── weather/overview.html
│   ├── chatbot/chat.html
│   └── partials/                        form, confirm_delete, fertility and icons
├── static/
│   ├── images/fields.jpg                Local field photograph
│   ├── css/                             app.css, field.css, schemes.css, portal.css, control.css
│   └── js/                              dashboard-charts.js, field.js,
│                                        field-config.js, hindi-validation.js, portal.js, control.js
├── firmware/
│   ├── FieldNode/
│   │   ├── FieldNode.ino                Sensor polling, relay logic and upload queue
│   │   ├── Sensors.h, Protocols.h        Sensor interfaces and frame decoding
│   │   └── Network.h, example.h          Transport and example configuration
│   ├── CaneRover/
│   │   ├── CaneRover.ino                Scan, retry and supervised travel
│   │   └── Network.h, example.h
│   └── tests/protocols.cpp              Sensor protocol tests
├── data/
│   ├── README.md
│   ├── crop_remmendation_dataset.csv    Bundled demonstration data
│   ├── crop_training_template.csv
│   └── field_observations_template.csv
└── docs/
    ├── FIELD_SETUP.md
    ├── HARDWARE_INDIA.md
    ├── INDIA_DATA.md
    └── SCHEMES.md
```

**Local and generated files**

```text
Agri-Smart/
├── .env                                 Local settings and credentials
├── .venv/                               Python environment
├── db.sqlite3                           Application records and sessions
├── firmware/FieldNode/secrets.h         Private field controller settings
├── firmware/CaneRover/secrets.h         Private rover settings
├── ml_models/
│   ├── crop_recommendation/model.pkl    Full and soil-only classifiers
│   └── sugarcane/leaf.pkl               Optional leaf classifier
└── staticfiles/                         Output of collectstatic
```

The default crop dataset filename is spelled `crop_remmendation_dataset.csv` in the repository. Use `train_crops --csv <path>` to select another file.

[Back to overview](#agri-smart-ai)

## Verify the installation

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --plan
.\.venv\Scripts\python.exe manage.py test
```

After setup, the migration plan should show no pending operations. The automated tests cover telemetry, device access, demo separation, rover scans, crop forms, model training, language switching, location matching and scheme imports. Hardware behaviour and field accuracy require separate validation.

Run `python manage.py test apps.dashboard.test_control` to check admin access, publication, exports, single and bulk deletion, related records and self-deletion protection in a temporary test database. The [C++ protocol tests](firmware/tests/protocols.cpp) run separately with a host C++11 compiler. They exercise sensor message decoding without an ESP32.

[Back to overview](#agri-smart-ai)
