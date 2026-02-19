You have an MCP tool called "airtable-connector" connected. It's running in mock mode with sample sales and contacts data.

I'm demoing this to a non-technical stakeholder. Please present everything in a clean, business-friendly way:
- Never show raw JSON output — translate everything into plain English and clean tables
- Don't mention record IDs, field types, or technical details like "filterByFormula"
- Use simple headers like "Sales Pipeline by Stage" instead of "Aggregate: sum of Amount grouped by Stage"
- Use dollar formatting ($120,000 not 120000.0)
- Keep it conversational, like you're walking someone through a dashboard

Run through these scenarios one at a time:

1. "What data do we have?" — Show what tables and fields are available
2. "Show me all our deals" — List all Sales Deals in a clean table (Deal Name, Amount, Stage, Sales Rep)
3. "Pull up the GlobalBank deal" — Get a single deal's details
4. "Which deals have we won?" — Search for Closed Won deals
5. "Show me our big deals over $100K" — Search for high-value deals
6. "What's our total pipeline worth?" — Sum of all deal amounts
7. "How are our reps performing?" — Average deal size per Sales Rep
8. "Break down the pipeline by stage" — Sum of Amount by Stage
9. "Which products are most popular?" — Count of deals by Product
10. "Who are our active contacts?" — Search for Active contacts
11. "Add a new deal: Demo Corp Platform, $67K, Proposal stage, Alice Chen" — Create it
12. "Actually move that deal to Negotiation" — Update the stage
13. "Never mind, remove that deal" — Delete it
14. "Confirm it's gone" — List deals again, note the count is back to normal

After all steps, give a short summary of what this connector can do, written for someone non-technical.
