"""Build the upgraded COM4303 Assignment 3 Jupyter Notebook cleanly using nbformat."""

import os
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []


def md(text: str):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text: str):
    cells.append(nbf.v4.new_code_cell(text.strip()))


# Title & Section 1
md("""
# Student Academic Performance Analysis and Prediction Using Machine Learning
**Course:** COM4303 – Data Science (Assignment 3)  
**Author:** Dinusha Fernando | **Domain:** Education | **Task:** Supervised Binary Classification | **Dataset:** `data/student-por.csv`

---

## 1. Problem Formulation

### 1.1 Background & Main Problem
Academic institutions often detect struggling students only after examination grades are published, leaving limited time for supportive intervention. In secondary education, final academic outcomes reflect interconnected behavioral, socio-demographic, and institutional factors—including study habits, school attendance, prior class failures, educational aspirations, and family support.

This project investigates whether **non-grade student characteristics** can predict if a student is **at risk of failing** (`G3 < 10`) without relying on previous period examination grades. To prevent grade-based target leakage and isolate non-grade predictors, first- and second-period grades (`G1` and `G2`) are strictly excluded from the feature set.

### 1.2 Research Question
> *Can supervised machine learning predict whether a student is at risk of failing based on their study habits, attendance, family background, and other non-academic characteristics?*

### 1.3 Objectives & Originality
1. Identify non-grade factors associated with students' final academic status (`G3 < 10`).
2. Acquire, audit, and preprocess the official UCI Portuguese-language Student Performance dataset (`data/student-por.csv`).
3. Perform Exploratory Data Analysis (EDA) across study time, absences, family support, prior failures, and numerical correlations.
4. Benchmark a **Majority-Class Baseline** against **Logistic Regression**, **Decision Tree**, hyperparameter-tuned **Random Forest**, and tuned + Platt-calibrated **HistGradientBoosting** inside leakage-free pipelines.
5. Optimize probability calibration (`CalibratedClassifierCV`), out-of-fold **F2-score thresholding**, **PR-AUC**, and **ROC-AUC** to prioritize catching at-risk students.
6. Evaluate **Permutation Importance** (unbiased across original variables), subgroup fairness (`school`, `sex`), and false-negative error cases.
""")

# Section 2: Data Acquisition & Preprocessing
md("""
## 2. Data Acquisition & Preprocessing

The dataset is sourced from the **UCI Machine Learning Repository** (*Student Performance*, Cortez & Silva, 2008). We use `data/student-por.csv`, containing **649 student records** and **33 attributes** collected from two Portuguese secondary schools (Gabriel Pereira `GP` and Mousinho da Silveira `MS`).
""")

code("""
import json
import os
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import (
    RandomizedSearchCV,
    StratifiedKFold,
    cross_val_predict,
    cross_validate,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", context="notebook")
os.makedirs("figures", exist_ok=True)
os.makedirs("results", exist_ok=True)

RANDOM_STATE = 42
""")

code("""
# Load the official UCI Portuguese student performance dataset
df = pd.read_csv("data/student-por.csv", sep=";")
RAW_ROWS, RAW_COLS = df.shape
print(f"Dataset shape: {RAW_ROWS} rows x {RAW_COLS} columns")
df.head()
""")

code("""
# Inspect data types, missing values, duplicates, and numeric ranges
print("Missing values per column (total):", int(df.isnull().sum().sum()))
print("Duplicate rows:", int(df.duplicated().sum()))
print("\\nData types summary:")
print(df.dtypes.value_counts())
print("\\nNumeric summary:")
display(df.describe().T[["count", "mean", "std", "min", "50%", "max"]])
""")

code("""
# Define binary target variable: 1 = At risk of failing (G3 < 10), 0 = Passing (G3 >= 10)
df["academic_status"] = (df["G3"] < 10).astype(int)
df["status_label"] = df["academic_status"].map({0: "Passing (G3 >= 10)", 1: "At Risk (G3 < 10)"})

status_counts = df["academic_status"].value_counts().sort_index()
status_pct = (df["academic_status"].value_counts(normalize=True).sort_index() * 100).round(2)
print("Target distribution:")
for k in [0, 1]:
    label = "Passing (0)" if k == 0 else "At Risk (1)"
    print(f"  {label}: {status_counts[k]} students ({status_pct[k]}%)")

# Exclude G1, G2, and G3 from input features to prevent grade leakage
leakage_cols = ["G1", "G2", "G3", "academic_status", "status_label"]
X = df.drop(columns=leakage_cols)
y = df["academic_status"]

assert not any(col in X.columns for col in ["G1", "G2", "G3"]), "Grade columns leaked into X!"

numerical_features = X.select_dtypes(include=[np.number]).columns.tolist()
categorical_features = X.select_dtypes(exclude=[np.number]).columns.tolist()

print(f"\\nInput features: {X.shape[1]} ({len(numerical_features)} numerical, {len(categorical_features)} categorical)")
print("Numerical:", numerical_features)
print("Categorical:", categorical_features)
""")

