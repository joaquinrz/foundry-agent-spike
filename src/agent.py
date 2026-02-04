"""
Azure AI Foundry Agent with Native MCP Tool Integration.

This agent connects to a Snowflake MCP server using the native McpTool
class from the Azure AI Agents SDK beta.
"""

import os
import sys
import time
from typing import Any

from azure.ai.agents.models import (
    ListSortOrder,
    McpTool,
    RequiredMcpToolCall,
    SubmitToolApprovalAction,
    ToolApproval,
)
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration from environment
PROJECT_ENDPOINT = os.environ["PROJECT_ENDPOINT"]
MODEL_DEPLOYMENT_NAME = os.environ["MODEL_DEPLOYMENT_NAME"]
MCP_SERVER_URL = os.environ["MCP_SERVER_URL"]
MCP_SERVER_LABEL = os.environ.get("MCP_SERVER_LABEL", "snowflake_mcp")


def create_mcp_tool() -> McpTool:
    """Create and configure the MCP tool instance.

    Returns:
        Configured McpTool instance for Snowflake MCP server.
    """
    mcp_tool = McpTool(
        server_label=MCP_SERVER_LABEL,
        server_url=MCP_SERVER_URL,
        allowed_tools=[],  # Empty list allows all tools
    )

    # Add authentication header if MCP_TOKEN is provided
    mcp_token = os.environ.get("MCP_TOKEN")
    if mcp_token:
        mcp_tool.update_headers("Authorization", f"Bearer {mcp_token}")

    return mcp_tool


def create_agent() -> tuple[AIProjectClient, Any, McpTool]:
    """Create an agent with native MCP tool support.

    Returns:
        Tuple of (client, agent, mcp_tool) for managing the agent lifecycle.
    """
    client = AIProjectClient(
        endpoint=PROJECT_ENDPOINT,
        credential=DefaultAzureCredential(),
    )

    mcp_tool = create_mcp_tool()

    agent = client.agents.create_agent(
        model=MODEL_DEPLOYMENT_NAME,
        name="Snowflake Data Agent",
        instructions=f"""You are a helpful data assistant connected to a Snowflake MCP server ({MCP_SERVER_LABEL}).

Your capabilities:
- Access to all tools provided by the Snowflake MCP server
- Query databases, list tables, and retrieve data

When responding:
- Explain what operations you're performing
- Present results clearly with proper formatting
- If a tool call fails, explain the error and suggest alternatives""",
        tools=mcp_tool.definitions,
    )

    print(f"Created agent: {agent.id}")
    return client, agent, mcp_tool


def run_agent(
    client: AIProjectClient, agent: Any, mcp_tool: McpTool, user_message: str
) -> str | None:
    """Run the agent with user message and handle MCP tool approvals.

    Args:
        client: The AI project client.
        agent: The created agent instance.
        mcp_tool: The configured MCP tool instance.
        user_message: The user's input message.

    Returns:
        The assistant's response text, or None if no response.
    """
    agents = client.agents

    thread = agents.threads.create()
    print(f"Created thread: {thread.id}")

    agents.messages.create(
        thread_id=thread.id,
        role="user",
        content=user_message,
    )

    # Create run with MCP tool resources
    run = agents.runs.create(
        thread_id=thread.id,
        agent_id=agent.id,
        tool_resources=mcp_tool.resources,
    )

    # Poll and handle tool approvals
    while run.status in ["queued", "in_progress", "requires_action"]:
        time.sleep(1)
        run = agents.runs.get(thread_id=thread.id, run_id=run.id)

        if run.status == "requires_action" and isinstance(
            run.required_action, SubmitToolApprovalAction
        ):
            tool_calls = run.required_action.submit_tool_approval.tool_calls

            if not tool_calls:
                agents.runs.cancel(thread_id=thread.id, run_id=run.id)
                break

            # Auto-approve MCP tool calls
            tool_approvals = []
            for tool_call in tool_calls:
                if isinstance(tool_call, RequiredMcpToolCall):
                    print(f"Approving MCP tool call: {tool_call.mcp.name}")
                    tool_approvals.append(
                        ToolApproval(
                            tool_call_id=tool_call.id,
                            approve=True,
                            headers=mcp_tool.headers,
                        )
                    )

            if tool_approvals:
                agents.runs.submit_tool_outputs(
                    thread_id=thread.id,
                    run_id=run.id,
                    tool_approvals=tool_approvals,
                )

    print(f"Run completed with status: {run.status}")

    # Get the assistant's response
    messages = agents.messages.list(
        thread_id=thread.id,
        order=ListSortOrder.ASCENDING,
    )

    for msg in messages:
        if msg.role == "assistant":
            for content in msg.content:
                if hasattr(content, "text"):
                    return content.text.value

    return None


def main() -> int:
    """Run the agent with a sample query."""
    client, agent, mcp_tool = create_agent()

    try:
        user_query = "What tools are available on the MCP server?"
        print(f"\nUser: {user_query}")

        response = run_agent(client, agent, mcp_tool, user_query)
        print(f"\nAssistant: {response}")

    finally:
        client.agents.delete_agent(agent.id)
        print(f"\nDeleted agent: {agent.id}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
