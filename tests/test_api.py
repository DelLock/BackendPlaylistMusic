PLAYLIST = {"name": "Rock Music", "author": "Denis"}


def register(client, username="tester", password="secret-pass"):
    response = client.post("/auth/register", json={"username": username, "password": password})
    assert response.status_code == 201
    return (username, password)


def test_create_playlist(client):
    auth = register(client)
    response = client.post("/api/playlists", json=PLAYLIST, auth=auth)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Rock Music"
    assert body["owner_id"] is not None


def test_missing_playlist_returns_404(client):
    response = client.get("/api/playlists/999999")
    assert response.status_code == 404
    assert "error" in response.json()


def test_create_without_auth_returns_401(client):
    response = client.post("/api/playlists", json=PLAYLIST)
    assert response.status_code == 401


def test_foreign_playlist_cannot_be_changed(client):
    owner = register(client, "owner")
    stranger = register(client, "stranger")
    created = client.post("/api/playlists", json=PLAYLIST, auth=owner).json()
    response = client.patch(f"/api/playlists/{created['id']}", json={"name": "Hack"}, auth=stranger)
    assert response.status_code == 403


def test_empty_name_returns_400(client):
    auth = register(client)
    response = client.post("/api/playlists", json={"name": "", "author": "Denis"}, auth=auth)
    assert response.status_code == 400
