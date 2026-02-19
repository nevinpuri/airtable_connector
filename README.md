# Airtable MCP Connector

An MCP (Model Context Protocol) server that lets Claude read, search, aggregate, and modify data in your Airtable bases — using natural language.

Instead of writing API calls or formulas, you just ask Claude things like:
- "What's our total pipeline worth?"
- "Break down revenue by sales rep"
- "Show me all deals over $100K"
- "Add a new deal for Demo Corp"

Claude talks to Airtable through this connector and gives you the answer.

## What it can do

| Capability | Example |
|---|---|
| **List tables** | "What data do we have?" |
| **Pull records** | "Show me all our deals" |
| **Look up a record** | "Pull up the GlobalBank deal" |
| **Search with filters** | "Which deals have we won?" / "Deals over $100K" |
| **Aggregate data** | "What's the total pipeline value?" |
| **Group-by breakdowns** | "Average deal size per sales rep" / "Pipeline by stage" |
| **Create records** | "Add a new deal: Acme, $50K, Proposal stage" |
| **Update records** | "Move that deal to Negotiation" |
| **Delete records** | "Remove that deal" |

## Mock mode

Works out of the box with **no Airtable account needed**. Mock mode includes sample data:

- **Sales Deals** (12 records) — deal names, dollar amounts, pipeline stages, sales reps, close dates, product tiers
- **Contacts** (10 records) — names, emails, companies, titles, statuses

This lets you try everything and see realistic results before connecting real data.

Mock mode activates automatically when no Airtable credentials are configured.

## Setup

### 1. Install dependencies

```bash
cd airtable_connector
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. Add to Claude Code

Run the install script:

```bash
./install.sh
```

Or manually:

```bash
claude mcp add --transport stdio \
  airtable-connector -- \
  /path/to/airtable_connector/.venv/bin/python \
  /path/to/airtable_connector/server.py
```

Then open Claude Code and verify with `/mcp` — you should see `airtable-connector` listed.

### 3. Add to Claude Desktop (optional)

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "airtable-connector": {
      "command": "/path/to/airtable_connector/.venv/bin/python",
      "args": ["/path/to/airtable_connector/server.py"]
    }
  }
}
```

Restart Claude Desktop fully (Cmd+Q, reopen).

## Connecting to real Airtable

1. Create a Personal Access Token at [airtable.com/create/tokens](https://airtable.com/create/tokens) with `data.records:read` and `data.records:write` scopes
2. Find your Base ID from the Airtable URL (starts with `app`)
3. Add with credentials:

```bash
claude mcp add --transport stdio \
  --env AIRTABLE_PAT=pat_your_token_here \
  --env AIRTABLE_BASE_ID=appYourBaseId \
  airtable-connector -- \
  /path/to/airtable_connector/.venv/bin/python \
  /path/to/airtable_connector/server.py
```

## Project structure

```
server.py            — MCP server and tool definitions
airtable_client.py   — Airtable client (real + mock mode)
mock_data.py         — Sample datasets
pyproject.toml       — Dependencies
install.sh           — Quick install script for Claude Code
demo_prompt.md       — Demo prompt to test all features
```
