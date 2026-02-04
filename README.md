# Azure AI Foundry Agent with MCP Integration

Deploy an Azure AI Foundry classic agent that connects to a Snowflake MCP server using native `McpTool` support.

## Prerequisites

* Python 3.9 or higher
* [UV package manager](https://docs.astral.sh/uv/)
* Azure CLI installed and authenticated
* Azure subscription with an AI Foundry project
* Deployed model in Azure AI Foundry (e.g., gpt-4o)
* Running Snowflake MCP server with HTTP endpoint

## Quick Start

### 1. Clone and Setup

```bash
cd foundry-agent-spike
uv sync
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your values
```

Required environment variables:

| Variable | Description |
|----------|-------------|
| `PROJECT_ENDPOINT` | Azure AI Foundry project endpoint URL |
| `MODEL_DEPLOYMENT_NAME` | Deployed model name (e.g., gpt-4o) |
| `MCP_SERVER_URL` | Your Snowflake MCP server HTTP endpoint |
| `MCP_SERVER_LABEL` | Label to identify the MCP server |

### 3. Azure Authentication

```bash
az login
az account set --subscription "<your-subscription-id>"
```

### 4. Run the Agent

```bash
uv run python src/agent.py
```

## Finding Your Project Endpoint

1. Go to [ai.azure.com](https://ai.azure.com)
2. Select your project
3. Navigate to Project > Overview
4. Copy the "Project endpoint" URL

Or use Azure CLI:

```bash
az cognitiveservices account list \
  --query "[?kind=='AIServices'].{Name:name, Endpoint:properties.endpoint}" \
  -o table
```

## Customization

### Custom User Queries

Modify the `main()` function in `src/agent.py` to change the default query:

```python
user_query = "Show me the top invoices for this month"
```

### MCP Authentication

If your MCP server requires authentication, uncomment and configure the headers in `create_mcp_agent()`:

```python
mcp_tool = McpTool(
    server_label=MCP_SERVER_LABEL,
    server_url=MCP_SERVER_URL,
    headers={"Authorization": f"Bearer {os.environ.get('MCP_AUTH_TOKEN', '')}"}
)
```

### Interactive Mode

For interactive conversations, wrap the query loop:

```python
while True:
    user_query = input("\nYou: ")
    if user_query.lower() in ["exit", "quit"]:
        break
    response = run_agent_with_approval(client, agent, mcp_tool, user_query)
    print(f"\nAssistant: {response}")
```

## Troubleshooting

### Model deployment not found

Verify your `MODEL_DEPLOYMENT_NAME` matches the deployment in Azure AI Foundry portal.

### MCP server connection failed

* Verify `MCP_SERVER_URL` is accessible from Azure (not localhost)
* Check firewall rules allow outbound connections
* Test with: `curl $MCP_SERVER_URL`

### Authentication error

* Run `az login` to refresh credentials
* Ensure you have "Azure AI User" role on the project
* Verify `PROJECT_ENDPOINT` format is correct

### Tool approval timeout

The agent requires explicit tool approval. The code auto-approves all MCP tool calls. For manual approval, modify the approval logic in `run_agent_with_approval()`.

## Architecture

```text
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Your Code     │────▶│  Azure AI        │────▶│  Snowflake MCP  │
│   (agent.py)    │     │  Foundry Agent   │     │  Server         │
└─────────────────┘     └──────────────────┘     └─────────────────┘
        │                        │                        │
        ▼                        ▼                        ▼
   AIProjectClient          McpTool              Tool Discovery
   DefaultAzureCredential   Tool Approval        Tool Execution
```

## License

MIT
