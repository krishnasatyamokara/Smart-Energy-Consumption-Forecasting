# Filament — Smart Energy Consumption Analysis & Prediction

A data-driven household energy analytics application that combines time-series preprocessing, circuit-level insights, machine-learning forecasting, and an interactive Flask dashboard.

> **Project status:** Working portfolio prototype using a public household electricity dataset. The included live-monitoring view replays recorded measurements; it is not connected to physical IoT hardware.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [Dataset](#dataset)
- [Data Pipeline](#data-pipeline)
- [Machine Learning](#machine-learning)
- [Results](#results)
- [Application Architecture](#application-architecture)
- [Flask API](#flask-api)
- [Project Structure](#project-structure)
- [Setup and Run](#setup-and-run)
- [Retrain the Models](#retrain-the-models)
- [Limitations and Responsible Interpretation](#limitations-and-responsible-interpretation)
- [Future Improvements](#future-improvements)
- [Acknowledgements](#acknowledgements)

## Overview

Household electricity use changes throughout the day and varies across appliances and circuits. Understanding these patterns can help users make better-informed decisions about energy use.

Filament processes historical electricity measurements to:

1. Explore household consumption patterns over time.
2. Compare estimated energy use across monitored circuits.
3. Forecast short-term household energy demand.
4. Compare a Linear Regression baseline with an LSTM model.
5. Present consumption summaries and rule-based energy-saving suggestions in a web dashboard.

The application is built with Python and Flask. Its dashboard uses HTML, CSS, JavaScript, and Chart.js.

## Key Features

- **Consumption overview:** household usage summaries, average daily use, peak hour, estimated cost, and estimated CO₂.
- **Time-based analysis:** hourly, daily, weekly, and monthly consumption views.
- **Circuit-level insights:** usage share and hourly profiles for monitored circuits.
- **Consumption heatmap:** average usage by day of week and hour.
- **Forecasting:** compare Linear Regression and LSTM forecasts for a configurable horizon.
- **Model evaluation:** view MAE, RMSE, R², and the project's aggregate accuracy measure.
- **What-if prediction:** request a one-hour prediction using recent load, hour of day, and weekend status.
- **Energy suggestions:** rule-based recommendations derived from observed usage patterns.
- **Recorded-data replay:** a dashboard view that replays historical readings to demonstrate a live-monitoring interface.
- **Flask API:** JSON endpoints provide data to the frontend.

## Technology Stack

| Area | Tools |
|---|---|
| Programming language | Python 3.12 |
| Data manipulation | Pandas, NumPy |
| Machine learning | Scikit-learn |
| Deep learning | TensorFlow / Keras |
| Data visualization | Matplotlib, Chart.js |
| Backend | Flask |
| Frontend | HTML, CSS, JavaScript |
| Model persistence | Joblib, Keras model files |
| Data format | CSV, JSON |

## Dataset

This project uses the **Appliance-Level Electricity Consumption Dataset** by Nasrin Kianpoor and Bjarte Hoff, published by UiT – The Arctic University of Norway.

- **Dataset DOI:** [10.18710/D3RK2I](https://doi.org/10.18710/D3RK2I)
- **Location:** Narvik, Norway
- **Household:** two-person household
- **Collection period:** 26 September 2021 to 19 October 2021
- **Sampling interval:** 10 minutes
- **Monitored circuits:** 14 outgoing household circuits plus the main meter

The dataset contains current and power-factor measurements for individual circuits, three-phase voltage measurements, and an aggregate household measurement. The original dataset documentation is included at `data/raw/DATASET_README.txt`.

### Circuit descriptions

The source documentation describes circuits associated with loads such as the stove, lighting and outlets, hot-water tank, washing room, bathroom and hallway, bedrooms, dishwasher and kitchen outlets, heat pump, basement, living room, garage, IT equipment, and EV charging station.

The application groups these monitored circuits into readable device/area labels. These are **circuit-level measurements and groupings**; a circuit may contain more than one appliance, so the labels should not be interpreted as individually metered appliance readings.

### Important source-column validation note

The source documentation describes `Circuit_0_Power.csv` as aggregate household power in watts. In the supplied CSV, the measurement column name differs from the name described in that documentation. The current ingestion script uses the aggregate file as the main-meter series. Before treating all derived values as calibrated physical measurements, verify the source column semantics and units against the dataset provider's metadata and measurement documentation.

## Data Pipeline

The raw files are combined by timestamp and circuit in `ml/ingest_raw.py`.

The processing script:

1. Reads the three line-to-line voltage files and calculates an average voltage series.
2. Reads each circuit's current and power-factor series.
3. Aligns measurements by timestamp.
4. Derives estimated circuit power using the implemented relationship:

   `P = V × I × PF`

5. Adds the aggregate main-meter series.
6. Writes a tidy dataset to `data/smart_home_energy.csv`.

The tidy dataset contains:

| Column | Description |
|---|---|
| `timestamp` | Measurement timestamp |
| `device` | Circuit/device grouping label |
| `room` | Associated room or area grouping |
| `power_w` | Power value used by the application pipeline |

The analytics engine then cleans and reshapes the data, handles missing intervals, resamples it to hourly energy values, and creates features for forecasting. The current preprocessing implementation interpolates short internal gaps and uses hour-of-day medians for remaining missing values before downstream analysis. These imputation choices can affect results and should be considered when interpreting the forecasts.

## Machine Learning

Two forecasting approaches are implemented.

### 1. Linear Regression

Linear Regression is used as the baseline forecasting model. The feature pipeline includes time-based variables and historical load information, including lagged and rolling values.

### 2. Long Short-Term Memory (LSTM)

LSTM is a recurrent neural network architecture designed for sequential data. It uses a sequence of previous hourly observations to estimate future energy use.

### Evaluation metrics

The models are evaluated on a chronological held-out test segment using:

- **MAE (Mean Absolute Error):** average absolute prediction error.
- **RMSE (Root Mean Squared Error):** error metric that gives larger errors more weight.
- **R²:** coefficient of determination.
- **Aggregate accuracy:** a project-defined measure calculated from total absolute error relative to total actual energy. It is not a standard classification accuracy score.

The split recorded with the included model results is chronological: 384 training hours, 82 validation hours, and 83 test hours.

## Results

The following values are read from the included `models/results.json` file.

| Metric | Linear Regression | LSTM |
|---|---:|---:|
| MAE | 0.9074 | 1.1092 |
| RMSE | 1.4259 | 1.9074 |
| R² | 0.4009 | -0.0721 |
| Project-defined aggregate accuracy | 76.06% | 70.74% |

**Interpretation:** On the currently saved test results, Linear Regression performs better than LSTM across the reported metrics. The negative LSTM R² indicates that its predictions did not outperform a test-set mean baseline under this evaluation.

These are the results stored with this project version, not a guarantee of future performance. Results may change when the data, preprocessing, feature set, random initialization, or training configuration changes.

## Application Architecture

```text
                  ┌──────────────────────────┐
                  │     Raw CSV Dataset      │
                  │ Current / PF / Voltage   │
                  │      Main Meter         │
                  └────────────┬─────────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │     Data Ingestion       │
                  │      ingest_raw.py       │
                  └────────────┬─────────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  Cleaning & Feature      │
                  │  Engineering (engine.py) │
                  └────────────┬─────────────┘
                               │
                 ┌─────────────┴─────────────┐
                 ▼                           ▼
       ┌──────────────────┐       ┌──────────────────┐
       │ Linear Regression│       │       LSTM       │
       └─────────┬────────┘       └─────────┬────────┘
                 └─────────────┬─────────────┘
                               ▼
                  ┌──────────────────────────┐
                  │       Flask API          │
                  │         app.py            │
                  └────────────┬─────────────┘
                               │ JSON
                               ▼
                  ┌──────────────────────────┐
                  │   Web Dashboard          │
                  │ HTML / CSS / JS / Charts │
                  └──────────────────────────┘
```

## Flask API

The Flask application exposes the following routes:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Serves the dashboard |
| `GET` | `/api/summary` | Returns household summary metrics |
| `GET` | `/api/consumption` | Returns consumption series; supports `period` and `device` query parameters |
| `GET` | `/api/heatmap` | Returns day/hour heatmap values |
| `GET` | `/api/devices` | Returns circuit/device usage and hourly profiles |
| `GET` | `/api/forecast` | Returns forecasts; supports `hours` query parameter |
| `GET` | `/api/models` | Returns saved model evaluation results |
| `POST` | `/api/predict` | Predicts the next hour from supplied inputs |
| `GET` | `/api/suggestions` | Returns rule-based energy suggestions |
| `GET` | `/api/live` | Returns the next replayed historical reading |
| `POST` | `/api/ingest` | Applies a temporary simulated reading override |
| `GET` | `/plot/devices.png` | Returns a Matplotlib device/circuit chart |

### Example requests

Get the summary:

```bash
curl http://127.0.0.1:5000/api/summary
```

Get daily consumption:

```bash
curl "http://127.0.0.1:5000/api/consumption?period=daily"
```

Get a 24-hour forecast:

```bash
curl "http://127.0.0.1:5000/api/forecast?hours=24"
```

Request a prediction:

```bash
curl -X POST http://127.0.0.1:5000/api/predict \
  -H "Content-Type: application/json" \
  -d "{\"recent_kwh\":1.5,\"hour\":12,\"weekend\":false}"
```

The `/api/ingest` route is a demonstration hook. Its current implementation stores a temporary in-memory override; it does not persist readings to a database or connect to a physical sensor.

## Project Structure

```text
smart-energy/
│
├── app.py
├── train.py
├── requirements.txt
├── README.md
│
├── data/
│   ├── raw/
│   │   ├── Circuit_0_PF.csv
│   │   ├── Circuit_0_Power.csv
│   │   ├── Circuit_*_Current.csv
│   │   ├── Circuit_*_PF.csv
│   │   ├── L*_Voltage.csv
│   │   └── DATASET_README.txt
│   └── smart_home_energy.csv
│
├── ml/
│   ├── __init__.py
│   ├── engine.py
│   └── ingest_raw.py
│
├── models/
│   ├── linear_regression.joblib
│   ├── lstm.keras
│   ├── scaler.joblib
│   └── results.json
│
├── templates/
│   └── index.html
│
└── static/
    ├── css/
    │   └── style.css
    └── js/
        ├── app.js
        └── vendor/
            └── chart.umd.js
```

## Setup and Run

### Prerequisites

- Python 3.12 recommended
- pip
- Windows, macOS, or Linux

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd smart-energy
```

Replace the placeholder with your repository URL.

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
```

**macOS / Linux:**

```bash
python3 -m venv .venv
```

### 3. Activate the environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

TensorFlow is included for LSTM support. If TensorFlow is unavailable in the environment, the application code has a fallback model path; check the dashboard/model metadata to identify which deep model is active.

### 5. Start the application

```bash
python app.py
```

Open the dashboard:

[http://127.0.0.1:5000](http://127.0.0.1:5000)

The application initializes its model/data state when it starts. Keep the terminal open while using the dashboard.

## Retrain the Models

To train the models with the current dataset and configuration:

```bash
python train.py
```

To run the available tuning option:

```bash
python train.py --tune --epochs 40
```

The model artifacts and evaluation output are stored in `models/`.

## Limitations and Responsible Interpretation

- The dataset covers one household and a limited collection period. It may not represent other homes, climates, tariffs, or usage habits.
- Some circuit labels describe a group of loads rather than one individually metered appliance. The dashboard should therefore be interpreted as circuit-level analysis.
- Missing readings are imputed during preprocessing. Imputed values are estimates, not observed measurements.
- The current forecasting results are modest; Linear Regression is the stronger model in the saved evaluation. The project does not claim a 95% prediction accuracy.
- Cost and CO₂ estimates use configurable constants in `ml/engine.py`. They are illustrative and should be changed for a target region/provider before real-world use.
- The live dashboard replays historical readings. The ingest endpoint is a temporary simulation hook, not production IoT ingestion.
- The electrical calculation and aggregate-meter column should be validated against source metadata before using the derived circuit values for engineering or billing decisions.

## Future Improvements

- Validate circuit power calculations and source measurement units against the dataset provider's technical documentation.
- Add more households and longer observation periods.
- Compare additional forecasting models and strengthen time-series validation.
- Add weather, occupancy, and calendar features where suitable data is available.
- Add automated unit and API tests.
- Add persistent storage for incoming sensor data.
- Integrate authenticated real IoT devices and secure ingestion.
- Add configuration for local electricity tariffs and grid-emissions factors.
- Deploy the application and publish a working demo.

## Acknowledgements

Dataset: **Appliance-Level Electricity Consumption Dataset**, Nasrin Kianpoor and Bjarte Hoff, UiT – The Arctic University of Norway.

DOI: [https://doi.org/10.18710/D3RK2I](https://doi.org/10.18710/D3RK2I)

Please consult the dataset's repository/record for its terms of use and attribution requirements before redistributing the raw data.
