---
name: toolkit-ml-training
description: Plan, implement, or assess tabular classification, regression, clustering, and anomaly detection with Project Toolkit's reusable_helpers.ml_core. Use for dataset and split design, model comparisons, dimensionality reduction, validation, calibration, and reproducible scoring.
---

# Train and evaluate tabular models

Match the requested scope. For a design question, give the decision and supporting evidence. When running an experiment, use the consuming project's environment and data access conventions. Consult the [ML module guide](../../../reusable_helpers/ml_core/README.md) for supported interfaces. If the skill has been installed separately, locate the guide in the toolkit checkout. Verify the installed version before assuming a helper exists.

## Establish what the model can learn

- Identify the unit of prediction, label source, outcome maturity, entity key, decision time and information available at that time. State which outcomes a proxy label actually measures. Trace high-impact predictors to their sources, especially features produced by the decision process being predicted.
- Choose a success metric and a reference result before comparing candidates. Distinguish ranking, probability estimation and final actions. Keep policy, costs, eligibility and domain cutoffs in the consuming project.
- Profile missingness and counts of independent entities with positive outcomes. For new-entity generalization, use `entity_report` with membership frozen at each training cutoff. Report missing support and undefined recall explicitly.

## Select the evaluation design

- For future predictions, reserve a final period with `chronological_split` and use `walk_forward` on development data only. Use `label_time` when outcomes arrive late. Verify feature availability separately with `check_availability`. For unseen-entity questions, use a group holdout or a new-entity slice within a time split as appropriate.
- Keep fitted preprocessing, selection, sampling and training within each fold. Pass unfitted estimators to `benchmark`. Compare identical folds with `compare_folds` and include skipped windows. Choose settings using development results. Preserve the final test for an independent evaluation.
- When entity histories matter, check that additional future events cannot change earlier features. Use `check_parity` on both feature frames and decisions computed for the same record keys.

## Choose only the relevant techniques

- For supervised learning, start with a simple baseline. Investigate high correlation and missingness before dropping features. Use `ablation` for related predictors, `permutation_report` on held-out observations and feature ranks across windows. Check whether a change affects constraints, interpretation or downstream policy.
- For clustering, compare original standardized features against optional PCA on the same cohort. Use `cluster_stability` to refit each transformation on every bootstrap. Report retained dimensions, segment support, lower-tail stability and profiles in original units. Reconcile cluster identities before reusing business mappings.
- For anomaly detection, fit on earlier observations and verify score direction. Treat an anomaly ranking as an input to evaluation. If using hard negatives, compare with all negatives and leave validation and test distributions intact.
- For binary probability estimates, use disjoint predictions for calibration. Check reliability and bin support. Choose any decision threshold on validation data after accounting for eligibility and review capacity. Report an infeasible result if no cutoff qualifies. Reassess calibration after a refit.

## Preserve and explain the result

Document cohort, dates, feature schema, configuration, seeds, revision and limitations. Save a local run only when within scope. Reload only trusted artifacts and verify scoring parity. Report changes from the baseline with absolute counts, missing evidence and skipped checks. Avoid including private records in reports, source files or skill content. Keep deployment, external tracking and promotion separate from local evaluation.
