from __future__ import annotations


def test_mcp_initialize_tools_and_teach(monkeypatch, tmp_path):
    import webapp
    monkeypatch.setattr(webapp, "service", webapp.BrainService(tmp_path))
    monkeypatch.delenv("ESTUDIANTE_BRAIN_TOKEN", raising=False)
    client = webapp.app.test_client()
    def rpc(method, params=None, request_id=1):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})
    initialized = rpc("initialize", {"protocolVersion": "2025-03-26"}).get_json()
    assert initialized["result"]["serverInfo"]["name"] == "estudiante-brain"
    tools = rpc("tools/list", request_id=2).get_json()["result"]["tools"]
    assert any(tool["name"] == "brain_teach" for tool in tools)
    teach = rpc("tools/call", {"name": "brain_teach", "arguments": {"task_id": "T12", "tool": "blender.cr7", "op": "build_footballer", "outcome": "partial", "cause": "Propuesta MCP", "agent": "claude", "model": "test", "external_id": "mcp-test-001", "verified": False}}, 3)
    assert teach.status_code == 200
    result = teach.get_json()["result"]
    assert result["isError"] is False
    assert '"added": true' in result["content"][0]["text"]
    duplicate = rpc("tools/call", {"name": "brain_teach", "arguments": {"task_id": "T12", "tool": "blender.cr7", "op": "build_footballer", "outcome": "partial", "cause": "Propuesta MCP", "agent": "claude", "model": "test", "external_id": "mcp-test-001"}}, 4)
    assert '"added": false' in duplicate.get_json()["result"]["content"][0]["text"]
    missing = rpc("tools/call", {"name": "brain_teach", "arguments": {"task_id": "T12"}}, 5)
    assert missing.status_code == 400
    snapshot = rpc("tools/call", {"name": "brain_snapshot", "arguments": {"limit": 10}}, 6).get_json()
    assert snapshot["result"]["isError"] is False
    assert client.get("/mcp").status_code == 200
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
