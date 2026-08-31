# QIS — AI Dynamic Quality Inspection System

Predicts whether a manufactured part will be defective **before** it reaches
final inspection, using only the process and sensor data available while the
part is being made.

A quality engineer gets three things: a probability, the reason behind it, and
a corrective action. An operator gets a live floor view that reads like the
control panel already bolted to the machine.

---

## What it does

| Layer | What's in it |
|---|---|
| **ML** | XGBoost on a 200,000-row process dataset. Leakage-guarded feature engineering, temporal + random evaluation, cost-based threshold tuning. |
| **API** | FastAPI, 78 modules, **67 REST endpoints**, **3 WebSocket channels**, SQLite persistence, TreeSHAP explanations, audit trail. |
| **UI** | React + TypeScript, five pages, ECharts + Chart.js, live WebSocket feed, industrial HMI styling. |

## Two datasets, one pipeline

The same feature pipeline, API and dashboard run over both. Switching is one
environment variable — `QIS_DATASET=ai4i` — and nothing else in the codebase
knows the difference.

| | Synthetic plant | **AI4I 2020 (real public benchmark)** |
|---|---|---|
| Source | `ml/generate_dataset.py` | UCI dataset 601 (Matzka, 2020) |
| Rows | 200,000 | 10,000 |
| Positives | 6.61% | 3.39% |
| Machines | 12 | 1 milling machine |
| Features used | 51 | 27 (24 not measured, dropped) |
| ROC-AUC | 0.9394 | 0.9838 |
| **PR-AUC** | **0.6274** | **0.8343** |
| Recall | 0.8522 | 0.8627 |
| Precision | 0.3287 | 0.3697 |

```bash
python ml/loaders/ai4i.py --input ai4i2020.csv   # -> data/ai4i_canonical.csv
python ml/train.py --dataset ai4i                # -> ml/artifacts/ai4i/
QIS_DATASET=ai4i python run.py                   # serve it
```

**Read PR-AUC, not ROC-AUC, on AI4I.** At 3.4% positives ROC-AUC is saturated
and uninformative: raw sensors alone score 0.973, and every feature set lands
within noise of that. PR-AUC separates them properly. The synthetic dataset's
headline was reported as ROC-AUC, and on reflection that was the weaker choice.

### Headline results

```
ROC-AUC          0.9394      (held-out test, stratified random split)
PR-AUC           0.6274
Recall           0.8522      at the shipped action limit of 0.54
Precision        0.3287
Defect rate      6.61%       (13,212 defects in 200,000 parts)

Robustness check (temporal split, trained on the past, tested on the newest 15%)
ROC-AUC          0.9312      — the 0.008 gap is the model's decay rate
```

---

## Quick start

Two terminals, about three minutes.

### 1 · Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Generate the dataset and train (only needed once — artifacts are included,
# but the full CSV is not, so regenerate it if you want to retrain).
cd ../ml
python generate_dataset.py     # ~200k rows -> data/manufacturing_dataset.csv
python eda.py                  # -> data/eda_report.json
python train.py                # -> ml/artifacts/*.json

