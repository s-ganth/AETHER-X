MIN_INCREASE_USD = 0.01
SPIKE_MULTIPLIER = 3
WINDOW_DAYS = 7
MIN_HISTORY_DAYS = 3


def find_anomalies(daily: list[dict]) -> list[dict]:
    """Flag days that cost far more than the previous days' average."""
    anomalies = []

    for index in range(MIN_HISTORY_DAYS, len(daily)):
        history = daily[max(0, index - WINDOW_DAYS):index]
        average = sum(day["amount"] for day in history) / len(history)
        amount = daily[index]["amount"]

        if (
            amount - average >= MIN_INCREASE_USD
            and amount > average * SPIKE_MULTIPLIER
        ):
            anomalies.append({
                "date": daily[index]["date"],
                "amount": amount,
                "previous_average": round(average, 6),
            })

    return anomalies
