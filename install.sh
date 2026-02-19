#!/bin/bash
# Install the Airtable MCP connector into Claude Code (mock mode)

claude mcp add --transport stdio \
  airtable-connector -- \
  /Users/nevin/Desktop/airtable_connector/.venv/bin/python \
  /Users/nevin/Desktop/airtable_connector/server.py