cd ../backend
python run.py
```

API on **http://localhost:8000** · Swagger on **/docs**

### 2 · Frontend

```bash
cd frontend
npm install
npm run dev
```

UI on **http://localhost:5173** (Vite proxies `/api` and `/ws` to port 8000).

### Or: Docker

```bash
docker compose up --build
```

UI on **http://localhost:8080**, API on **http://localhost:8000**.

### Verify everything works

```bash
cd backend
python smoke_test.py
```

Boots the real app — model load, schema, asset discovery, simulator — then
exercises every endpoint and all three sockets, including registering a machine
of a type the model has never seen and scoring it. **100 checks, no mocks.**

It discovers the fleet from the API rather than assuming one, so it passes
against both datasets:

```bash
python smoke_test.py                      # synthetic  -> 100 passed
QIS_DATASET=ai4i python smoke_test.py     # AI4I       -> 100 passed
```

---

## Project layout

```
qis/
├── ml/                              training-time code
│   ├── domain.py                    synthetic plant definition (generator only)
│   ├── loaders/ai4i.py              UCI AI4I 2020 -> canonical schema
│   ├── generate_dataset.py          200k-row synthetic plant
│   ├── features.py                  feature engineering + leakage guard
│   ├── eda.py                       EDA report the dashboard serves
│   ├── train.py                     XGBoost pipeline, dual evaluation
│   └── artifacts/                   model.json, metrics.json, metadata
│
├── backend/
│   ├── run.py                       entry point
│   ├── smoke_test.py                end-to-end verification
│   └── app/
│       ├── core/                    config, logging, errors, lifespan
│       ├── db/                      engine, session, schema, seeding
│       ├── models/                  8 SQLAlchemy tables
│       ├── schemas/                 Pydantic request/response contracts
│       ├── services/                all business logic (12 services)
│       ├── api/v1/endpoints/        10 routers, 67 endpoints
│       ├── ws/                      connection manager + 3 channels
│       ├── simulator/               background production feed
│       └── ml/                      bridge to ml/features.py
│
└── frontend/
    └── src/
        ├── api/                     typed fetch client
        ├── hooks/                   useApi, useWebSocket, useLiveFeed, useCountUp
        ├── components/              andon stack, DRO, risk dial, SHAP bars…
        └── pages/                   Floor · Parts · Machines · Quality · Model
