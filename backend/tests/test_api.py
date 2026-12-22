from conftest import ADMIN, sample

V1 = "/api/v1"


def create(client, **over):
    r = client.post(f"{V1}/posts", json=sample(**over))
    assert r.status_code == 201, r.text
    return r.json()


def test_create_and_read(client):
    post = create(client)
    assert post["video"] == {"kind": "youtube", "embed_url": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
                             "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"}
    assert post["url"].endswith(f"/posts/{post['id']}")
    assert "password_hash" not in post and post["comments"] == []

    page = client.get(f"{V1}/posts").json()
    assert page["total"] == 1 and page["pages"] == 1 and page["per_page"] == 12
    assert page["posts"][0]["comment_count"] == 0 and page["posts"][0]["video"]["kind"] == "youtube"


def test_validation_messages(client):
    r = client.post(f"{V1}/posts", json=sample(title=" ", github_url="https://gitlab.com/a/b",
                                                deploy_url="example.com", password="12"))
    assert r.status_code == 422
    assert r.json()["detail"] == ["프로젝트 이름은 필수입니다.", "GitHub 링크는 github.com 주소여야 합니다.",
                                  "배포 링크는 http(s)://로 시작하는 주소여야 합니다."]
    r = client.post(f"{V1}/posts", json=sample(password="12"))
    assert r.status_code == 422 and "4자 이상" in r.json()["detail"][0]
    r = client.post(f"{V1}/posts", json=sample(demo_url="javascript:alert(1)"))
    assert r.status_code == 422


def test_crlf_normalized(client):
    assert create(client, description="a\r\nb")["description"] == "a\nb"


def test_update_delete_with_password(client):
    pid = create(client)["id"]
    assert client.patch(f"{V1}/posts/{pid}", json={"title": "x", "password": "nope"}).status_code == 403
    assert client.post(f"{V1}/posts/{pid}/auth", json={"password": "nope"}).status_code == 403
    assert client.post(f"{V1}/posts/{pid}/auth", json={"password": "pw1234"}).status_code == 204
    r = client.patch(f"{V1}/posts/{pid}", json={"title": "새 이름", "password": "pw1234"})
    assert r.status_code == 200 and r.json()["title"] == "새 이름"
    assert client.patch(f"{V1}/posts/{pid}", json={"password": "pw1234"}).status_code == 422
    assert client.delete(f"{V1}/posts/{pid}", headers={"X-Post-Password": "nope"}).status_code == 403
    assert client.delete(f"{V1}/posts/{pid}", headers={"X-Post-Password": "pw1234"}).status_code == 204
    assert client.get(f"{V1}/posts/{pid}").status_code == 404


def test_admin_token(client):
    pid = create(client)["id"]
    assert client.delete(f"{V1}/posts/{pid}", headers={"Authorization": "Bearer wrong"}).status_code == 403
    assert client.patch(f"{V1}/posts/{pid}", json={"title": "관리자"}, headers=ADMIN).status_code == 200
    assert client.delete(f"{V1}/posts/{pid}", headers=ADMIN).status_code == 204
    r = client.post(f"{V1}/posts", json=sample(password=None), headers=ADMIN)
    assert r.status_code == 201


def test_views_and_search(client):
    pid = create(client)["id"]
    create(client, title="날씨 한눈에", description="오늘 날씨")
    client.get(f"{V1}/posts/{pid}?track=true")
    client.get(f"{V1}/posts/{pid}")
    assert client.get(f"{V1}/posts/{pid}").json()["views"] == 1
    assert [p["title"] for p in client.get(f"{V1}/posts?q=날씨").json()["posts"]] == ["날씨 한눈에"]
    assert client.get(f"{V1}/posts?per_page=1&page=2").json()["pages"] == 2
    assert client.get(f"{V1}/posts?per_page=500").status_code == 422


def test_comments_and_honeypot(client):
    pid = create(client)["id"]
    r = client.post(f"{V1}/posts/{pid}/comments", json={"content": "좋아요", "author": "철수"})
    assert r.status_code == 201 and r.json()["comments"][0]["author"] == "철수"
    client.post(f"{V1}/posts/{pid}/comments", json={"content": "스팸", "website": "http://spam"})
    assert len(client.get(f"{V1}/posts/{pid}").json()["comments"]) == 1
    assert client.post(f"{V1}/posts/{pid}/comments", json={"content": " "}).status_code == 422
    assert client.post(f"{V1}/posts/999/comments", json={"content": "x"}).status_code == 404


def test_video_kinds(client):
    kinds = {u: create(client, demo_url=u)["video"]["kind"] for u in [
        "https://vimeo.com/76979871", "https://github.com/o/r/releases/download/t/demo.webm",
        "https://www.loom.com/share/abc"]}
    assert list(kinds.values()) == ["vimeo", "file", "link"]


def test_legacy_paths_still_work(client):
    r = client.post("/api/posts", json=sample())
    assert r.status_code == 201
    assert client.get("/api/posts").json()["total"] == 1
    assert client.delete(f"/api/posts/{r.json()['id']}", headers={"X-Post-Password": "pw1234"}).status_code == 204


def test_meta_llms_prompt_head(client):
    meta = client.get(f"{V1}/meta").json()
    assert [f["key"] for f in meta["fields"]] == ["title", "author", "description", "github_url", "deploy_url", "demo_url"]
    assert meta["links"]["mcp"].endswith("/mcp") and "llms.txt" in meta["agent_prompt"]
    create(client)
    text = client.get("/llms.txt").text
    assert "## 데모 영상이 없을 때" in text and "전체 1개" in text and "{BASE}" not in text
    assert "/mcp" in client.get("/prompt.txt").text
    assert client.head("/llms.txt").status_code == 200
    assert client.get("/api/docs").status_code == 200
