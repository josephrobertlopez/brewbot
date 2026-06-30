# BrewBot — Project Context

## What this is
DrinkForge BrewBot — a Cognigy AI demo chatbot + FastAPI MCP server for the FDE interview.

## Key services
| Service | URL |
|---|---|
| FastAPI (Railway) | `https://brewbot-production.up.railway.app` |
| Webchat | `https://webchat-trial.cognigy.ai/v3/6fb0b3d266aedef92569d4459388c394c5897d6b606ecf8ed78d15e05220e630` |
| Cognigy API | `https://api-trial.cognigy.ai` |

## Cognigy flow operations

```bash
# Config (never commit — /tmp only)
cat > /tmp/cog-config.json <<EOF
{
  "baseUrl": "https://api-trial.cognigy.ai",
  "apiKey": "$(rbw get cognigy-api-key)",
  "agent": "6a3dad12d27c82ba3cca9b9e",
  "agentDir": "./cognigy/agent"
}
EOF

# Full rebuild (dry-run first)
python3 scripts/cognigy_flow.py build --config /tmp/cog-config.json --dry-run
python3 scripts/cognigy_flow.py build --config /tmp/cog-config.json

# Patch a single node
python3 scripts/cognigy_flow.py patch router --config /tmp/cog-config.json --dry-run

# Trim nodes
python3 scripts/cognigy_flow.py trim workshop workshop_http workshop_fmt --config /tmp/cog-config.json --dry-run

# Sync live → local after any manual UI changes
cognigy clone -c /tmp/cog-config.json
```

## Scripts
| Script | Role |
|---|---|
| `scripts/cognigy_api.py` | Shared Cognigy REST primitives — import from here |
| `scripts/cognigy_flow.py` | Generic PDA/CFG tree ops engine (build/trim/patch/wire/detach) |
| `scripts/cognigy_flow_spec.py` | BrewBot-specific FLOW_SPEC + JS constants |
| `scripts/cognigy_bootstrap.py` | Legacy chart.json-driven builder (reference only) |

## Deploy
```bash
railway up --service brewbot --detach   # push FastAPI to Railway
```
Push to `main` branch triggers deploy.yml (Railway + cognigy restore).
**Requires "yes i attest" + passing `act` gates before pushing.**

## Cognigy IDs
| Resource | ID |
|---|---|
| Agent | `6a3dad12d27c82ba3cca9b9e` |
| Main Flow | `6a3e8328d13ddc030fe4bbba` |
| Locale | `6a3dad12d27c82ba3cca9ba0` |

## Never commit
- `cog-config.json` (contains API key) — always write to `/tmp/`
- `.env` files
- Any file matching `*secret*`, `*token*`, `*credential*`
