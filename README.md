# No Screens Travel

Plan a Mumbai-Goa group trip by talking to an AI agent. An MCP server handles search, booking, changes, cancellations, budget and cost split.

**Prototype:** sample data only. No real bookings or payments.

## Run
1. `pip install -r requirements.txt` (Python 3.10+)
2. Add to your Claude Desktop config, with your own path:

```json
{"mcpServers": {"travel": {"command": "python", "args": ["/full/path/travel_mcp.py"]}}}
```

3. Restart Claude Desktop and say: "Plan a Goa trip for Asha, Ravi and Meera, 8 to 11 January 2027, budget 60,000 rupees."

## Tools
`create_trip`, `search`, `book`, `change`, `cancel`, `summary`

## Next
Real travel APIs, server-enforced approval, payments, email, login.