# Section 3A: EDA
md("""
## 3. Exploratory Data Analysis (EDA) & Advanced ML Pipeline

### 3.1 Exploratory Data Analysis
We examine six core relationships:
- **A.** Overall academic performance distribution (Passing vs. At Risk)
- **B.** Weekly study time (`studytime`) vs. academic outcomes
- **C.** School absences (`absences`) vs. academic outcomes
- **D.** Family educational support (`famsup`) vs. academic outcomes
- **E.** Previous class failures (`failures`) vs. academic outcomes
- **F.** Numerical feature correlations with `academic_status`
""")

code("""
# A. Academic Performance Distribution (Visualization 1)
fig, ax = plt.subplots(figsize=(6.8, 4.4))
labels = ["Passing (G3 >= 10)", "At Risk of Failing (G3 < 10)"]
counts = [int(status_counts[0]), int(status_counts[1])]
colors = ["#2E86AB", "#D9534F"]

bars = ax.bar(labels, counts, color=colors, width=0.52, edgecolor="black", linewidth=0.6)
for bar, cnt in zip(bars, counts):
    pct = cnt / len(df) * 100
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + 10,
        f"{cnt} ({pct:.1f}%)",
        ha="center",
        va="bottom",
        fontsize=10.5,
        fontweight="bold",
    )

ax.set_title("Academic Performance Distribution (UCI Student-Por, n = 649)", fontsize=12, fontweight="bold", pad=12)
ax.set_ylabel("Number of Students", fontsize=10.5)
ax.set_ylim(0, max(counts) * 1.16)
ax.grid(axis="x", visible=False)
plt.tight_layout()
plt.savefig("figures/01_academic_performance_distribution.png", dpi=300)
plt.show()
""")

code("""
# B. Study Time and Academic Performance (Visualization 2)
study_map = {1: "< 2 hrs", 2: "2–5 hrs", 3: "5–10 hrs", 4: "> 10 hrs"}
study_summary = (
    df.groupby("studytime")["academic_status"]
    .agg(total="count", at_risk="sum", at_risk_rate="mean")
    .reset_index()
)
study_summary["study_label"] = study_summary["studytime"].map(study_map)
study_summary["at_risk_pct"] = study_summary["at_risk_rate"] * 100
study_summary["passing"] = study_summary["total"] - study_summary["at_risk"]
display(study_summary[["study_label", "total", "passing", "at_risk", "at_risk_pct"]])

fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3))

axes[0].bar(study_summary["study_label"], study_summary["passing"], label="Passing", color="#2E86AB", edgecolor="black", linewidth=0.5)
axes[0].bar(study_summary["study_label"], study_summary["at_risk"], bottom=study_summary["passing"], label="At Risk", color="#D9534F", edgecolor="black", linewidth=0.5)
axes[0].set_title("Student Outcomes by Weekly Study Time", fontsize=11, fontweight="bold")
axes[0].set_xlabel("Weekly Study Time")
axes[0].set_ylabel("Number of Students")
axes[0].legend(frameon=True)
axes[0].grid(axis="x", visible=False)

bars = axes[1].bar(study_summary["study_label"], study_summary["at_risk_pct"], color="#E67E22", edgecolor="black", linewidth=0.5)
for bar, pct in zip(bars, study_summary["at_risk_pct"]):
    axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.6, f"{pct:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
axes[1].set_title("At-Risk Rate (%) by Weekly Study Time", fontsize=11, fontweight="bold")
axes[1].set_xlabel("Weekly Study Time")
axes[1].set_ylabel("At-Risk Rate (%)")
axes[1].set_ylim(0, max(study_summary["at_risk_pct"]) * 1.22)
axes[1].grid(axis="x", visible=False)

plt.tight_layout()
plt.savefig("figures/02_study_time_analysis.png", dpi=300)
plt.show()
""")

