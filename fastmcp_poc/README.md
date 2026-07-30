# FastMCP Foundations POC

A minimal [FastMCP](https://gofastmcp.com/) server demonstrating the two core
MCP building blocks: **tools** (functions an LLM client can call) and
**resources** (data an LLM client can read).

## What's in `server.py`

- **Tools**
  - `add(a, b)` - adds two integers.
  - `echo(text)` - returns the input text uppercased.
- **Resources**
  - `data://status` - static resource returning service metadata.
  - `greeting://{name}` - dynamic resource template returning a
    personalized greeting for whatever `name` is requested.

## Setup

```bash
cd fastmcp_poc
python -m venv venv
venv\Scripts\activate   # on Windows; use `source venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
```

## Running the server

```bash
python server.py
```

## Testing with the MCP Inspector

FastMCP ships a dev command that launches the server plus the MCP Inspector
UI in your browser, so you can call the tools and read the resources
interactively:

```bash
fastmcp dev server.py
```

## Next steps

This is a foundations-only POC. Follow-up work could wrap real project
functionality as MCP tools/resources - e.g. exposing `sql_complexity_poc`'s
analyzer as a tool, or `sales_report` data as a resource - so an MCP client
can query this project's data directly.
