from PIL import Image

from concert_posters import web


def test_preview_save_and_regenerate(tmp_path, monkeypatch):
    folder = tmp_path / "Band - At the Arena (2020)"
    folder.mkdir()
    (folder / "concert.mp4").touch()
    monkeypatch.setattr(web, "artist_photo", lambda _: Image.new("RGB", (600, 600), "navy"))
    client = web.create_app(tmp_path).test_client()
    path = folder / "poster.jpg"
    assert client.get("/api/library").json[0]["status"] == "Missing"

    def preview():
        response = client.post(f"/api/preview/{folder.name}", json={"accent": "#e74718", "size": 120})
        assert response.status_code == 200
        return response.json["token"]

    first, stale = preview(), preview()
    image = client.get(f"/api/draft/{first}").data
    assert not path.exists()
    assert client.post(f"/api/save/{first}", json={}).status_code == 200
    assert image == path.read_bytes()
    assert client.get("/api/library").json[0]["status"] == "Generated"
    assert client.post(f"/api/save/{stale}", json={}).status_code == 409
    assert client.post(f"/api/save/{preview()}", json={}).status_code == 200
    Image.new("RGB", (20, 20)).save(path)
    custom = path.read_bytes()
    assert client.post(f"/api/save/{preview()}", json={}).status_code == 409
    assert path.read_bytes() == custom
