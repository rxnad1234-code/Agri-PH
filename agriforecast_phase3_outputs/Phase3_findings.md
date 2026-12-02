# AgriForecast PH — Phase 3 Model Evaluation

Data: cleaned PSA monthly regional vegetable prices.
Method choice is based on **2025 validation MAE**, never on the 2026 test results.
Training uses only targets observed by 2024-12 for validation and by 2025-12 for testing.
Test set uses forecast origins in 2026 and observed targets through the last available month.
The model is subsequently refit using all available observed outcomes for future forecasts.

## Model selection

- 1-month ahead: **Random Forest**
- 2-month ahead: **Random Forest**
- 3-month ahead: **Random Forest**

## Actual evaluation metrics (PHP/kg)

|   horizon_months | split           | method         |   observations |   MAE_PHP_per_kg |   RMSE_PHP_per_kg | chosen_from_validation   |
|-----------------:|:----------------|:---------------|---------------:|-----------------:|------------------:|:-------------------------|
|                1 | validation_2025 | Seasonal Naive |            990 |           14.134 |            20.824 | False                    |
|                1 | validation_2025 | Random Forest  |            990 |            9.615 |            15.213 | True                     |
|                1 | test_2026       | Seasonal Naive |            720 |           14.697 |            19.267 | False                    |
|                1 | test_2026       | Random Forest  |            720 |            8.039 |            11.284 | True                     |
|                2 | validation_2025 | Seasonal Naive |            900 |           14.515 |            21.362 | False                    |
|                2 | validation_2025 | Random Forest  |            900 |           11.85  |            18.228 | True                     |
|                2 | test_2026       | Seasonal Naive |            630 |           14.922 |            19.495 | False                    |
|                2 | test_2026       | Random Forest  |            630 |           10.328 |            14.215 | True                     |
|                3 | validation_2025 | Seasonal Naive |            810 |           15.026 |            22.064 | False                    |
|                3 | validation_2025 | Random Forest  |            810 |           13.071 |            19.517 | True                     |
|                3 | test_2026       | Seasonal Naive |            540 |           14.88  |            19.613 | False                    |
|                3 | test_2026       | Random Forest  |            540 |           11.408 |            15.306 | True                     |

## Important interpretation
- MAE and RMSE are measured against held-out historical regional averages.
- A smaller error indicates better performance; seasonal naive is a valid baseline.
- Model selection uses the validation period, avoiding choosing a model based on test results.
- These results do NOT guarantee future accuracy, especially during abrupt market shocks.
- Predictions for October–December 2026 use September 2026 as their latest observed origin.
- If the current month falls outside the displayed forecasts, the app must state that forecasts are unavailable.
- Budget calculations should multiply the selected forecast price by quantity (or divide allocated budget by price).
