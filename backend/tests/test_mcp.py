"""원격 MCP(/mcp)를 실제 JSON-RPC로 호출한다."""

import json

from conftest import sample

HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(client, method, params=None, headers=None, _id=[0]):
    _id[0] += 1
    r = client.post("/mcp", headers={**HEADERS, **(headers or {})},
                    json={"jsonrpc": "2.0", "id": _id[0], "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


def call(client, name, args, headers=None):
    res = rpc(client, "tools/call", {"name": name, "arguments": args}, headers)["result"]
    text = res["content"][0]["text"]
    return res.get("isError", False), (json.loads(text) if text.startswith(("{", "[")) else text)


def init(client):
    return rpc(client, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "test", "version": "0"}})


def test_initialize_and_tools(client):
    info = init(client)["result"]
    assert info["serverInfo"]["name"] == "showcase-board"
    names = {t["name"] for t in rpc(client, "tools/list")["result"]["tools"]}
    assert names == {"list_posts", "get_post", "create_post", "update_post", "delete_post", "add_comment",
                     "set_slides", "list_presentations", "get_presentation"}


def test_full_flow(client):
    init(client)
    data = {k: v for k, v in sample().items() if k != "password"}
    err, post = call(client, "create_post", data)
    assert not err and len(post["password"]) >= 4 and post["video"]["kind"] == "youtube"
    pid, pw = post["id"], post["password"]

    err, page = call(client, "list_posts", {"query": "뭐 먹지"})
    assert page["total"] == 1

    err, msg = call(client, "update_post", {"post_id": pid, "password": "wrong", "title": "x"})
    assert err and "권한 없음" in msg
    err, post = call(client, "update_post", {"post_id": pid, "password": pw, "title": "MCP로 수정"})
    assert not err and post["title"] == "MCP로 수정"

    err, post = call(client, "add_comment", {"post_id": pid, "content": "MCP 댓글"})
    assert post["comments"][0]["author"] == "익명"

    err, msg = call(client, "create_post", {**data, "github_url": "https://gitlab.com/a/b"})
    assert err and "github.com" in msg

    err, msg = call(client, "delete_post", {"post_id": pid, "password": pw})
    assert not err
    err, msg = call(client, "get_post", {"post_id": pid})
    assert err and "찾을 수 없습니다" in msg


def test_admin_header(client):
    init(client)
    data = {k: v for k, v in sample().items() if k != "password"}
    _, post = call(client, "create_post", data)
    err, _ = call(client, "delete_post", {"post_id": post["id"], "password": "x"},
                  headers={"Authorization": "Bearer test-admin-token"})
    assert not err
