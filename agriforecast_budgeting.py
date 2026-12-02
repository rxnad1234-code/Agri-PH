"""AgriForecast PH - Phase 4: budgeting functions.

estimate_cost() totals the cost of chosen quantities.
plan_budget() works out how many kg a budget can buy.
Both use the forecasts from Phase 3. Run this file for a command-line version.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, InvalidOperation
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
FORECAST_CSV = ROOT / "agriforecast_phase3_outputs" / "future_price_forecasts.csv"
CENT = Decimal("0.01")
DEFAULT_INCREMENT = Decimal("0.25")  # kg


def as_decimal(value, label: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError(f"{label} must be a valid number") from exc
    if not result.is_finite() or result < 0:
        raise ValueError(f"{label} must be a non-negative finite number")
    return result


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def load_forecasts(path: Path = FORECAST_CSV) -> pd.DataFrame:
    if not Path(path).is_file():
        raise FileNotFoundError(
            f"Missing forecasts: {path}\nRun python agriforecast_forecasting.py first."
        )
    df = pd.read_csv(path, dtype={"region": "string", "vegetable": "string"})
    mandatory = {"region", "vegetable", "target_date", "forecast_price_php_per_kg"}
    if mandatory - set(df.columns):
        raise ValueError(f"Forecast CSV is missing columns: {sorted(mandatory - set(df.columns))}")
    if df[list(mandatory)].isna().any().any():
        raise ValueError("Forecast CSV contains missing required fields")
    df["target_date"] = pd.to_datetime(df["target_date"], errors="raise").dt.strftime("%Y-%m")
    df["forecast_price_php_per_kg"] = pd.to_numeric(df["forecast_price_php_per_kg"], errors="raise")
    if not df["forecast_price_php_per_kg"].map(lambda x: pd.notna(x) and 0 < x < float("inf")).all():
        raise ValueError("Every forecast price must be finite and greater than zero")
    if df.duplicated(["region", "vegetable", "target_date"]).any():
        raise ValueError("Duplicate region/vegetable/forecast-month combinations")
    return df


def get_prices(df: pd.DataFrame, region: str, month: str) -> dict[str, Decimal]:
    """Prices for one region and month (YYYY-MM), unrounded."""
    if not isinstance(month, str) or len(month) != 7:
        raise ValueError("Month must be in YYYY-MM format")
    subset = df.loc[(df.region == region) & (df.target_date == month)]
    if subset.empty:
        raise ValueError("No forecast available for that region and month. Choose a listed month.")
    return {row.vegetable: Decimal(str(row.forecast_price_php_per_kg))
            for row in subset.itertuples(index=False)}


def estimate_cost(prices: dict[str, Decimal], quantities_kg: dict[str, object]) -> dict:
    """Cost of the chosen quantities. The total is rounded once at the end."""
    if not quantities_kg:
        raise ValueError("Select at least one vegetable")
    rows = []
    total = Decimal("0")
    for vegetable, raw_quantity in quantities_kg.items():
        if vegetable not in prices:
            raise ValueError(f"No forecast for selected vegetable: {vegetable}")
        quantity = as_decimal(raw_quantity, f"Quantity for {vegetable}")
        price = prices[vegetable]
        exact_cost = quantity * price
        total += exact_cost
        rows.append({"vegetable": vegetable, "price_php_per_kg": money(price),
                     "quantity_kg": quantity, "estimated_cost_php": money(exact_cost)})
    return {"items": rows, "estimated_total_php": money(total)}


def plan_budget(prices: dict[str, Decimal], budget_php: object,
                vegetables: list[str], weights: dict[str, object] | None = None,
                quantity_increment_kg: object = "0.25") -> dict:
    """How many kg of each chosen vegetable the budget can buy.

    No weights means an equal split. Quantities are rounded down to the
    increment so the budget is never exceeded.
    """
    budget = as_decimal(budget_php, "Budget")
    increment = as_decimal(quantity_increment_kg, "Quantity increment")
    if increment <= 0:
        raise ValueError("Quantity increment must be greater than zero")
    if not vegetables or len(set(vegetables)) != len(vegetables):
        raise ValueError("Choose at least one unique vegetable")
    for veg in vegetables:
        if veg not in prices:
            raise ValueError(f"No forecast for selected vegetable: {veg}")
    if weights is None:
        shares = {veg: Decimal("1") for veg in vegetables}
    else:
        if set(weights) != set(vegetables):
            raise ValueError("Allocation weights must match selected vegetables")
        shares = {veg: as_decimal(weights[veg], f"Allocation for {veg}") for veg in vegetables}
    share_total = sum(shares.values(), Decimal("0"))
    if share_total == 0:
        raise ValueError("At least one allocation weight must be greater than zero")

    rows = []
    exact_total = Decimal("0")
    for veg in vegetables:
        allocation = budget * shares[veg] / share_total
        price = prices[veg]
        # round down to a whole number of 0.25 kg units
        units = (allocation / price / increment).to_integral_value(rounding=ROUND_DOWN)
        quantity = units * increment
        cost = quantity * price
        exact_total += cost
        rows.append({"vegetable": veg, "price_php_per_kg": money(price),
                     "allocated_budget_php": money(allocation), "affordable_quantity_kg": quantity,
                     "estimated_cost_php": money(cost)})

    spent = money(exact_total)
    available = money(budget)
    if spent > available:
        spent = exact_total.quantize(CENT, rounding=ROUND_DOWN)
    remainder = money(budget - exact_total)
    if remainder < 0:
        raise AssertionError("Internal error: calculation exceeded budget")
    return {"items": rows, "budget_php": available,
            "estimated_total_php": spent, "estimated_remaining_php": remainder,
            "quantity_increment_kg": increment}


def select_option(title: str, choices: list[str]) -> str:
    print(f"\n{title}")
    for i, value in enumerate(choices, 1):
        print(f"  {i}. {value}")
    while True:
        choice = input(f"Choose 1–{len(choices)}: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(choices):
            return choices[int(choice) - 1]
        print("Enter a number from the list.")


def read_number(prompt: str, *, positive: bool = False) -> Decimal:
    while True:
        try:
            value = as_decimal(input(prompt).strip(), prompt)
            if positive and value <= 0:
                raise ValueError("Enter a number greater than zero")
            return value
        except ValueError as exc:
            print(f"Invalid input: {exc}")


def print_results(rows: list[dict]) -> None:
    for item in rows:
        qty = item.get("quantity_kg", item.get("affordable_quantity_kg"))
        print(f"  {item['vegetable']}: {qty} kg × PHP {item['price_php_per_kg']}/kg"
              f" = PHP {item['estimated_cost_php']}")


def main() -> None:
    forecasts = load_forecasts()
    regions = sorted(forecasts.region.unique().tolist())
    region = select_option("Select your region:", regions)
    months = sorted(forecasts.loc[forecasts.region == region, "target_date"].unique().tolist())
    month = select_option("Select a forecast month:", months)
    prices = get_prices(forecasts, region, month)
    print(f"\nForecast prices for {region}, {month} (PHP per kg):")
    for veg, price in sorted(prices.items()):
        print(f"  {veg}: PHP {money(price)}")
    mode = select_option("Choose a budgeting tool:", ["Cost Estimator", "Budget-Based Planner"])
    vegs = sorted(prices)
    chosen = []
    print("\nChoose vegetables (type a number, one at a time; press Enter when done):")
    for i, veg in enumerate(vegs, 1):
        print(f"  {i}. {veg}")
    while True:
        answer = input("Vegetable number (or Enter to finish): ").strip()
        if not answer and chosen:
            break
        if answer.isdigit() and 1 <= int(answer) <= len(vegs):
            veg = vegs[int(answer) - 1]
            if veg not in chosen:
                chosen.append(veg)
            else:
                print("Already selected.")
        else:
            print("Select at least one vegetable using a listed number.")
    if mode == "Cost Estimator":
        quantities = {veg: read_number(f"Quantity of {veg} (kg): ") for veg in chosen}
        result = estimate_cost(prices, quantities)
        print("\nCOST ESTIMATE")
        print_results(result["items"])
        print(f"Estimated total: PHP {result['estimated_total_php']}")
    else:
        budget = read_number("Available budget (PHP): ")
        equal = select_option("Budget allocation:", ["Equal split", "Custom proportional weights"])
        weights = None
        if equal == "Custom proportional weights":
            print("Enter proportions (e.g., 60 and 40; they need not add to 100).")
            weights = {veg: read_number(f"Allocation weight for {veg}: ") for veg in chosen}
        result = plan_budget(prices, budget, chosen, weights)
        print("\nBUDGET-BASED PLAN (rounded down to 0.25 kg increments)")
        print_results(result["items"])
        print(f"Estimated total: PHP {result['estimated_total_php']}")
        print(f"Unallocated/remaining budget: PHP {result['estimated_remaining_php']}")
    print("\nNOTE: These are regional average price FORECASTS, not live market prices.")
    print("The calculations are immediate; actual prices and purchasing quantities can differ.")


if __name__ == "__main__":
    main()