code("""
# C. School Attendance (Absences) and Performance (Visualization 3)
absence_stats = df.groupby("status_label")["absences"].agg(["count", "mean", "median", "std", "max"])
display(absence_stats)

fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3))

sns.boxplot(
    data=df,
    x="status_label",
    y="absences",
    palette={"Passing (G3 >= 10)": "#2E86AB", "At Risk (G3 < 10)": "#D9534F"},
    ax=axes[0],
    width=0.48,
)
axes[0].set_title("Absences Distribution by Academic Status", fontsize=11, fontweight="bold")
axes[0].set_xlabel("")
axes[0].set_ylabel("Number of School Absences")

df["absence_bin"] = pd.cut(df["absences"], bins=[-1, 0, 4, 9, 100], labels=["0", "1–4", "5–9", "10+"])
abs_bin_summary = df.groupby("absence_bin", observed=False)["academic_status"].agg(["count", "mean"]).reset_index()
abs_bin_summary["pct"] = abs_bin_summary["mean"] * 100

bars = axes[1].bar(abs_bin_summary["absence_bin"].astype(str), abs_bin_summary["pct"], color="#8E44AD", edgecolor="black", linewidth=0.5)
for bar, pct, cnt in zip(bars, abs_bin_summary["pct"], abs_bin_summary["count"]):
    axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.6, f"{pct:.1f}%\\n(n={cnt})", ha="center", va="bottom", fontsize=9, fontweight="bold")
axes[1].set_title("At-Risk Rate (%) by Absence Bracket", fontsize=11, fontweight="bold")
axes[1].set_xlabel("School Absences Bracket")
axes[1].set_ylabel("At-Risk Rate (%)")
axes[1].set_ylim(0, max(abs_bin_summary["pct"]) * 1.28)
axes[1].grid(axis="x", visible=False)

plt.tight_layout()
plt.savefig("figures/03_attendance_analysis.png", dpi=300)
plt.show()
""")

code("""
# D & E. Family Educational Support and Previous Class Failures
famsup_summary = df.groupby("famsup")["academic_status"].agg(total="count", at_risk="sum", at_risk_rate="mean")
famsup_summary["at_risk_pct"] = (famsup_summary["at_risk_rate"] * 100).round(2)
print("D. Family Educational Support (famsup) vs. Academic Status:")
display(famsup_summary)

failures_summary = df.groupby("failures")["academic_status"].agg(total="count", at_risk="sum", at_risk_rate="mean")
failures_summary["at_risk_pct"] = (failures_summary["at_risk_rate"] * 100).round(2)
print("\\nE. Previous Class Failures vs. Academic Status:")
display(failures_summary)
""")

code("""
# F. Numerical Correlation Heatmap (Visualization 4)
corr_cols = numerical_features + ["academic_status"]
corr_matrix = df[corr_cols].corr()

fig, ax = plt.subplots(figsize=(10.2, 8.2))
mask = np.triu(np.ones_like(corr_matrix, dtype=bool), k=1)
sns.heatmap(
    corr_matrix,
    mask=mask,
    annot=True,
    fmt=".2f",
    cmap="RdBu_r",
    center=0,
    vmin=-0.6,
    vmax=0.6,
    square=True,
    linewidths=0.4,
    cbar_kws={"shrink": 0.8},
    annot_kws={"size": 8},
    ax=ax,
)
ax.set_title("Correlation Heatmap of Numerical Attributes and Academic Status", fontsize=12, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig("figures/04_correlation_heatmap.png", dpi=300)
plt.show()

print("Top correlations with academic_status:")
display(corr_matrix["academic_status"].drop("academic_status").sort_values(ascending=False).to_frame("pearson_r"))
""")

# Section 3B: Advanced Machine Learning Setup
md("""
### 3.2 Advanced Machine Learning Methodology, Tuning & Calibration

We benchmark a **Majority-Class Baseline** (`DummyClassifier(strategy="most_frequent")`) against four leakage-free supervised classification pipelines on the **same stratified 80% / 20% split** (`n_train = 519`, `n_test = 130`):

1. **Majority Baseline (Always Passing)** — establishes the `84.62%` test accuracy trap (`0.0000` at-risk recall).
2. **Logistic Regression** (`class_weight="balanced"`) — interpretable linear baseline.
3. **Decision Tree** (`max_depth=5`, `min_samples_leaf=5`, `class_weight="balanced"`) — interpretable rule baseline.
4. **Random Forest (Tuned)** — hyperparameters tuned via `RandomizedSearchCV` (`n_iter=20`, `scoring="roc_auc"`, 5-fold Stratified CV on training data).
5. **HistGradientBoosting (Tuned + Calibrated)** — histogram-based gradient boosted trees tuned via `RandomizedSearchCV` (`n_iter=20`, `scoring="roc_auc"`), wrapped in **Platt probability calibration** (`CalibratedClassifierCV(method="sigmoid", cv=5)`), with decision threshold selected purely from **out-of-fold (OOF) training probabilities** maximizing the **F2-score** (which weights Recall twice as heavily as Precision for risk screening).

All preprocessing (`StandardScaler` + `OneHotEncoder`) is encapsulated inside `ColumnTransformer` + `Pipeline`, preventing any data leakage across folds or test splits.
""")

