import httpx
import pytest
import respx

from spendwise_mcp.currency import API_URL, CurrencyError, convert_to_usd


@pytest.mark.asyncio
async def test_usd_is_returned_without_calling_the_api():
    result = await convert_to_usd(420.0, "usd")
    assert result["amount_usd"] == 420.0
    assert result["source"] == "identity"


@pytest.mark.asyncio
@respx.mock
async def test_eur_uses_the_rate_from_the_api():
    respx.get(f"{API_URL}/2026-11-05").mock(
        return_value=httpx.Response(200, json={"date": "2026-11-05", "rates": {"USD": 1.1}})
    )
    result = await convert_to_usd(85.0, "EUR", "2026-11-05")
    assert result["amount_usd"] == 93.5
    assert result["rate"] == 1.1
    assert result["rate_date"] == "2026-11-05"
    assert result["source"].startswith("frankfurter")


@pytest.mark.asyncio
@respx.mock
async def test_falls_back_to_fixed_rate_when_api_is_down():
    respx.get(f"{API_URL}/latest").mock(return_value=httpx.Response(503))
    result = await convert_to_usd(1350.0, "BRL")
    assert result["amount_usd"] == round(1350.0 * 0.19, 2)
    assert result["source"].startswith("fallback")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "amount, currency, day",
    [(10, "JPY", None), (-5, "EUR", None), (10, "EUR", "05/11/2026")],
)
async def test_invalid_input_raises(amount, currency, day):
    with pytest.raises(CurrencyError):
        await convert_to_usd(amount, currency, day)