```

---

## Design decisions worth defending

### The metrology columns are deliberately thrown away

`surface_roughness_ra`, `dimensional_deviation_mm` and `wall_thickness_mm` are
in the dataset and correlate strongly with the label. They are **excluded from
the feature set**, because they are measured *after* the part is machined. In
production they simply do not exist at prediction time, so training on them
would inflate the offline score and produce a model that cannot be deployed.

`features.py::assert_no_leakage()` raises if any of them reach the feature
matrix. The rule is enforced by code, not by a comment.

### The fleet is data, never code

There is no hardcoded machine list anywhere in the backend. Machines and
products are either **discovered from whatever dataset is in `data/`** at first
boot, or **registered through the API** — `POST /api/v1/machines`,
`POST /api/v1/machines/import`, or the *Register a machine* form on the
Machines page. With no dataset present the system starts with an empty floor
and invites you to add one.

This works because the model does not consume machine identity:

| Not a feature | Feature instead |
|---|---|
| `machine_id` | `machine_type`, `machine_age_days`, `nominal_spindle_rpm` |
| `line` | `spindle_speed_deviation`, `thermal_deviation` |
| `product_code` | `material_hardness_hb`, `tolerance_mm` |
| `shift` | `hour_of_day`, `is_night_shift` |

Identifiers memorise the specific assets in one plant. Train on `machine_id`
and the model has nothing to say about M-13 on its first day, and every new
asset forces a retrain. Train on machine *properties* and a machine registered
one minute ago is scoreable on its next part. Dropping the identifiers cost
nothing measurable — ROC-AUC went from 0.9389 to **0.9394** — which is itself
the evidence that they were carrying no signal the properties did not already
carry.

A `machine_type` the model has never seen (say `LASER_CUTTER`) is handled as an
unknown category: XGBoost routes it down its default branch and the numeric
process features carry the decision. The UI says so explicitly when you enter a
new type. The smoke test covers exactly this case.

You can also score a machine that is *not registered at all* by describing it
inline in the prediction request:

```json
POST /api/v1/predict
{
  "machine_id": "NEW-ASSET-01",
  "machine_type": "CNC_MILL",
  "nominal_spindle_rpm": 9000,
  "nominal_temp_c": 64,
  "tolerance_mm": 0.03,
  "product_code": "PRD-1002",
  ...
}
```

### Feature engineering that transfers, and the part that did not

Recomputing AI4I's failure mechanisms from raw sensors reproduces its own flags
exactly — power outside 3500-9000 W matches PWF's 95 rows, and a sub-8.6 K
temperature gap under 1380 rpm matches HDF's 115. That was tempting to ship.

An ablation over 8 seeds says otherwise:

| Feature set | PR-AUC |
|---|---|
| Raw sensors only (6) | 0.7605 |
| + first-principles physics (21) | **0.8284** |
| + AI4I's published threshold constants (27) | 0.8904 |

The last row is worth +0.062 PR-AUC and **every point of it comes from knowing
how this dataset was generated**. No label is touched, so it is not leakage —
but nobody hands you those constants on a real machine, so the lift would not
transfer and the reported number would flatter the model. Those six features
were removed; see `EXCLUDED_TUNED_CONSTANTS` in `ml/features.py`.

What survives is physics that holds on any spindle: power is torque times
angular velocity, heat still has to go somewhere, strain accumulates as wear
times torque. That is worth +0.068 PR-AUC over raw sensors and it travels.

If a plant *does* know its own limits, the right move is to feed them in as
data — as the AI4I loader does with `overstrain_limit_nm_min` — not to hardcode
another machine's constants in the pipeline.

### A missing sensor is not a zero

Every sensor column is nullable end to end: database, API contract, alert
rules, UI. A plant that does not measure coolant flow stores `NULL`, never
`0.0`, because zero flow means *starved* and is one of the strongest defect
signals the model has. Writing 0 for "unknown" would inject a false alarm into
every row.

The alert rules skip on `None` rather than substituting a default — a machine
with no coolant sensor has not starved its coolant. That is what lets one rules
engine run over a plant with fifteen signals and one with five.

### Train/serve parity is structural

The FastAPI service imports `ml/features.py` directly rather than
reimplementing feature engineering. A feature cannot be computed one way
offline and a different way online, because there is only one implementation.
Categorical levels are frozen into `model_meta.json` at training time and
re-applied at inference.

### The threshold is not 0.5

In quality inspection a false negative (a defect reaching the customer) costs
far more than a false positive (an extra manual check). The shipped action
limit minimises expected cost at **C_FN = 10, C_FP = 1**, tuned on the
validation set and frozen before touching test data. That is why the model runs
at 85% recall and 33% precision rather than a balanced split — catching
defects is the job; re-inspection is cheap.

The Model page exposes this as a slider so a quality engineer can re-price the
trade-off without retraining anything.

### Two splits, both reported

A stratified random split is the standard tabular benchmark and gives the
headline 0.9389. A chronological split — train on older production, test on the
newest 15% — gives 0.9315. The gap is not a failure; it is a measurement of how
fast the model goes stale as machine age and wear cycles drift forward, and
therefore how often it must be retrained.

### Every prediction is explained and audited

Predictions return TreeSHAP contributions (XGBoost's `pred_contribs`, no extra
dependency) mapped to plain-English driver names, plus a specific action —
*"Check the coolant nozzle and filter — flow is below spec"*, not just a
number. Each inference is appended to `prediction_audit` with the model
version and a payload digest, because quality systems get audited.

### The loop closes

`PATCH /inspections/{record_id}/ground-truth` accepts the metrology result once
the part has actually been measured. That drives the live confusion matrix on
the Quality page and is the hook any future retraining pipeline would use.

---

## Performance notes

Two real bugs found and fixed while building, both worth knowing about:

**N+1 eager loading.** `Machine.inspections` was declared `lazy="selectin"`,
so every machine lookup pulled that machine's entire inspection history — and
`Inspection.machine` was `lazy="joined"`, which triggered it on every row of
every paginated list. Seeding 2,500 rows took over a minute. Switching the
collection to `lazy="noload"` brought it to **five seconds**.

**Frontend entry bundle.** ECharts and Chart.js together put 1.5 MB in the
entry chunk. Route-level `React.lazy` plus vendor `manualChunks` cut the entry
chunk to **33 kB**, with Chart.js deferred to the one page that uses it.

---

## API surface

Full interactive docs at `/docs`. The endpoints that matter:

```
POST   /api/v1/predict                          score one part (+ SHAP factors)
POST   /api/v1/predict/batch                    up to 1000 parts
POST   /api/v1/predict/explain                  explanation only
GET    /api/v1/inspections                      filterable history
PATCH  /api/v1/inspections/{id}/ground-truth    close the loop
POST   /api/v1/machines                         register a machine
POST   /api/v1/machines/import                  bulk register from an asset export
PUT    /api/v1/machines/{id}                    update setpoints
DELETE /api/v1/machines/{id}                    retire a machine
GET    /api/v1/machines/types/known             types the model was trained on
GET    /api/v1/machines/health                  fleet health scores
GET    /api/v1/analytics/scoreboard             whole dashboard, one round trip
GET    /api/v1/analytics/control-chart          SPC p-chart with 3σ limits
GET    /api/v1/analytics/confusion-matrix       live accuracy on measured parts
GET    /api/v1/analytics/cost-impact            model vs. inspect-none / inspect-all
GET    /api/v1/model/threshold/sweep            precision/recall/cost by threshold
POST   /api/v1/model/reload                     hot-reload after retraining