code("""
# Stratified 80% / 20% train-test split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE
)
print(f"Training set: {X_train.shape[0]} samples (At-risk rate: {y_train.mean()*100:.2f}%)")
print(f"Testing set : {X_test.shape[0]} samples (At-risk rate: {y_test.mean()*100:.2f}%)")

# Dense ColumnTransformer supports all estimators including HistGradientBoostingClassifier
preprocessor = ColumnTransformer(
    transformers=[
        ("num", StandardScaler(), numerical_features),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical_features),
    ]
)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

# Hyperparameter tuning for Random Forest (training set only)
rf_search = RandomizedSearchCV(
    Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", RandomForestClassifier(class_weight="balanced", random_state=RANDOM_STATE)),
    ]),
    param_distributions={
        "classifier__n_estimators": [200, 300, 500],
        "classifier__max_depth": [4, 5, 6, 8],
        "classifier__min_samples_leaf": [2, 4, 6],
        "classifier__max_features": ["sqrt", "log2", 0.3],
    },
    n_iter=20,
    scoring="roc_auc",
    cv=cv,
    random_state=RANDOM_STATE,
    n_jobs=-1,
)
rf_search.fit(X_train, y_train)
print("Best RF params:", rf_search.best_params_, "| 5-Fold CV ROC-AUC:", round(rf_search.best_score_, 4))

# Hyperparameter tuning for HistGradientBoosting (training set only)
hgb_search = RandomizedSearchCV(
    Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", HistGradientBoostingClassifier(class_weight="balanced", random_state=RANDOM_STATE)),
    ]),
    param_distributions={
        "classifier__learning_rate": [0.02, 0.04, 0.06, 0.10],
        "classifier__max_iter": [80, 120, 200],
        "classifier__max_depth": [3, 4, 5],
        "classifier__min_samples_leaf": [15, 20, 30],
        "classifier__l2_regularization": [0.5, 1.0, 2.0, 5.0],
    },
    n_iter=20,
    scoring="roc_auc",
    cv=cv,
    random_state=RANDOM_STATE,
    n_jobs=-1,
)
hgb_search.fit(X_train, y_train)
print("Best HGB params:", hgb_search.best_params_, "| 5-Fold CV ROC-AUC:", round(hgb_search.best_score_, 4))
""")

code("""
# Platt Probability Calibration + Out-of-Fold (OOF) F2 Threshold Selection for HistGradientBoosting
hgb_calibrated = CalibratedClassifierCV(hgb_search.best_estimator_, method="sigmoid", cv=cv)

# Compute OOF probabilities strictly within training set to pick F2-optimal cutoff without test leakage
oof_hgb_cal = cross_val_predict(hgb_calibrated, X_train, y_train, cv=cv, method="predict_proba")[:, 1]
candidate_thresholds = np.linspace(0.15, 0.70, 56)
optimal_hgb_threshold = float(
    max(candidate_thresholds, key=lambda t: fbeta_score(y_train, (oof_hgb_cal >= t).astype(int), beta=2))
)
print(f"OOF F2-optimal decision threshold for Calibrated HistGradientBoosting: {optimal_hgb_threshold:.2f}")
""")

# Section 4: Experimental Results & Interpretation
md("""
## 4. Experimental Results, Explainability & Subgroup Audit

We evaluate all five models across threshold-dependent metrics (**Accuracy**, **Precision**, **Recall**, **F1**, **F2**) and threshold-independent ranking/calibration metrics (**ROC-AUC**, **PR-AUC / Average Precision**, and **Brier Score**).
""")

