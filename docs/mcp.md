# MCP access and action approval

The Compose `mcp` service runs the official Python MCP SDK over Streamable HTTP at `http://mcp:8001/mcp` inside the project network. It has no host port. The API uses the SDK client and does not expose the MCP delegation to the browser or the model.

Every HTTP MCP request needs a bearer delegation signed with `MCP_SHARED_SECRET`. The same token is a tool argument. It expires after two minutes, names one application and one active login session, and is checked against the database on every tool call. Tools reuse REST domain services, so client ownership and reviewer workspace rules apply. The API fixes the tool names and arguments for answer reads; model output cannot choose or invoke tools.

Read tools: `search_policy(query, filters, application_id, delegation)`, `get_application(application_id, delegation)`, `list_documents(application_id, delegation)`, `search_application_documents(application_id, query, delegation)`, `get_validation_results(application_id, delegation)`.

Write tools: `create_review_task(application_id, title, description, approval_id, delegation)` and `request_changes(application_id, reason, approval_id, delegation)`. A direct tool call without an approved database record fails. The record binds the reviewer, application, exact arguments, expected version and ten-minute expiry. Confirmation changes it from pending to approved, then calls MCP once. MCP takes a database lock, rechecks the record and current application, executes the shared domain operation, stores its result and marks it executed in one transaction. Repeated calls return the stored result. Read calls can retry once on transport failure; writes are never retried automatically.

If the write transport fails after the reviewer confirms, the action may remain approved. The reviewer should inspect the proposal state and application history before any manual recovery; a blind retry could mask an uncertain outcome. The model suggestion endpoint only creates a pending request. It never confirms or executes one. Final application approval is outside MCP and remains an explicit reviewer control.
