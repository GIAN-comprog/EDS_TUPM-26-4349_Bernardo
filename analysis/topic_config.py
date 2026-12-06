"""
BIO-01  Heart Rate Recovery  --  the ONLY file that defines the research topic.
Everything (filters, cleaning, statistics, graphs, animations, dashboard text)
reads from this dictionary. Nothing in the results is hard-coded.
"""

TOPIC = {
    # ---------- identity ----------
    "topic_id": "BIO-01",
    "pillar": "Biomedical and Wearable Systems",
    "title": "Heart Rate Recovery After Aerobic and Anaerobic Cycling Measured "
             "by a Wrist-Worn Wearable: A Flask-Based Analytics Dashboard",
    "problem": ("Heart rate recovery (HRR) - how quickly heart rate falls after exercise stops - "
                "is a common indicator of cardiovascular and autonomic response. Wearables make "
                "HRR observable outside the laboratory, but their derived heart-rate signal is "
                "noisy and the exercise type changes the recovery pattern."),
    "research_question": ("How does 60-second heart rate recovery (HRR60) measured by a wrist-worn "
                          "Empatica E4 differ between aerobic and anaerobic cycling sessions, and "
                          "how is it associated with the heart rate reached at the end of exercise?"),

    # ---------- dataset provenance ----------
    "dataset_name": "Wearable Device Dataset from Induced Stress and Structured Exercise Sessions (v1.0.1)",
    "dataset_authors": "Hongn, Bosch, Prado, Bonomini",
    "dataset_url": "https://physionet.org/content/wearable-device-dataset/1.0.1/",
    "dataset_doi": "https://doi.org/10.13026/he0v-tf17",
    "dataset_license": "Open Data Commons Attribution License v1.0 (ODC-By 1.0)",
    "device": "Empatica E4 wristband (PPG-derived heart rate, 1 Hz)",

    # ---------- raw data layout (copied here by scripts/prepare_data.py) ----------
    "data_root": "data/raw/Wearable_Dataset",
    "session_folders": {"AEROBIC": "AEROBIC", "ANAEROBIC": "ANAEROBIC"},
    "required_files": ["HR.csv", "tags.csv"],

    # ---------- variables ----------
    "var_a": "hrr60_bpm",          # primary variable  (HR_end - HR at +60 s)
    "var_b": "hr_end_bpm",         # second variable   (HR at end of exercise)
    "units": {
        "hrr60_bpm": "bpm", "hr_end_bpm": "bpm", "hr_peak_bpm": "bpm",
        "hr_60s_bpm": "bpm", "hr_120s_bpm": "bpm", "hrr120_bpm": "bpm",
        "hrr60_pct": "%", "exercise_duration_s": "s", "cooldown_interval_s": "s",
    },
    "labels": {
        "hrr60_bpm": "HRR60 (bpm)", "hr_end_bpm": "HR at end of exercise (bpm)",
    },

    # ---------- comparison groups ----------
    "group_col": "session",
    "group_a": "AEROBIC",
    "group_b": "ANAEROBIC",

    # ---------- recovery-event definition (VERIFY with scripts/inspect_tags.py) ----------
    # tags.csv = button presses marking protocol segments. Working assumption:
    # the LAST tag ends the cool-down, the one before it ends the exercise.
    "exercise_end_tag_from_last": 2,
    "cooldown_expected_s": [150, 330],      # accept 3-5 min between the last two tags
    "hr_valid_range_bpm": [30, 220],       # physiologically plausible HR; others -> NaN + flagged
    "window_end_s": 10,                    # HR_end  = mean HR in [t_end-10, t_end]
    "window_rec_half_s": 5,                # HR_60   = mean HR in [t_end+55, t_end+65]
    "min_window_samples": 5,               # need >=5 valid 1-Hz samples in a window
    "exclude_split_recordings": True,      # folders like S11_a / S11_b (documented in dataset)

    # ---------- YOUR UNIQUE FILTER (Stage 3) ----------
    # Columns available on the session table: participant, session, cohort ("V1"=S##, "V2"=f##)
    # ops: ==, !=, in, not_in      stage "session" = applied at Stage 3
    "filters": [
        {"column": "cohort", "op": "==", "value": "V1", "stage": "session"},
    ],
    "filter_description": ("Cohort V1 only (participants S01-S18, original protocol: 4-min cool-down, "
                           "three 30-s Wingate sprints for the anaerobic test)."),

    # ---------- statistics conventions ----------
    "ddof": 1,
    "ddof_note": "Sample standard deviation and variance (NumPy ddof=1): the volunteers are a sample.",
    "outlier_k": 1.5,
    "missing_rule": "Listwise deletion: sessions with an invalid HR window (<5 valid samples) are excluded and logged.",
    "min_group_n": 3,
    "anim_t_range_s": [-60, 180],          # seconds relative to end of exercise
    "anim_step_s": 5,
    "preview_rows": 15,
}