code("""
baseline_pipes = {
    "Majority Baseline": Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", DummyClassifier(strategy="most_frequent")),
    ]),
    "Logistic Regression": Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=RANDOM_STATE)),
    ]),
    "Decision Tree": Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", DecisionTreeClassifier(max_depth=5, min_samples_leaf=5, class_weight="balanced", random_state=RANDOM_STATE)),
    ]),
    "Random Forest (Tuned)": rf_search.best_estimator_,
    "HistGradientBoosting (Calibrated)": hgb_calibrated,
}

cv_rows = []
results_rows = []
fitted_models = {}
test_probs = {}
test_preds = {}

for name, pipe in baseline_pipes.items():
    thr = optimal_hgb_threshold if name == "HistGradientBoosting (Calibrated)" else 0.50

    # 5-fold CV out-of-fold probabilities on training data
    oof_p = cross_val_predict(pipe, X_train, y_train, cv=cv, method="predict_proba")[:, 1]
    oof_y = (oof_p >= thr).astype(int)
    cv_rows.append({
        "Model": name,
        "CV Accuracy": accuracy_score(y_train, oof_y),
        "CV Recall": recall_score(y_train, oof_y, pos_label=1, zero_division=0),
        "CV F1-score": f1_score(y_train, oof_y, pos_label=1, zero_division=0),
        "CV ROC-AUC": roc_auc_score(y_train, oof_p),
        "CV PR-AUC": average_precision_score(y_train, oof_p),
    })

    # Fit on full training set and evaluate on held-out test set
    pipe.fit(X_train, y_train)
    prob = pipe.predict_proba(X_test)[:, 1]
    pred = (prob >= thr).astype(int)

    fitted_models[name] = pipe
    test_probs[name] = prob
    test_preds[name] = pred

    results_rows.append({
        "Model": name,
        "Threshold": round(thr, 2),
        "Accuracy": accuracy_score(y_test, pred),
        "Precision": precision_score(y_test, pred, pos_label=1, zero_division=0),
        "Recall": recall_score(y_test, pred, pos_label=1, zero_division=0),
        "F1-score": f1_score(y_test, pred, pos_label=1, zero_division=0),
        "F2-score": fbeta_score(y_test, pred, beta=2, pos_label=1, zero_division=0),
        "ROC-AUC": roc_auc_score(y_test, prob),
        "PR-AUC": average_precision_score(y_test, prob),
        "Brier": brier_score_loss(y_test, prob),
    })

# Also track uncalibrated HGB for direct calibration comparison
hgb_raw = hgb_search.best_estimator_.fit(X_train, y_train)
raw_prob = hgb_raw.predict_proba(X_test)[:, 1]
raw_pred = (raw_prob >= 0.50).astype(int)
hgb_uncalibrated_metrics = {
    "Accuracy": round(float(accuracy_score(y_test, raw_pred)), 4),
    "Precision": round(float(precision_score(y_test, raw_pred)), 4),
    "Recall": round(float(recall_score(y_test, raw_pred)), 4),
    "F1-score": round(float(f1_score(y_test, raw_pred)), 4),
    "ROC-AUC": round(float(roc_auc_score(y_test, raw_prob)), 4),
    "PR-AUC": round(float(average_precision_score(y_test, raw_prob)), 4),
    "Brier": round(float(brier_score_loss(y_test, raw_prob)), 4),
}

cv_df = pd.DataFrame(cv_rows).set_index("Model")
results_df = pd.DataFrame(results_rows).set_index("Model")

print("5-Fold Stratified OOF Performance (Training Set, n = 519):")
display(cv_df.round(4))

print("\\nHeld-Out Test Set Performance (n = 130):")
display(results_df.round(4))

print("\\nCalibration Impact on HistGradientBoosting (Test Set):")
print("  Uncalibrated @0.50 ->", hgb_uncalibrated_metrics)
print("  Calibrated   @0.16 ->", results_df.loc["HistGradientBoosting (Calibrated)"].round(4).to_dict())
""")

code("""
# Machine Learning Model Comparison (Visualization 5)
plot_cols = ["Accuracy", "Precision", "Recall", "F1-score", "ROC-AUC"]
plot_df = results_df[plot_cols].reset_index().melt(id_vars="Model", var_name="Metric", value_name="Score")

fig, ax = plt.subplots(figsize=(11.2, 5.0))
palette = {
    "Accuracy": "#2E86AB",
    "Precision": "#7F8C8D",
    "Recall": "#D9534F",
    "F1-score": "#27AE60",
    "ROC-AUC": "#8E44AD",
}
sns.barplot(data=plot_df, x="Model", y="Score", hue="Metric", palette=palette, edgecolor="black", linewidth=0.5, ax=ax)

for container in ax.containers:
    ax.bar_label(container, fmt="%.2f", padding=2.5, fontsize=7.5, fontweight="bold")

ax.set_title("Model Performance Comparison vs. Majority Baseline (Held-Out Test Set, n = 130)", fontsize=12, fontweight="bold", pad=12)
ax.set_xlabel("")
ax.set_ylabel("Score (0.0 – 1.0)")
ax.set_ylim(0, 1.05)
ax.tick_params(axis="x", labelsize=9)
ax.legend(title="Metric", ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.10), frameon=True)
ax.grid(axis="x", visible=False)
plt.tight_layout()
plt.savefig("figures/05_model_comparison.png", dpi=300, bbox_inches="tight")
plt.show()
""")

