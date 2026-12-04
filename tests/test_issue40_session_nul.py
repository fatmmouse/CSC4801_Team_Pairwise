import pytest


@pytest.mark.django_db
def test_quoted_session_cookie_with_octal_nul_is_ignored(client):
    client.cookies.load('sessionid="abc\\000def"')
    assert client.get('/').status_code < 500
