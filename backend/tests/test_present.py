"""발표자료(웹 슬라이드덱)와 발표회(순서 섞기·5분·다음 사람)."""

from conftest import ADMIN, sample

V1 = "/api/v1"
DECK = "<!doctype html><html><body><section>1장</section><script>parent.document.title='x'</script></body></html>"


def create(client, **over):
    r = client.post(f"{V1}/posts", json=sample(**over))
    assert r.status_code == 201, r.text
    return r.json()


def test_slides_file_upload_and_isolated_view(client):
    post = create(client)
    assert post["slides"] is None
    r = client.put(f"{V1}/posts/{post['id']}/slides", json={"password": "wrong", "html": DECK})
    assert r.status_code == 403
    r = client.put(f"{V1}/posts/{post['id']}/slides", json={"password": "pw1234", "html": DECK})
    assert r.status_code == 200, r.text
    slides = r.json()["slides"]
    assert slides["kind"] == "file" and slides["url"].endswith(f"/api/v1/posts/{post['id']}/slides")
    assert client.get(f"{V1}/posts").json()["posts"][0]["slides"]["kind"] == "file"
    assert "slides_html" not in client.get(f"{V1}/posts/{post['id']}").json()

    view = client.get(f"{V1}/posts/{post['id']}/slides")
    assert view.status_code == 200 and "1장" in view.text
    assert view.headers["content-security-policy"].startswith("sandbox allow-scripts")
    assert "allow-same-origin" not in view.headers["content-security-policy"]

    r = client.put(f"{V1}/posts/{post['id']}/slides", json={"password": "pw1234", "html": "그냥 글자"})
    assert r.status_code == 422 and "HTML" in r.json()["detail"][0]
    r = client.put(f"{V1}/posts/{post['id']}/slides", json={"password": "pw1234", "html": DECK, "url": "https://a.b"})
    assert r.status_code == 422
    r = client.put(f"{V1}/posts/{post['id']}/slides",
                   json={"password": "pw1234", "html": "<html>" + "a" * 3_000_001})
    assert r.status_code == 422 and "너무 큽니다" in r.json()["detail"][0]

    # 지우기
    r = client.put(f"{V1}/posts/{post['id']}/slides", json={"password": "pw1234"})
    assert r.json()["slides"] is None
    assert client.get(f"{V1}/posts/{post['id']}/slides").status_code == 404


def test_slides_link_and_google_embed(client):
    url = "https://docs.google.com/presentation/d/abc123/edit?usp=sharing"
    post = create(client, slides_url=url)
    assert post["slides"] == {"kind": "link", "url": url,
                              "embed_url": "https://docs.google.com/presentation/d/abc123/embed"}
    r = client.get(f"{V1}/posts/{post['id']}/slides", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == url
    r = client.patch(f"{V1}/posts/{post['id']}", json={"slides_url": "", "password": "pw1234"})
    assert r.json()["slides"] is None
    assert client.post(f"{V1}/posts", json=sample(slides_url="ftp://x")).status_code == 422


def test_presentation_shuffle_timer_next(client):
    ids = [create(client, title=f"P{i}")["id"] for i in range(6)]
    r = client.post(f"{V1}/presentations", json={"title": "1차 발표", "password": "12"})
    assert r.status_code == 422
    r = client.post(f"{V1}/presentations", json={"title": "1차 발표", "password": "host1"})
    assert r.status_code == 201, r.text
    pres = r.json()
    assert pres["duration_sec"] == 300 and pres["status"] == "ready" and pres["current_index"] == 0
    order = [o["id"] for o in pres["order"]]
    assert sorted(order) == sorted(ids)

    pid = pres["id"]
    ctl = lambda action, pw="host1": client.post(f"{V1}/presentations/{pid}/control",
                                                 json={"action": action, "password": pw})
    assert ctl("next", "nope").status_code == 403
    r = ctl("start").json()
    assert r["status"] == "running" and 299 <= r["remaining_sec"] <= 300

    r = ctl("next").json()
    assert r["current_index"] == 1 and r["status"] == "running"
    # 자동 넘기기가 두 화면에서 동시에 와도 한 번만
    stale = client.post(f"{V1}/presentations/{pid}/control",
                        json={"action": "next", "password": "host1", "expect_index": 0}).json()
    assert stale["current_index"] == 1
    # 진행 중 섞기: 이미 한 사람과 지금 사람은 그대로
    r = ctl("shuffle").json()
    assert [o["id"] for o in r["order"]][:2] == order[:2]
    assert sorted(o["id"] for o in r["order"]) == sorted(ids)
    r = ctl("prev").json()
    assert r["current_index"] == 0
    for _ in range(6):
        r = ctl("next").json()
    assert r["status"] == "finished" and r["remaining_sec"] is None
    assert ctl("start").status_code == 422
    assert ctl("prev").json()["status"] == "running"
    assert ctl("jump").status_code == 422

    listed = client.get(f"{V1}/presentations").json()["presentations"]
    assert listed[0]["id"] == pid and "order" not in listed[0]

    # 일부만, 지운 글은 (삭제된 글)로 표시
    r = client.post(f"{V1}/presentations", json={"post_ids": [ids[0], ids[1], 9999], "duration_sec": 120,
                                                 "password": "host1"}).json()
    assert sorted(o["id"] for o in r["order"]) == sorted(ids[:2]) and r["duration_sec"] == 120
    client.delete(f"{V1}/posts/{ids[0]}", headers=ADMIN)
    r = client.get(f"{V1}/presentations/{r['id']}").json()
    assert any(o["missing"] for o in r["order"])
    assert client.post(f"{V1}/presentations", json={"duration_sec": 10, "password": "host1"}).status_code == 422

    assert client.delete(f"{V1}/presentations/{pid}", headers={"X-Presentation-Password": "x"}).status_code == 403
    assert client.delete(f"{V1}/presentations/{pid}", headers={"X-Presentation-Password": "host1"}).status_code == 204
    assert client.get(f"{V1}/presentations/{pid}").status_code == 404
