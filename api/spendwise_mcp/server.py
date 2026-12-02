"""SpendWise MCP server.

Exposes two tools for the Copilot Studio policy agent:
- convert_currency: converts an invoice amount to USD
- check_vendor_risk: finds a vendor by (imperfect) name and reports its risk

Run locally:
    python -m spendwise_mcp.server

Environment variables:
    SPENDWISE_PORT            port to listen on (default 8000)
    SPENDWISE_ALLOWED_HOSTS   extra Host headers to accept, comma separated,
                              e.g. "abc123-8000.brs.devtunnels.ms"
"""

from __future__ import annotations

import os

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from . import currency, vendors

mcp = MCPServer(
    name="spendwise-mcp",
    version="0.1.0",
    instructions=(
        "Tools for validating employee expenses: convert invoice amounts to USD "
        "and check whether a vendor is approved, blocked or risky."
    ),
)


@mcp.tool()
async def convert_currency(amount: float, from_currency: str, date: str = "") -> dict:
    """Convert an invoice amount to US dollars.

    Args:
        amount: The amount in the original currency, for example 85.0.
        from_currency: ISO currency code: USD, EUR, GBP or BRL.
        date: Invoice date in YYYY-MM-DD format. Leave empty to use the latest rate.

    Returns the amount in USD, the rate used, its date and the rate source.
    """
    return await currency.convert_to_usd(amount, from_currency, date or None)


@mcp.tool()
def check_vendor_risk(vendor_name: str) -> dict:
    """Check if a vendor is approved, blocked or risky.

    The name can be imperfect (as read by AI from an invoice); the tool finds the
    closest vendor in the approved vendor list.

    Args:
        vendor_name: Vendor name as it appears on the invoice.

    Returns whether a match was found, the matched vendor, its risk level,
    whether it is blocked, and a short reason.
    """
    return vendors.check_vendor_risk(vendor_name)


def build_app():
    """Build the ASGI app with DNS-rebinding protection on.

    Only localhost and the hosts listed in SPENDWISE_ALLOWED_HOSTS are accepted,
    so the server is not exposed to arbitrary Host headers.
    """
    extra_hosts = [h.strip() for h in os.getenv("SPENDWISE_ALLOWED_HOSTS", "").split(",") if h.strip()]
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["localhost:*", "127.0.0.1:*", *extra_hosts],
        allowed_origins=["http://localhost:*", "http://127.0.0.1:*", *[f"https://{h}" for h in extra_hosts]],
    )
    return mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=security)


def main() -> None:
    port = int(os.getenv("SPENDWISE_PORT", "8000"))
    uvicorn.run(build_app(), host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
