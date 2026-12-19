# Claude CLI API Gateway

### Turn your authenticated Claude Code CLI into an API endpoint for AI applications, agents, and developer tools.

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Supported-2496ED.svg)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Claude CLI API Gateway** is a lightweight HTTP gateway that exposes your authenticated Claude Code CLI through familiar OpenAI-compatible and Anthropic-compatible API interfaces.

Use Claude as an inference backend for applications that already support standard AI APIs, without having to rewrite your integrations around a new client interface.

- OpenAI SDK compatible
- Anthropic Messages API compatible
- LangChain and agent framework integration
- Streaming responses (SSE)
- Function/tool-calling translation
- Structured JSON output
- Docker-based deployment
- Configurable authentication, concurrency and timeouts

**Repository:** https://github.com/sagar4ahirrao/claude-cli-api-gateway

---

## Table of Contents

- [Overview](#overview)
- [Why Claude CLI API Gateway?](#why-claude-cli-api-gateway)
- [Architecture](#architecture)
- [Features](#features)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Integration Examples](#integration-examples)
- [Configuration](#configuration)
- [Docker Deployment](#docker-deployment)
- [Model Selection](#model-selection)
- [MCP and Tool Execution](#mcp-and-tool-execution)
- [Security Considerations](#security-considerations)
- [Performance and Scalability](#performance-and-scalability)
- [Limitations](#limitations)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Most AI applications integrate with language models through standardized HTTP interfaces such as the OpenAI Chat Completions API or Anthropic Messages API.

However, Claude Code CLI provides a powerful authenticated interface that is primarily designed for command-line workflows.

This project bridges that gap.

It wraps Claude Code CLI headless execution (`claude -p`) in a FastAPI application and exposes HTTP endpoints that existing AI applications can consume.

Instead of building a separate integration for every application, you can configure your existing SDK or framework to communicate with this gateway.

### The idea

```text
Existing AI Applications
        |
        | OpenAI / Anthropic API
        |
        v
+-----------------------------+
|     Claude CLI API Gateway  |
|                             |
|  FastAPI                    |
|  Authentication             |
|  Request Translation        |
|  Response Normalization     |
|  Streaming                  |
|  Concurrency Control        |
+-----------------------------+
        |
        | Subprocess Execution
        v
+-----------------------------+
|       Claude Code CLI       |
|                             |
|  Authenticated Session      |
|  Selected Claude Model      |
|  Headless Execution         |
+-----------------------------+
        |
        v
    Claude Response
```

The gateway handles the HTTP interface and request translation. Claude Code CLI handles model execution using the configured authenticated account.

> **Important:** This project is an integration wrapper, not an independent model-hosting service. It does not provide its own Claude inference infrastructure or replace the official Anthropic API.

Use it only in accordance with the applicable Claude subscription and service terms.

---

## Why Claude CLI API Gateway?

AI applications frequently depend on standardized interfaces.

For example:

- LangChain expects compatible chat model interfaces.
- Agent frameworks need predictable model responses and tool-call structures.
- Existing applications may already be configured around the OpenAI SDK.
- Internal services often require a centralized HTTP endpoint.

This gateway makes those integrations possible without directly embedding Claude CLI execution logic into every application.

### Key benefits

| Capability | Benefit |
|---|---|
| OpenAI compatibility | Reuse existing OpenAI SDK integrations |
| Anthropic compatibility | Support applications using the Messages API |
| Headless execution | Execute requests without interactive terminal sessions |
| Structured output | Generate schema-constrained JSON responses |
| Streaming | Support incremental response delivery |
| Tool-call translation | Integrate with externally orchestrated agent tools |
| Authentication | Protect the gateway using an API key |
| Docker support | Simplify local and internal deployments |
| Concurrency control | Limit simultaneous CLI executions |

---

## Architecture

The gateway follows a simple request-processing architecture.

### Request lifecycle

1. An application sends an HTTP request using an OpenAI-compatible or Anthropic-compatible payload.
2. FastAPI receives and validates the request.
3. The gateway translates the incoming request into a Claude CLI invocation.
4. The CLI executes in headless mode using the configured authentication.
5. The gateway parses the CLI response.
6. The response is converted into the requested API format.
7. The application receives the response.

### Execution model

```bash
claude -p "<prompt>" \
  --tools "" \
  --no-session-persistence \
  --output-format json
```

The gateway uses safe headless execution defaults and processes the resulting CLI JSON envelope.

Depending on the execution path, the response can include structured output and execution metadata.

---

## Features

### 1. OpenAI-compatible API

Expose Claude through a familiar OpenAI-style interface.

```text
POST /v1/chat/completions
GET  /v1/models
```

Supports chat completion workflows, streaming, function/tool-call translation and structured response formats.

### 2. Anthropic-compatible API

Use the Anthropic Python SDK with a custom base URL.

```text
POST /v1/messages
```

### 3. Structured JSON output

Pass JSON schemas to supported execution paths to obtain structured responses.

Useful for:

- Document extraction
- Classification
- Data transformation
- Information extraction
- Automated reporting
- AI-powered business workflows

### 4. Streaming responses

Supports Server-Sent Events (SSE) for compatible streaming workflows.

### 5. Agent integration

Use the gateway as an inference backend for externally orchestrated agents.

Compatible integration patterns include:

- Planner and executor agents
- RAG pipelines
- Multi-agent workflows
- Function-calling applications
- AI automation services

### 6. Docker deployment

Run the gateway in a container and mount the required Claude authentication configuration.

---

## Getting Started

### Prerequisites

Make sure you have:

- Python 3.10+
- Node.js 18+
- Claude Code CLI
- An authenticated Claude account with applicable CLI access
- Docker (optional)

### Step 1: Install Claude Code CLI

```bash
npm install -g @anthropic-ai/claude-code
```

Verify installation:

```bash
claude --version
```

### Step 2: Authenticate

Start Claude:

```bash
claude
```

Complete the login process using:

```text
/login
```

Verify that Claude CLI works before starting the gateway.

### Step 3: Clone the repository

```bash
git clone https://github.com/sagar4ahirrao/claude-cli-api-gateway.git

cd claude-cli-api-gateway
```

### Step 4: Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### Step 5: Install dependencies

```bash
pip install -e .
```

### Step 6: Configure environment variables

Copy the example configuration:

```bash
cp .env.example .env
```

On Windows:

```powershell
Copy-Item .env.example .env
```

Configure your gateway API key:

```env
WRAPPER_API_KEY=your-secure-api-key
CLAUDE_TIMEOUT=300
MAX_CLI_CONCURRENCY=4
LOG_LEVEL=INFO
```

### Step 7: Start the gateway

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The API will be available at:

```text
http://localhost:8000
```

### Step 8: Verify the installation

```bash
curl http://localhost:8000/health
```

---

## API Reference

The gateway exposes the following endpoints.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/v1/chat/completions` | OpenAI-compatible chat completions |
| POST | `/v1/completions` | Legacy text completions |
| POST | `/v1/messages` | Anthropic Messages API |
| POST | `/v1/responses` | OpenAI Responses API subset |
| POST | `/v1/embeddings` | Deterministic utility embeddings |
| POST | `/v1/complete` | Direct completion and structured extraction |
| GET | `/v1/models` | Available model listing |
| GET | `/health` | Health check |

**Note:** Compatibility is endpoint-specific. This project does not claim complete parity with either provider's API.

---

## Integration Examples

### 1. OpenAI Python SDK

Install:

```bash
pip install openai
```

Example:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key"
)

response = client.chat.completions.create(
    model="claude-cli",
    messages=[
        {
            "role": "system",
            "content": "You are a helpful AI assistant."
        },
        {
            "role": "user",
            "content": "Explain enterprise RAG architecture."
        }
    ]
)

print(response.choices[0].message.content)
```

### 2. Anthropic Python SDK

Install:

```bash
pip install anthropic
```

Example:

```python
import anthropic

client = anthropic.Anthropic(
    base_url="http://localhost:8000",
    api_key="your-wrapper-api-key"
)

response = client.messages.create(
    model="claude-cli",
    max_tokens=1024,
    messages=[
        {
            "role": "user",
            "content": "Explain multi-agent orchestration."
        }
    ]
)

print(response.content[0].text)
```

### 3. LangChain Integration

Install:

```bash
pip install langchain-openai
```

Example:

```python
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key",
    model="claude-cli"
)

response = llm.invoke(
    "Explain the difference between RAG and fine-tuning."
)

print(response.content)
```

### 4. RAG Pipeline

The gateway can serve as the generation component in a RAG architecture.

```text
Documents
    |
    v
Document Processing
    |
    v
Chunking and Embeddings
    |
    v
Vector Database
    |
    v
Retriever
    |
    v
Prompt Construction
    |
    v
Claude CLI API Gateway
    |
    v
Generated Answer
```

Example:

```python
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

llm = ChatOpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key",
    model="claude-cli"
)

prompt = ChatPromptTemplate.from_template("""
Answer the question using only the provided context.

Context:
{context}

Question:
{question}
""")

chain = prompt | llm

response = chain.invoke({
    "context": "Refunds are allowed within 30 days.",
    "question": "Can I get a refund after 10 days?"
})

print(response.content)
```

Your vector database, embedding model and retrieval layer remain independent of the gateway.

### 5. Agent Tool Calling

The gateway supports translating compatible tool-call requests into API responses. Your application remains responsible for executing the actual tools.

```python
import json
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-wrapper-api-key"
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather information for a city",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string"}
                },
                "required": ["city"]
            }
        }
    }
]

response = client.chat.completions.create(
    model="claude-cli",
    messages=[
        {"role": "user", "content": "What's the weather in Pune?"}
    ],
    tools=tools
)

message = response.choices[0].message

if message.tool_calls:
    for tool_call in message.tool_calls:
        arguments = json.loads(tool_call.function.arguments)

        print("Tool:", tool_call.function.name)
        print("Arguments:", arguments)
```

The application must execute the requested function and return its result in a subsequent model request.

### 6. Multi-Agent Architecture

Use the gateway as a shared model backend for multiple agents.

```text
             User Request
                  |
                  v
            Planner Agent
                  |
          Task Decomposition
                  |
          +-------+-------+
          |               |
          v               v
     Research Agent   Execution Agent
          |               |
          +-------+-------+
                  |
                  v
            Review Agent
                  |
                  v
             Final Output

        All agents use the same
        Claude CLI API Gateway
```

This architecture allows different agent roles to share a common inference endpoint while keeping orchestration, state management, memory and tool execution inside your application.

---

## Docker Deployment

Docker is useful for running the gateway in a consistent environment.

### Option 1: Pull the published image

```bash
docker pull sagar4ahirrao/claude-cli-api-gateway:latest
```

Run:

```bash
docker run -d \
  --name claude-gateway \
  -p 8000:8000 \
  -e WRAPPER_API_KEY=change-me \
  -e CLAUDE_TIMEOUT=300 \
  -v ~/.claude:/home/appuser/.claude \
  -v ~/.config/claude:/home/appuser/.config/claude \
  sagar4ahirrao/claude-cli-api-gateway:latest
```

The mounted directories provide access to the host's Claude authentication configuration.

### Option 2: Docker Compose

```bash
cp .env.example .env

docker compose up -d --build
```

Check container logs:

```bash
docker compose logs -f
```

### Test the Docker deployment

```bash
curl http://localhost:8000/health
```

Test inference:

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer change-me" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "claude-cli",
    "messages": [
      {
        "role": "user",
        "content": "Hello Claude!"
      }
    ]
  }'
```

---

## Configuration

The gateway supports environment-based configuration.

| Variable | Default | Description |
|---|---|---|
| `WRAPPER_API_KEY` | Empty | API authentication key |
| `CLAUDE_BIN` | `claude` | Claude CLI executable |
| `CLAUDE_TIMEOUT` | `300` | Request timeout in seconds |
| `MAX_CLI_CONCURRENCY` | `4` | Maximum concurrent CLI executions |
| `MAX_BODY_BYTES` | `1048576` | Maximum request body size |
| `CORS_ORIGINS` | `*` | Allowed CORS origins |
| `LOG_LEVEL` | `INFO` | Application logging level |
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8000` | Server port |

Authentication supports:

```http
Authorization: Bearer your-wrapper-api-key
```

Or:

```http
x-api-key: your-wrapper-api-key
```

---

## Model Selection

The gateway allows model selection through the request payload or startup configuration.

Examples:

```python
model="sonnet"
```

```python
model="opus"
```

```python
model="haiku"
```

You can also configure the default model at startup:

```bash
claude-gateway --model sonnet
```

Or use:

```env
CLAUDE_MODEL=sonnet
```

The gateway delegates model selection to Claude CLI. The actual model availability depends on the CLI version and the authenticated account.

---

## MCP and Tool Execution

By default, the gateway uses restricted headless execution:

```bash
--tools ""
```

This prevents Claude CLI from independently executing configured tools during ordinary completion requests.

For advanced use cases, MCP and CLI tools can be enabled through the supported configuration options.

Example:

```bash
claude-gateway \
  --mcp-config ./mcp.json \
  --tools default
```

Or through environment variables:

```env
CLAUDE_MCP_CONFIG=./mcp.json
CLAUDE_TOOLS=default
```

**Security warning:** Enabling MCP or CLI tools expands the execution capabilities of the gateway. Only enable them in trusted environments with appropriately restricted permissions.

---

## Security Considerations

This gateway is intended primarily for personal development and trusted internal integrations.

Before deploying it, consider the following:

1. **API authentication:** Configure a strong `WRAPPER_API_KEY`.
2. **Network exposure:** Do not expose an unauthenticated gateway directly to the public internet.
3. **Credential protection:** Never commit Claude authentication files, OAuth tokens or API keys to source control.
4. **Container security:** Mount authentication directories with appropriate access permissions.
5. **CORS:** Restrict allowed origins instead of using `*` in production.
6. **Concurrency limits:** Configure request concurrency according to available resources and account constraints.
7. **MCP permissions:** Enable only trusted tools and servers.
8. **Logging:** Avoid recording sensitive prompts, credentials or confidential business information.
9. **Rate limiting:** Add an upstream rate limiter or reverse proxy when multiple internal applications share the endpoint.

Do not use this project to create an unrestricted public proxy or redistribute subscription access.

---

## Performance and Scalability

Each request starts a Claude CLI subprocess.

This makes the gateway straightforward to deploy and integrate, but it also introduces process startup overhead.

### Operational considerations

| Area | Consideration |
|---|---|
| Latency | Includes subprocess startup and model execution |
| Concurrency | Controlled by `MAX_CLI_CONCURRENCY` |
| Scaling | Multiple replicas can be deployed behind a load balancer |
| Authentication | Each replica requires valid Claude authentication |
| Reliability | Configure appropriate timeouts and error handling |
| Workloads | Best suited to internal applications, development and controlled agent workflows |

For higher-volume workloads, evaluate the applicable service terms, concurrency constraints, resource requirements and operational costs before scaling.

---

## Limitations

This project has some important limitations:

- It depends on Claude Code CLI being installed and available.
- It requires a valid authenticated Claude CLI session.
- It is not a standalone model server.
- It does not provide independent model hosting.
- It does not implement complete OpenAI or Anthropic API parity.
- Embeddings are deterministic utility embeddings, not semantic model embeddings.
- Each inference request involves CLI process execution.
- Real CLI tool execution is disabled by default.
- Model availability depends on the authenticated account and CLI configuration.

---

## Troubleshooting

### Claude CLI not found

Verify:

```bash
claude --version
```

Make sure the executable is accessible through the gateway process's PATH or configure `CLAUDE_BIN`.

### Authentication errors

Verify that Claude CLI is authenticated in the environment where the gateway executes.

For Docker, confirm that the authentication directories are mounted correctly.

### Request timeout

Increase the timeout:

```env
CLAUDE_TIMEOUT=600
```

Restart the gateway after changing configuration.

### Too many concurrent requests

Reduce concurrency or deploy additional replicas after validating the authentication and service constraints.

```env
MAX_CLI_CONCURRENCY=2
```

### API authentication failure

Check that the client API key matches `WRAPPER_API_KEY`.

### Docker authentication problems

Check mounted directories and container permissions:

```bash
docker exec -it claude-gateway claude --version
```

---

## Contributing

Contributions, bug reports and feature suggestions are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch.
3. Implement and test your changes.
4. Submit a pull request with a clear description.

For significant changes, open an issue first to discuss the proposed implementation.

---

## License

This project is licensed under the [MIT License](LICENSE).

---

## Author

**Sagar Ahirrao**

GitHub: [@sagar4ahirrao](https://github.com/sagar4ahirrao)

Repository: [claude-cli-api-gateway](https://github.com/sagar4ahirrao/claude-cli-api-gateway)

If you find this project useful, consider giving it a ⭐ on GitHub.

---

**Built for developers who want to integrate Claude into their existing AI applications, agents and workflows without rebuilding their entire integration stack.**