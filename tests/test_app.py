from app import create_app


def test_homepage_returns_successful_response():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/")

    assert response.status_code == 200
    assert "OpenSocial AI" in response.get_data(as_text=True)


def test_homepage_is_in_french():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/")

    assert 'lang="fr"' in response.get_data(as_text=True)
