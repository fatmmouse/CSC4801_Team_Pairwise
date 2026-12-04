import pytest

from recruit.middleware import SafeSessionMiddleware


@pytest.mark.django_db
def test_quoted_session_cookie_with_octal_nul_is_ignored(client):
    # Send the raw header as in the issue; http.cookies.SimpleCookie may refuse to build it client-side.
    response = client.get('/', HTTP_COOKIE='sessionid="abc\\000def"')
    assert response.status_code < 500


def test_middleware_drops_nul_session_key(rf):
    request = rf.get('/', HTTP_COOKIE='sessionid="abc\\000def"')
    assert request.COOKIES.get('sessionid') == 'abc\x00def'
    SafeSessionMiddleware(lambda r: None).process_request(request)
    assert request.session.session_key is None