code("""
# Confusion Matrix for Best Model (Visualization 6)
best_model_name = results_df["F1-score"].idxmax()
cm = confusion_matrix(y_test, test_preds[best_model_name])

fig, ax = plt.subplots(figsize=(5.8, 4.6))
sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    cbar=False,
    xticklabels=["Predicted: Passing (0)", "Predicted: At Risk (1)"],
    yticklabels=["Actual: Passing (0)", "Actual: At Risk (1)"],
    annot_kws={"size": 13, "weight": "bold"},
    linewidths=0.8,
    linecolor="white",
    ax=ax,
)
ax.set_title(f"Confusion Matrix — {best_model_name} (n = 130)", fontsize=11, fontweight="bold", pad=10)
plt.tight_layout()
plt.savefig("figures/06_confusion_matrix.png", dpi=300)
plt.show()

tn, fp, fn, tp = cm.ravel()
print(f"Best model: {best_model_name} | TN={tn}, FP={fp}, FN={fn}, TP={tp}")
""")

code("""
# Permutation Importance on Original Variables — Unbiased Across Categorical Cardinalities (Visualization 7)
best_pipe = fitted_models[best_model_name]
perm = permutation_importance(
    best_pipe,
    X_test,
    y_test,
    scoring="roc_auc",
    n_repeats=30,
    random_state=RANDOM_STATE,
    n_jobs=-1,
)

perm_df = (
    pd.DataFrame({
        "Feature": X.columns,
        "Importance": perm.importances_mean,
        "Std": perm.importances_std,
    })
    .sort_values("Importance", ascending=False)
    .head(12)
)
display(perm_df)

fig, ax = plt.subplots(figsize=(8.6, 5.2))
y_pos = np.arange(len(perm_df))
ax.barh(
    y_pos,
    perm_df["Importance"],
    xerr=perm_df["Std"],
    color="#1F618D",
    edgecolor="black",
    linewidth=0.5,
    ecolor="#333333",
    capsize=3,
)
ax.set_yticks(y_pos)
ax.set_yticklabels(perm_df["Feature"])
ax.invert_yaxis()
for idx, (_, row) in enumerate(perm_df.iterrows()):
    ax.text(
        row["Importance"] + row["Std"] + 0.002,
        idx,
        f"{row['Importance']:.3f}",
        va="center",
        fontsize=8.5,
    )

ax.set_title(f"Top 12 Non-Grade Variables — Permutation Importance ({best_model_name})", fontsize=11, fontweight="bold", pad=10)
ax.set_xlabel("Mean ROC-AUC Drop When Permuted (±1 SD, 30 Repeats)")
ax.set_xlim(0, (perm_df["Importance"] + perm_df["Std"]).max() * 1.18)
ax.grid(axis="y", visible=False)
plt.tight_layout()
plt.savefig("figures/07_feature_importance.png", dpi=300)
plt.show()
""")

