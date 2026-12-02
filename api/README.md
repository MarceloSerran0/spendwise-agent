# spendwise-mcp

A small [Model Context Protocol](https://modelcontextprotocol.io) server that gives the SpendWise Copilot Studio agent two tools:

| Tool | What it does |
| --- | --- |
| `convert_currency` | Converts an invoice amount to USD using European Central Bank reference rates (Frankfurter API). Falls back to fixed reference rates if the API is down, and says so in the result. |
| `check_vendor_risk` | Finds a vendor by an **imperfect** name, as read by AI from an invoice, and reports whether it is blocked or risky. |

## Why fuzzy vendor matching?

AI invoice extraction never returns the exact name stored in the vendor master data:

| Read from the invoice | Vendor in master data | Match score |
| --- | --- | --- |
| Bella Cucina Ristorante | Bella Cucina Restaurant | 0.79 |
| SHADOW SUPPLIES LTD | Shadow Supplies Ltd | 1.00 |
| OfficeHub Supplies Ltda. | OfficeHub Supplies | 1.00 |
| QuickCash | QuickCash Traders | 0.85 |

Names are normalized (case, accents, punctuation, legal suffixes such as Ltd, Ltda, Inc, S.A.) and scored with a blend of character similarity and word overlap. Matches under 0.75 are rejected, so an unknown vendor is flagged for manual review instead of being matched to the wrong one. Only the Python standard library is used for matching.

## Run locally

```bash
cd api
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m spendwise_mcp.server        # listens on http://127.0.0.1:8000/mcp
```

## Expose it to Copilot Studio

Copilot Studio needs a public HTTPS URL. For development, use a Microsoft dev tunnel:

```bash
devtunnel user login
devtunnel host -p 8000 --allow-anonymous
```

Then restart the server allowing the tunnel host (DNS-rebinding protection rejects unknown hosts):

```bash
# Windows PowerShell
$env:SPENDWISE_ALLOWED_HOSTS = "abc123-8000.brs.devtunnels.ms"
python -m spendwise_mcp.server
```

In Copilot Studio: **Tools → Add a tool → Model Context Protocol**, server URL `https://<your-tunnel-host>/mcp`.

## Design decisions

- **Stateless streamable HTTP with JSON responses**: each tool call is independent, which suits an agent calling tools from a flow.
- **DNS-rebinding protection stays on**: only localhost and explicitly allowed hosts are accepted.
- **No silent guesses**: the currency result always includes the rate, its date and its source; the vendor check returns the match score and says when no match was found.

## Roadmap

- Read vendors from Dataverse instead of a JSON file
- Host on Azure Functions or Azure Container Apps with authentication
