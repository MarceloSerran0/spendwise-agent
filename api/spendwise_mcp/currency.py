"""Currency conversion to USD.

Uses the free Frankfurter API (European Central Bank reference rates, no API
key). If the API is unreachable, falls back to fixed reference rates and says
so in the result, so the agent never silently invents a number.
"""

from __future__ import annotations

from datetime import date

import httpx

API_URL = "https://api.frankfurter.dev/v1"
SUPPORTED = {"USD", "EUR", "GBP", "BRL"}

# Approximate reference rates (1 unit = X USD), used only as a fallback.
FALLBACK_RATES_TO_USD = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "BRL": 0.19}


class CurrencyError(ValueError):
    """Raised for invalid input (unsupported currency, negative amount...)."""


def _validate(amount: float, from_currency: str, on_date: str | None) -> tuple[str, str]:
    code = (from_currency or "").strip().upper()
    if code not in SUPPORTED:
        raise CurrencyError(f"Unsupported currency '{from_currency}'. Supported: {sorted(SUPPORTED)}")
    if amount is None or amount < 0:
        raise CurrencyError("amount must be zero or positive")
    day = on_date or "latest"
    if day != "latest":
        try:
            parsed = date.fromisoformat(day)
        except ValueError as exc:
            raise CurrencyError("date must be in YYYY-MM-DD format") from exc
        if parsed > date.today():
            day = "latest"
    return code, day


async def convert_to_usd(
    amount: float,
    from_currency: str,
    on_date: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict:
    """Convert an amount to USD using the rate of a given date (or the latest)."""
    code, day = _validate(amount, from_currency, on_date)

    if code == "USD":
        return {"amount": amount, "currency": "USD", "amount_usd": round(amount, 2),
                "rate": 1.0, "rate_date": day, "source": "identity"}

    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=10)
    try:
        response = await client.get(f"{API_URL}/{day}", params={"base": code, "symbols": "USD"})
        response.raise_for_status()
        payload = response.json()
        rate = float(payload["rates"]["USD"])
        source = "frankfurter (ECB reference rates)"
        rate_date = payload.get("date", day)
    except (httpx.HTTPError, KeyError, ValueError):
        rate = FALLBACK_RATES_TO_USD[code]
        source = "fallback (approximate fixed rate, API unavailable)"
        rate_date = day
    finally:
        if owns_client:
            await client.aclose()

    return {
        "amount": amount,
        "currency": code,
        "amount_usd": round(amount * rate, 2),
        "rate": rate,
        "rate_date": rate_date,
        "source": source,
    }
