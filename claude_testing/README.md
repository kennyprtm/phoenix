# BigQuery × Claude MCP — Setup Guide

Query your BigQuery data in plain English, directly inside Claude's chat interface.
No custom frontend needed.

---

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10+ | `python --version` to check |
| Claude desktop app | Download from claude.ai |
| GCP service account | With `bigquery.dataViewer` role (read-only) |
| Claude Pro (personal) | Required for MCP in the desktop app |

---

## Step 1 — Install dependencies

```bash
pip install mcp google-cloud-bigquery
```

---

## Step 2 — Set your placeholders in `server.py`

Open `server.py` and fill in the three config lines at the top:

```python
GCP_PROJECT_ID           = "YOUR_GCP_PROJECT_ID"    # e.g. "my-analytics-project"
BQ_DATASET               = "YOUR_DATASET_NAME"       # e.g. "reporting"
SERVICE_ACCOUNT_KEY_PATH = "service_account.json"    # path to your SA JSON key
```

Put your service account JSON key file in the same folder as `server.py`,
or set `SERVICE_ACCOUNT_KEY_PATH` to an absolute path.

---

## Step 3 — Create a GCP service account (if you don't have one)

1. Go to GCP Console → IAM & Admin → Service Accounts
2. Create a new service account, e.g. `claude-bq-reader`
3. Grant the role: **BigQuery Data Viewer** (`bigquery.dataViewer`)
   - This is read-only. Claude cannot modify any data.
4. Create a JSON key → download it → save as `service_account.json`

---

## Step 4 — Register the MCP server in Claude desktop

Open your Claude desktop config file:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

Add (or merge) the content from `claude_desktop_config.json` in this folder.
Replace the path with the **absolute path** to your `server.py`:

```json
{
  "mcpServers": {
    "bigquery-analyst": {
      "command": "python",
      "args": ["/absolute/path/to/bq_mcp/server.py"],
      "env": {}
    }
  }
}
```

Save the file and **restart Claude desktop**.

---

## Step 5 — Add the system prompt

In Claude desktop:

1. Open **Settings → Custom Instructions** (or create a new Project)
2. Paste the contents of `system_prompt.md` into the system prompt field
3. Edit the **Business definitions** section to match your actual metrics

---

## Step 6 — Test it

Start a new Claude conversation and try:

> "What tables do you have access to?"

Claude should call `list_tables` and respond with your BQ tables.

Then try a real question:

> "How many orders were placed last week, broken down by product category?"

---

## Troubleshooting

**Claude doesn't show the MCP tools**
- Make sure the desktop app was fully restarted after editing the config.
- Check the path in the config is absolute and correct.
- Run `python server.py` manually in a terminal — if it errors, fix that first.

**Authentication error from BigQuery**
- Verify the service account JSON key path is correct.
- Check the service account has `bigquery.dataViewer` on the project or dataset.

**Query blocked by validator**
- Claude tried to run a non-SELECT statement. This is the safety guard working.
  If it's a false positive, check the SQL in the Claude response and report it.

**Results capped at 500 rows**
- Increase `MAX_ROWS` in `server.py` if needed, or ask Claude to add filters.

---

## File structure

```
bq_mcp/
├── server.py                 ← MCP server (edit placeholders here)
├── service_account.json      ← Your GCP key (DO NOT commit to git)
├── system_prompt.md          ← Paste into Claude custom instructions
├── claude_desktop_config.json ← Snippet to add to Claude desktop config
└── README.md                 ← This file
```

---

## Security notes

- The service account has **read-only** access — Claude cannot modify data.
- The SQL validator blocks all non-SELECT statements as a second layer.
- A byte-billed cap (default 1 GB) prevents runaway expensive scans.
- **Never commit `service_account.json` to git.** Add it to `.gitignore`.
- This setup runs locally on your machine — no data leaves your network
  except what Claude sends back to Anthropic as part of the conversation.
