# Tabular ML helpers

The optional `ml` extra provides `reusable_helpers.ml_core` on Python 3.11 and 3.12. It declares NumPy, pandas, scikit-learn and joblib. [Dependency ranges and packaging](../../pyproject.toml) live in the toolkit root. Import the capability you need. Importing the package root does not load the numerical stack.

All operating choices are explicit Python arguments. No environment variables, services, datasets bundled with the toolkit or credentials are required. The consuming project owns raw data, labels, feature availability, entity identity, costs, review policy, estimator selection, output paths and release decisions.

## Module guide

| Import below `reusable_helpers.ml_core` | Public operations | Returned values and constraints |
|---|---|---|
| [data](data/) | `validate_dataset`, `profile`, `check_availability` | Check required fields, composite keys, observed numbers and input availability. The profile includes missingness and numeric distributions. |
| [data](data/) | `chronological_split`, `grouped_split`, `walk_forward`, `hard_negatives` | Holdouts return copies. Walk-forward and sampling return positional indices. The caller must supply only development rows to window generation and only training rows to sampling. |
| [features](features/) | `history_features`, `CorrelationFilter`, `numeric_pipeline` | Historical features preserve row order and exclude equal timestamps. Fit transformations within training partitions. |
| [training](training/) | `fit_supervised`, `positive_scores`, `benchmark`, `soft_vote` | Clone estimators for binary classification or regression. Compare models on supplied disjoint train/validation pairs. Single-class training windows have an explicit status. The voter is unfitted. |
| [training](training/) | `fit_anomaly`, `cluster_stability` | Return fitted pipelines and either higher-is-more-unusual Isolation Forest scores or cluster metrics. Stability uses independently refitted bootstrap pipelines and requires a clusterer with `predict`. |
| [experiments](experiments/) | `parameter_trials`, `ablation` | Return per-fold comparisons for parameter settings or omitted groups. Candidate selection and the final refit belong to the caller. |
| [evaluation](evaluation/) | `classification_metrics`, `regression_metrics`, `slice_metrics`, `entity_report`, `errors` | Evaluate decisions and scores. Report entity support against earlier history. Misclassified records retain their original unique keys. Undefined rates are null. |
| [evaluation](evaluation/) | `threshold_table`, `select_threshold`, `ScoreCalibrator`, `calibration_report`, `group_bootstrap` | Compare attainable decisions including ties, calibrate held-out probabilities, inspect reliability and resample whole independent groups. Undefined bootstrap replicates withhold the interval. |
| [explainability](explainability/) | `permutation_report`, `shap_report`, `importance_stability` | Compare held-out permutation loss and importance ranks. Supply SHAP values in row and feature order, with an explicit output index for three-dimensional arrays. |
| [artifacts](artifacts/) | `ModelBundle`, `save_run`, `list_runs`, `load_trusted_run` | Save each run to a fresh local directory containing a JSON manifest and compressed model. Listing reads manifests only. |
| [inference](inference/) | `predict`, `check_parity` | Validate feature names, restore fitted order, replay preprocessing and calibration, and optionally apply an eligibility mask. Parity compares ordered frames with unique keys. |
| [monitoring](monitoring/) | `performance_by_period`, `alert_load`, `check_limits` | Report performance on matured outcomes, daily capacity excess and unavailable or breached metrics. Use the existing [drift monitor](../monitoring/drift/) with the separate `drift` extra for PSI and SHAP drift. |
| [reporting](reporting/) | `compare_folds`, `bar_chart`, `save_report` | Aggregate only shared complete folds. Write escaped HTML tables and optional nonnegative bar charts locally. |

## Configuration and limits

| Choice | Default and constraints |
|---|---|
| Input | Named pandas columns, aligned Series indices, one row per observation. Binary labels are 0 and 1. Use finite scores in [0, 1]. Datetimes are converted to UTC. Naive timestamps are treated as UTC. |
| Partitions | Time split uses fractions 0.70 and 0.15 for training and validation. The remainder is test. Ties stay together. The group holdout defaults to 20% of groups. Walk-forward requires a positive window count, uses blocks of unique times and defaults to zero gap. Optional label timestamps must precede validation to qualify for training. |
| History and sampling | Supply grouping columns, timestamp, numeric value and positive fixed-duration windows. Only earlier observed rows contribute. Hard-negative sampling takes a fraction in (0, 1], rounds down with a minimum of one negative, and retains all positives. |
| Transformations | Median imputation and standardization. Optional absolute correlation filtering keeps the first representative in column order. PCA accepts a positive integer count or variance fraction in (0, 1). Truncated SVD accepts a positive integer and skips centering. Correlation filtering requires dense inputs. |
| Training | Supply cloneable scikit-learn estimators. Binary models must expose `predict_proba`. Optional balanced class weights require `sample_weight` support. Grid search becomes randomized when a positive trial count is supplied. Default helper seed is 0. Set estimator seeds separately. |
| Evaluation | Binary metrics default to cutoff 0.5. Selection requires a minimum recall in (0, 1]. Optional `max_alerts` limits total alerts in the selection period. Miss and false alarm costs default to 0 and 1. Ineligible positives remain in recall. An infeasible selection returns `None`. |
| Calibration and uncertainty | `ScoreCalibrator.fit` accepts labels followed by independent probabilities. Sigmoid is the default, isotonic is optional. Reliability uses 10 bins by default. Group bootstrap defaults to 1,000 draws and a 95% percentile interval. |
| Artifacts | Supply a code revision, strict JSON metrics and parameters, and ordered training features. The fingerprint covers training feature names and values. Record target version, policy, splits and external dependencies in metadata. Binary bundles require an explicit threshold. |

Use only trusted joblib artifacts in a compatible environment. Deserialization can execute code. The manifest supports reproducibility and does not authenticate files. Reports include the supplied table contents, so choose aggregate tables for sharing.

The [workflow skill](../../.agents/skills/toolkit-ml-training/SKILL.md) is repository-local. It guides experiment design and interpretation. The Python helpers work independently of it.