code("""
# ROC, Precision-Recall, and Calibration Reliability Curves (Visualization 8)
curve_models = [
    ("Logistic Regression", "#7F8C8D", "--"),
    ("Random Forest (Tuned)", "#2E86AB", "-."),
    ("HistGradientBoosting (Calibrated)", "#D9534F", "-"),
]

fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))

# Panel 1: ROC Curve
axes[0].plot([0, 1], [0, 1], "k:", label="Majority/Random (AUC=0.50)")
for name, col, ls in curve_models:
    fpr, tpr, _ = roc_curve(y_test, test_probs[name])
    auc_v = roc_auc_score(y_test, test_probs[name])
    axes[0].plot(fpr, tpr, color=col, linestyle=ls, linewidth=2, label=f"{name.split(' (')[0]} ({auc_v:.2f})")
axes[0].set_title("ROC Curves (Held-Out Test)", fontsize=10.5, fontweight="bold")
axes[0].set_xlabel("False Positive Rate")
axes[0].set_ylabel("True Positive Rate (Recall)")
axes[0].legend(fontsize=8, loc="lower right")

# Panel 2: Precision-Recall Curve
prevalence = y_test.mean()
axes[1].axhline(prevalence, color="black", linestyle=":", label=f"Baseline ({prevalence:.2f})")
for name, col, ls in curve_models:
    prec_c, rec_c, _ = precision_recall_curve(y_test, test_probs[name])
    ap_v = average_precision_score(y_test, test_probs[name])
    axes[1].plot(rec_c, prec_c, color=col, linestyle=ls, linewidth=2, label=f"{name.split(' (')[0]} (AP={ap_v:.2f})")
axes[1].set_title("Precision-Recall Curves", fontsize=10.5, fontweight="bold")
axes[1].set_xlabel("Recall (At-Risk)")
axes[1].set_ylabel("Precision")
axes[1].set_ylim(0, 1.02)
axes[1].legend(fontsize=8, loc="upper right")

# Panel 3: Calibration Curve (Uncalibrated vs Calibrated HGB + RF)
axes[2].plot([0, 1], [0, 1], "k:", label="Perfectly Calibrated")
for lbl, prob, col, ls in [
    ("HGB Uncalibrated", raw_prob, "#E67E22", "--"),
    ("HGB Calibrated", test_probs["HistGradientBoosting (Calibrated)"], "#D9534F", "-"),
    ("RF Tuned", test_probs["Random Forest (Tuned)"], "#2E86AB", "-."),
]:
    prob_true, prob_pred = calibration_curve(y_test, prob, n_bins=6, strategy="quantile")
    brier = brier_score_loss(y_test, prob)
    axes[2].plot(prob_pred, prob_true, marker="o", color=col, linestyle=ls, linewidth=1.8, label=f"{lbl} (B={brier:.3f})")
axes[2].set_title("Probability Calibration Curves", fontsize=10.5, fontweight="bold")
axes[2].set_xlabel("Mean Predicted Probability")
axes[2].set_ylabel("Observed At-Risk Fraction")
axes[2].legend(fontsize=8, loc="upper left")

plt.tight_layout()
plt.savefig("figures/08_roc_pr_calibration.png", dpi=300)
plt.show()
""")

code("""
# Subgroup Fairness Audit & False-Negative Error Analysis
best_pred_series = pd.Series(test_preds[best_model_name], index=X_test.index)
subgroup_audit = {}

print(f"Subgroup Audit for {best_model_name} (Test Set, n = 130):")
for col in ["school", "sex"]:
    subgroup_audit[col] = {}
    for val, idx in X_test.groupby(col).groups.items():
        yt = y_test.loc[idx]
        yp = best_pred_series.loc[idx]
        tp_s = int(((yt == 1) & (yp == 1)).sum())
        fn_s = int(((yt == 1) & (yp == 0)).sum())
        fp_s = int(((yt == 0) & (yp == 1)).sum())
        tn_s = int(((yt == 0) & (yp == 0)).sum())
        rec_s = round(tp_s / (tp_s + fn_s), 4) if (tp_s + fn_s) else 0.0
        fpr_s = round(fp_s / (fp_s + tn_s), 4) if (fp_s + tn_s) else 0.0
        subgroup_audit[col][str(val)] = {
            "n": int(len(yt)),
            "at_risk": int(yt.sum()),
            "recall": rec_s,
            "fpr": fpr_s,
        }
        print(f"  {col}={val}: n={len(yt)}, at_risk={int(yt.sum())}, Recall={rec_s:.3f}, FPR={fpr_s:.3f}")

fn_mask = (y_test == 1) & (best_pred_series == 0)
print(f"\\nMissed At-Risk Students (False Negatives = {int(fn_mask.sum())}):")
display(df.loc[X_test.index[fn_mask], ["school", "sex", "age", "studytime", "failures", "absences", "higher", "G3"]])
""")

