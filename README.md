# Order Support Agent

An AI-powered customer support backend for looking up existing orders, checking return eligibility, creating return requests, and processing or escalating refund requests. The application uses **FastAPI**, the **OpenAI Agents SDK**, an **MCP server**, and file-backed **JSON storage**.

> **Project status:** The core customer and admin workflows have been implemented and manually exercised. The current automated test run reports **8 passed**. This is a development implementation, not a production payment system. Refunds are recorded in JSON; no money is transferred.

## Features

- Customer authentication through `X-API-Key`.
- Admin authentication through a separate `X-Admin-API-Key`.
- Customer-owned conversation sessions and message history.
- Automatic session creation when a customer starts a conversation through `POST /chat`.
- OpenAI-powered conversational support using the OpenAI Agents SDK.
- MCP tools for order, return, and refund operations.
- JSON-backed storage with file locking and atomic replacement for individual file writes.
- Return eligibility checks and duplicate-return prevention.
- Refund processing for amounts up to and including **PKR 20,000**.
- Human approval required for refunds **above PKR 20,000**.
- Separate admin endpoints to list, approve, or reject pending refund approvals.
- Audit records for important return, refund, and admin actions.
- Input, output, and tool guardrails in the agent layer.

## Architecture

```text
Customer / Postman
       |
       | X-API-Key
       v
FastAPI application (port 5000)
       |
       +--> Customer authentication
       |
       +--> Session and message services --> JSON files
       |
       +--> OpenAI Agents SDK
                  |
                  | Streamable HTTP + customer/conversation headers
                  v
             MCP server (port 8001)
                  |
                  +--> Order tools  --> OrderService  --> orders.json
                  +--> Return tools --> ReturnService --> returns.json
                  +--> Refund tools --> RefundService --> refunds.json

Administrator / Postman
       |
       | X-Admin-API-Key
       v
Admin routes --> Admin authentication --> ApprovalService
                                      |--> approvals.json
                                      |--> refunds.json
                                      |--> returns.json
                                      |--> orders.json
                                      +--> audit_logs.json
```

The AI agent can invoke customer-facing MCP tools. **Admin approval and rejection are separate REST operations and are not exposed as MCP tools.** The backend services enforce ownership and policy checks; the system prompt is not the security boundary.

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the appropriate execution-policy setting for your environment or run the virtual environment's Python executable directly.

### 2. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
`
### 4. Prepare JSON data files

The application expects the JSON files listed under `data/`. They should contain valid JSON arrays. Use the project's seed data for local development. If a store file does not exist, the store layer's default factory can initialize an empty list when the file is read; however, customer, API-key, and order seed records are needed to exercise the sample workflows.

Development customer credentials used during manual testing were:

| Customer | Development API key |
|---|---|
| `CUST-001` | `cust_key_001` |
| `CUST-002` | `cust_key_002` |
| `CUST-003` | `cust_key_003` |

A development admin credential used during manual testing was:

| Admin | Development API key |
|---|---|
| `ADMIN-001` | `admin_dev_key_001` |

These are **local development examples only**. Replace them with securely generated credentials for any shared or deployed environment. The current JSON seed approach stores keys in plaintext and is not suitable for production credential management.

## Run the application

Run the MCP server and FastAPI application in separate terminals. Activate the same virtual environment in both terminals.

### Terminal 1: MCP server

```powershell
python -m src.mcp_server.mcp
```

The MCP server is configured for Streamable HTTP at:

```text
http://127.0.0.1:8001/mcp
```

Keep this process running while using the agent.

### Terminal 2: FastAPI application

The FastAPI instance is named `application` in `application.py`:

```powershell
uvicorn application:application --reload --port 5000
```

Open Swagger UI:

```text
http://127.0.0.1:5000/docs
```

The development ports are:

| Process | Address |
|---|---|
| FastAPI | `http://127.0.0.1:5000` |
| MCP | `http://127.0.0.1:8001/mcp` |
| Swagger UI | `http://127.0.0.1:5000/docs` |

The MCP endpoint is a session-based protocol endpoint. Do not use a browser visit to `/mcp` as the normal connectivity test. The Agents SDK MCP client establishes the protocol session.

## API overview

All customer endpoints require the customer API key header:

```http
X-API-Key: cust_key_001
```

### Customer sessions and chat

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/chat` | Starts a new chat and automatically creates a session. |
| `POST` | `/sessions` | Creates a session directly. |
| `GET` | `/sessions` | Lists the authenticated customer's sessions. |
| `GET` | `/sessions/{session_id}` | Retrieves a customer-owned session. |
| `DELETE` | `/sessions/{session_id}` | Deactivates a customer-owned session (soft delete). |
| `POST` | `/sessions/{session_id}/chat` | Sends a message in an existing active session. |
| `GET` | `/sessions/{session_id}/history` | Retrieves messages for an active session owned by the customer. |

The core chat endpoints accept a JSON body like:

```json
{
  "message": "Please check the status of my order ORD-001."
}
```

Example: start a new conversation:

```powershell
$headers = @{ "X-API-Key" = "cust_key_001" }
$body = @{ message = "Please check the status of my order ORD-001." } | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:5000/chat" `
  -Headers $headers `
  -ContentType "application/json" `
  -Body $body
```

The response includes a `session_id`. Save it and use it for subsequent messages:

```text
POST http://127.0.0.1:5000/sessions/{session_id}/chat
```

### Admin approval endpoints

Admin endpoints require the separate header:

```http
X-Admin-API-Key: admin_dev_key_001
```

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/admin/approvals/pending` | Lists pending refund approvals. |
| `POST` | `/admin/approvals/{approval_id}/approve` | Approves a pending refund. |
| `POST` | `/admin/approvals/{approval_id}/reject` | Rejects a pending refund. |

The rejection endpoint accepts:

```json
{
  "reason": "Supporting documentation is insufficient."
}
```

The administrator ID is obtained from the authenticated admin credential, not from the request body. The approval route uses the original conversation ID stored with the approval record for audit traceability.

## MCP tools

The MCP server exposes seven customer-facing tools:

| Tool | Purpose |
|---|---|
| `list_my_orders` | Lists orders belonging to the authenticated customer. |
| `get_order_status` | Retrieves the status of a customer-owned order. |
| `cancel_my_order` | Attempts to cancel an eligible order. |
| `check_return_eligibility` | Checks whether an order item meets the return rules. |
| `request_my_return` | Creates a return request for an eligible item. |
| `process_my_refund` | Processes a refund within the threshold or creates a pending human-approval request. |
| `get_my_return_status` | Retrieves a customer's return, refund, and approval status. |

The MCP server derives customer identity from the API key in the MCP request headers. Customer IDs are not accepted as tool arguments. Admin approval and rejection are deliberately not MCP tools.

## Business rules

### Orders

- Customers can only view or act on orders associated with their authenticated customer account.
- Order cancellation is limited to the statuses allowed by the order service (currently pending or processing).
- The application supports existing order support operations; it does not place new orders.

### Returns

- Only delivered orders can be returned.
- The return window is 14 days from the delivery date.
- Final-sale items are not returnable.
- An item that has already been refunded cannot be returned again.
- A non-rejected existing return request prevents a duplicate return request for the same order item and customer.

### Refunds

- The refund amount is calculated from the stored item price multiplied by quantity.
- Refund amounts **up to and including PKR 20,000** follow the normal refund-processing path.
- Refund amounts **above PKR 20,000** create a pending human-approval request.
- Each item may only be refunded once according to the refund checks.
- The admin approval/rejection API is separate from the AI agent.