WS     /ws/inspections                          every scored part
WS     /ws/machines                             telemetry + KPI ticks
WS     /ws/alerts                               alerts needing an operator
```

---

## Configuration

Copy `backend/.env.example` to `backend/.env` to override anything:

| Variable | Default | Purpose |
|---|---|---|
| `QIS_DATASET` | `synthetic` | `synthetic` or `ai4i` — selects model, data and simulator |
| `QIS_DATABASE_URL` | `sqlite:///./qis.db` | Point at Postgres for a real deployment |
| `QIS_SIMULATOR_ENABLED` | `true` | Turn off the synthetic live feed |
| `QIS_SIMULATOR_INTERVAL_SECONDS` | `2.0` | Tick rate |
| `QIS_ALERT_RISK_THRESHOLD` | `0.75` | When a part raises an alert |
| `QIS_CORS_ORIGINS` | `localhost:5173` | Allowed frontend origins |

---

## Honest limits of the AI4I run

* **One machine.** AI4I records a single milling machine, so the fleet view
  shows one asset. Splitting rows at random to fake a fleet would be fabrication.
* **No timestamps.** `UDI` is the production sequence; timestamps are
  synthesised at a fixed cycle time so the trend and SPC charts have an axis.
  They are a presentation device, not data, and not a feature.
* **Small test set.** 1,501 rows with 51 positives. PR-AUC varies ±0.05 across
  seeds — quote it to two decimals, not four.
* **Documented label noise.** 9 rows are labelled failure with no mode flagged
  and 18 the reverse. Left untouched; silently repairing labels to raise a
  score is not defensible later.
* **AI4I is itself synthetic**, modelled on a real milling machine. It is a
  peer-reviewed, widely benchmarked dataset rather than real plant telemetry.
  For genuinely real data, SECOM (UCI) or Bosch Production Line Performance
  are the next step.
* **The simulator is off on AI4I.** It generates the synthetic plant's sensor
  mix, which this model was never trained on; streaming it would be scoring
  out-of-distribution data.

## About the data

The dataset is synthetic, generated by `ml/generate_dataset.py`. It is not
random: a latent risk score is built from real process physics — tool wear,
vibration, thermal deviation from setpoint, coolant starvation, maintenance
debt, and a material-hardness × feed-rate interaction — plus per-machine random
effects and an irreducible noise term. The label is drawn from
`Bernoulli(sigmoid(risk))`.

That structure matters: the signal is genuinely non-linear with interactions,
so gradient boosting earns its place, and the noise term creates a Bayes
ceiling so the model cannot trivially reach AUC 1.0. Generation is
deterministic under `seed=42`.

### Pointing it at your own plant

1. Drop your CSV at `data/manufacturing_dataset.csv` with, at minimum, a
   `machine_id` column. Machines and products are discovered from it on first
   boot.
2. Map your column names to the ones in `ml/features.py::NUMERIC_RAW`. Anything
   you cannot supply is fine — missing features become `NaN` and XGBoost
   handles them natively.
3. If your data has a pass/fail column, point `TARGET_COLUMN` at it and run
   `python ml/train.py`. The AUC you get is then honestly earned rather than a
   property of the generator.
4. If it has no label, the supervised model does not apply; anomaly detection
   over the same features would be the right approach instead.

The feature pipeline, API and UI are dataset-agnostic — only the loader
changes.

---

## What would come next

- Drift monitoring on the feature distributions, wired to the existing audit table
- Scheduled retraining triggered by the temporal-split gap widening
- Authentication and role-based access (operator vs. quality engineer)
- Postgres + TimescaleDB for the inspection history at real plant volume
- Per-machine model specialisation, once there is enough data per asset