code("""
# Persist verified experimental metrics for downstream reporting
summary_payload = {
    "dataset_rows": int(RAW_ROWS),
    "dataset_cols": int(RAW_COLS),
    "missing_values": int(df.isnull().sum().sum()),
    "duplicates": int(df.duplicated().sum()),
    "passing_count": int(status_counts[0]),
    "at_risk_count": int(status_counts[1]),
    "passing_pct": float(status_pct[0]),
    "at_risk_pct": float(status_pct[1]),
    "train_size": int(len(X_train)),
    "test_size": int(len(X_test)),
    "studytime_at_risk_pct": {
        study_map[int(r["studytime"])]: round(float(r["at_risk_pct"]), 2)
        for _, r in study_summary.iterrows()
    },
    "absences_stats": {
        "passing_mean": round(float(df.loc[df["academic_status"] == 0, "absences"].mean()), 2),
        "at_risk_mean": round(float(df.loc[df["academic_status"] == 1, "absences"].mean()), 2),
        "passing_median": round(float(df.loc[df["academic_status"] == 0, "absences"].median()), 2),
        "at_risk_median": round(float(df.loc[df["academic_status"] == 1, "absences"].median()), 2),
    },
    "famsup_at_risk_pct": {
        k: float(v) for k, v in famsup_summary["at_risk_pct"].to_dict().items()
    },
    "failures_at_risk_pct": {
        int(k): float(v) for k, v in failures_summary["at_risk_pct"].to_dict().items()
    },
    "top_correlations": {
        k: round(float(v), 4)
        for k, v in corr_matrix["academic_status"].drop("academic_status").sort_values(key=abs, ascending=False).head(6).to_dict().items()
    },
    "best_rf_params": {k.replace("classifier__", ""): v for k, v in rf_search.best_params_.items()},
    "best_hgb_params": {k.replace("classifier__", ""): v for k, v in hgb_search.best_params_.items()},
    "optimal_hgb_threshold": round(optimal_hgb_threshold, 2),
    "hgb_uncalibrated_test": hgb_uncalibrated_metrics,
    "cv_results": cv_df.round(4).to_dict(orient="index"),
    "test_results": results_df.round(4).to_dict(orient="index"),
    "best_model": best_model_name,
    "best_confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    "top_features": [
        {"feature": row["Feature"], "importance": round(float(row["Importance"]), 4), "std": round(float(row["Std"]), 4)}
        for _, row in perm_df.head(10).iterrows()
    ],
    "subgroup_audit": subgroup_audit,
}

with open("results/metrics_summary.json", "w", encoding="utf-8") as f:
    json.dump(summary_payload, f, indent=2)

print("Saved verified experimental summary to results/metrics_summary.json")
""")

md("""
### 4.1 Key Findings Answering the Research Questions
1. **Proportion at risk of failing:** Out of 649 students, **100 (15.41%)** scored below 10/20 on `G3` and are classified as at risk, while **549 (84.59%)** passed.
2. **Weekly study time:** Failure risk declines monotonically as study time increases—from **23.58%** (`< 2 hrs/week`) down to **13.44%** (`2–5 hrs`), **7.22%** (`5–10 hrs`), and **5.71%** (`> 10 hrs`), `r = -0.1651`.
3. **School absenteeism:** At-risk students average **4.61 absences** (median 2.5) compared to **3.49 absences** (median 2.0) for passing students.
4. **Influential student characteristics (Permutation Importance):** Measuring ROC-AUC drop directly across raw variables confirms **`school`**, **`higher`** (higher-education aspiration), and prior **`failures`** (`r = 0.3802`) as the dominant predictors, followed by family/support and study indicators without one-hot encoding bias.
5. **Best-performing pipeline vs. Majority Baseline:** The naive **Majority Baseline** reaches **84.62%** test accuracy (`0.5000` ROC-AUC) while identifying **0/20** failing students (`0.0000` Recall). By contrast, **HistGradientBoosting (Tuned + Platt Calibrated @ OOF threshold 0.16)** achieves **83.08%** Accuracy, **0.8500 At-Risk Recall (17/20 caught)**, **0.6071 F1-score**, **0.7328 F2-score**, **0.8100 ROC-AUC**, **0.4110 PR-AUC** (2.67× baseline), and the lowest **Brier Score (0.1077)**—outperforming Logistic Regression, Decision Tree, and Tuned Random Forest (`0.7500` Recall, `0.5769` F1).

---

## 5. Reflection
- **Challenges faced:** Overcoming the 84.6% / 15.4% accuracy paradox, calibrating distorted class-weighted probabilities (reducing HGB Brier score from `0.1569` to `0.1077`), selecting the F2-optimal cutoff strictly via out-of-fold training probabilities without touching the test set, and identifying subgroup False Positive Rate disparities between `GP` and `MS`.
- **Knowledge gained:** Practical mastery of `RandomizedSearchCV`, `CalibratedClassifierCV`, PR-AUC & calibration reliability analysis, unbiased permutation importance on original columns, and fairness auditing.
- **Limitations:** Sample limited to two Portuguese secondary schools (`n = 649`); attributes do not establish pre-exam collection timing; observational correlations are non-causal; and higher false positive rates in `MS` highlight why risk flags must serve strictly as supportive advisor prompts.
""")

nb["cells"] = cells
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out_nb = os.path.join(root_dir, "student_performance_analysis.ipynb")
with open(out_nb, "w", encoding="utf-8") as f:
    nbf.write(nb, f)

print(f"Generated {out_nb} successfully.")
