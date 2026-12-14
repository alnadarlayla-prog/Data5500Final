"""crypto-currency trading simulation!

trading simulations run on bitcoin, ethereum, litecoin, ripple, bitcoin-cash,
and dogecoin, all from coingecko. utilizes simple moving avg. & mean reversion, 
then saves results to results.json. this project applies the approach from the 
stock trading project to crypto. 

Run with:  python final_project/final_project.py
"""
import csv
import json
import os
import time
from datetime import datetime, timezone

import requests

COINS = ["bitcoin", "ethereum", "litecoin", "ripple", "bitcoin-cash", "dogecoin"]
FOLDER = os.path.dirname(os.path.abspath(__file__))  # the final_project folder
WINDOW = 5           # days used for the average
STARTING_BALANCE = 1000.0
SECONDS_BETWEEN = 15  # keeps us under 5 calls per minute


def download_prices(coin):
    """Return {date: price} for the past year, or {} if the download fails."""
    url = "https://api.coingecko.com/api/v3/coins/" + coin + "/market_chart"
    params = {"vs_currency": "usd", "days": 365, "interval": "daily"}
    for attempt in range(4):
        try:
            request = requests.get(url, params=params, timeout=30)
            if request.status_code == 200:
                prices = {}
                for milliseconds, price in json.loads(request.text)["prices"]:
                    day = datetime.fromtimestamp(milliseconds / 1000, timezone.utc)
                    # today's newest price replaces the earlier one
                    prices[day.strftime("%Y-%m-%d")] = price
                return prices
            print("  CoinGecko returned status", request.status_code)
        except (requests.RequestException, ValueError, KeyError) as error:
            print("  Download problem:", error)
        if attempt < 3:
            print("  Waiting 60 seconds, then trying again...")
            time.sleep(60)
    return {}


def update_csv(coin, new_prices):
    """Merge new prices into the coin's CSV file and return all saved prices."""
    path = os.path.join(FOLDER, coin + ".csv")
    prices = {}
    if os.path.exists(path):
        with open(path, newline="") as file:
            for row in csv.DictReader(file):
                prices[row["date"]] = float(row["price"])
    prices.update(new_prices)
    if prices:
        with open(path, "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["date", "price"])
            for date in sorted(prices):
                writer.writerow([date, prices[date]])
    return dict(sorted(prices.items()))


def moving_average(price, average):
    """Trend following: buy above the average, sell below it."""
    if price > average:
        return "buy"
    if price < average:
        return "sell"
    return None


def mean_reversion(price, average):
    """Buy 2% below the average, sell 2% above it."""
    if price < average * 0.98:
        return "buy"
    if price > average * 1.02:
        return "sell"
    return None


STRATEGIES = {"simple_moving_average": moving_average, "mean_reversion": mean_reversion}


def simulate(dates, prices, strategy):
    """Trade through the price history, starting with STARTING_BALANCE."""
    cash = STARTING_BALANCE
    coins_held = 0.0
    num_trades = 0
    signal_today = None

    for i in range(WINDOW, len(prices)):
        price = prices[i]
        average = sum(prices[i - WINDOW:i]) / WINDOW  # previous days only
        signal = strategy(price, average)
        action = None

        if signal == "buy" and coins_held == 0:
            coins_held = cash / price
            cash = 0.0
            action = "buy"
        elif signal == "sell" and coins_held > 0:
            cash = coins_held * price
            coins_held = 0.0
            action = "sell"

        if action:
            num_trades += 1
            if i == len(prices) - 1:
                signal_today = action

    # coins not sold yet are counted at the last price
    final_value = cash + coins_held * prices[-1]
    profit = final_value - STARTING_BALANCE

    result = {
        "starting_balance": STARTING_BALANCE,
        "final_value": round(final_value, 2),
        "profit": round(profit, 2),
        "return_pct": round(profit / STARTING_BALANCE * 100, 2),
        "num_trades": num_trades,
    }
    return result, signal_today


def main():
    results = {}
    summary = []
    messages = []

    for number, coin in enumerate(COINS):
        if number > 0:
            time.sleep(SECONDS_BETWEEN)
        print("Getting data for", coin)
        new_prices = download_prices(coin)
        saved = update_csv(coin, new_prices)
        if not new_prices:
            print("  WARNING: no new data for", coin)
        if len(saved) <= WINDOW:
            print("  Not enough data to analyze", coin)
            continue

        dates = list(saved.keys())
        prices = list(saved.values())
        results[coin] = {}

        for name, strategy in STRATEGIES.items():
            result, signal_today = simulate(dates, prices, strategy)
            results[coin][name] = result
            summary.append({"coin": coin, "strategy": name, "profit": result["profit"]})
            # only give advice when the data is fresh
            if signal_today and new_prices:
                messages.append("You should " + signal_today
                                + " this stock today: " + coin + " (" + name + ")")

    if not summary:
        print("No data available, so results.json was not changed.")
        return

    best = max(summary, key=lambda row: row["profit"])
    results["most_profit"] = best

    with open(os.path.join(FOLDER, "results.json"), "w") as file:
        json.dump(results, file, indent=4)

    print("\n{:<14}{:<24}{:>12}".format("Coin", "Strategy", "Profit ($)"))
    for row in summary:
        print("{:<14}{:<24}{:>12.2f}".format(row["coin"], row["strategy"], row["profit"]))

    print()
    for message in messages or ["No buy or sell signals today."]:
        print(message)

    print("\nMost profit:", best["coin"], "using", best["strategy"],
          "=", best["profit"], "USD")


if __name__ == "__main__":
    main()
