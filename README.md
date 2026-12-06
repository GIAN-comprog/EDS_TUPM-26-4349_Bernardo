# BIO-01 Heart Rate Recovery Analytics (Flask)

**Topic ID:** BIO-01 (Pillar 9, Biomedical and Wearable Systems)
**Course:** Computer Programming 1 Final Project, TUP Manila

Flask web application with registration, login, logout, a protected research dashboard, a Python
analysis pipeline, four static graphs and two playable Plotly animations.

## Dataset
- **Name:** Wearable Device Dataset from Induced Stress and Structured Exercise Sessions, v1.0.1
- **Authors:** Hongn, Bosch, Prado, Bonomini (PhysioNet, 2025)
- **URL:** https://physionet.org/content/wearable-device-dataset/1.0.1/  |  DOI: https://doi.org/10.13026/he0v-tf17
- **License:** Open Data Commons Attribution License v1.0 (redistribution allowed with attribution)
- **Variables used:** HR.csv (heart rate, bpm, 1 Hz, Empatica E4) and tags.csv (button-press event times, UTC)
- **Unique filter:** see `filter_description` in `analysis/topic_config.py` (default: cohort V1, folders S##)
- **Derived variables:** HR_end, HR_60, **HRR60 = HR_end - HR_60** (bpm). Definitions are on the Methodology page.

### Dataset Variables and Units  

This project uses two files from the original dataset:

- **HR.csv:** Contains heart rate measurements recorded by the Empatica E4 wristband at a sampling frequency of 1 Hz. Heart rate is measured in beats per minute (bpm).
- **tags.csv:** Contains button-press event timestamps recorded in UTC. These timestamps are used to identify exercise and recovery events.

The main variables derived from these files are:

| Variable | Description | Unit |
|---|---|---|
| HR_end | Average heart rate near the end of exercise | bpm |
| HR_60 | Average heart rate approximately 60 seconds after exercise | bpm |
| HRR60 | Difference between HR_end and HR_60 | bpm |
| HR_120 | Average heart rate approximately 120 seconds after exercise | bpm |
| HRR120 | Difference between HR_end and HR_120 | bpm |

HRR60 is calculated using:

`HRR60 = HR_end - HR_60`

### Unique Filter and Comparison Groups

The analysis uses **Cohort V1**, consisting of participants S01 to S18. This selection follows the original protocol and excludes Cohort V2 participants.

Two exercise conditions are compared:

- **AEROBIC:** Aerobic cycling sessions.
- **ANAEROBIC:** Anaerobic cycling sessions involving three 30-second Wingate sprints.

The filter is configured in `analysis/topic_config.py` and applied at the session level. Split recordings are configured for exclusion.

### Data Cleaning and Processing

The project uses a Python analysis pipeline to prepare the original heart rate and event timestamp data for analysis.

The configured processing rules include:

1. **Data selection:** Select Cohort V1 and the AEROBIC and ANAEROBIC session folders.
2. **Heart rate validation:** Accept heart rate measurements within the configured range of 30 to 220 bpm. Values outside this range are treated as invalid.
3. **Recording exclusions:** Exclude split recordings according to the project configuration.
4. **Recovery event identification:** Use the event timestamps in `tags.csv` to identify the end of exercise. The expected interval between the final two tags is configured between 150 and 330 seconds.
5. **Measurement windows:** Calculate HR_end using the average heart rate from 10 seconds before exercise ends up to the exercise end. Calculate HR_60 and HR_120 using 10-second windows centered approximately 60 and 120 seconds after exercise.
6. **Missing data handling:** Require at least five valid samples in each measurement window. Sessions with invalid HRR60 or HR_end values are excluded and recorded in the exclusion log.
7. **Derived measurements:** Calculate HRR60 and HRR120 by subtracting the corresponding recovery heart rate from HR_end.
8. **Statistical analysis and outlier detection:** Calculate descriptive statistics, including mean, median, sample standard deviation, variance, range, quartiles, interquartile range, and skewness. Use the 1.5 × IQR rule to flag potential outliers without automatically removing them. Compare AEROBIC and ANAEROBIC sessions using group statistics and Cohen's d when sufficient data are available. Calculate Pearson and Spearman correlations to examine the relationship between HR at the end of exercise and HRR60.  

The pipeline produces cleaned measurements, statistical tables, static graphs, and interactive Plotly animations in the `outputs/` directory.

## Components retained from Activity 10
`app.py` structure, `models.py` (User), `forms.py` (Flask-WTF), `base.html` layout, Flask-Login, SQLite.

## New in the final project
Animated auth pages, sign-out confirmation, `analysis/` pipeline, protected dashboard / data views,
protected output downloads, error handlers, POST + CSRF logout.

## Setup
```bash
python -m venv venv
venv\Scripts\activate            # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # then edit .env and set SECRET_KEY (macOS/Linux: cp)
python -c "import secrets; print(secrets.token_hex(32))"   # paste the output as SECRET_KEY
```

### Get the dataset
1. Download the ZIP (about 70 MB) from the dataset URL above and extract it anywhere.
2. `python scripts/prepare_data.py PATH_TO_EXTRACTED_FOLDER`  (copies only HR.csv, tags.csv and notes into `data/raw/`)
3. `python scripts/inspect_tags.py`  and check that the gap between the **last two tags** is about 240 s
   for each session (the recovery-event rule). If not, adjust `exercise_end_tag_from_last` and
   `cooldown_expected_s` in `analysis/topic_config.py` and document the change.

## Run
```bash
python app.py
```
Open http://127.0.0.1:5000. The empty account database is created automatically at `instance/app.db`.

## Use
1. **Sign up** (valid email, password of at least 8 characters, matching confirmation).
2. **Sign in** - you land on the protected dashboard.
3. Click **Run Analysis / Refresh Results** to regenerate everything from the raw data
   (cleaned data, tables, PNG graphs, HTML animations in `outputs/`).
4. Press **Play / Pause** inside each animation. **Sign out** shows the animated confirmation page.

## Project layout
`app.py` routes | `analysis/` pipeline (loader, stats, plots, animations) | `templates/` | `static/` public CSS and logo |
`data/` raw and cleaned data | `outputs/static|animations|tables` served only through login-protected routes.

## Known limitations
Wrist-PPG heart rate has motion artifacts; healthy 18-30 y volunteers; tag-defined end of exercise has timing
uncertainty; no diagnostic claims; association is not causation; animation 2 is cross-sectional, not time.
Acknowledge: Activity 10 laboratory manual, PhysioNet dataset, Flask, NumPy, pandas, Matplotlib, Plotly.
