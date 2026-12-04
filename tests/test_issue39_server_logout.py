"""Issue #39 (FP-TEST-1 / FP-AUTH-2): logout must revoke the server-side session.

A session cookie captured before logout must no longer authenticate, even if a
client replays it after the browser deleted its copy.
"""
import pytest
from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import Client


pytestmark = pytest.mark.django_db

COOKIE = settings.SESSION_COOKIE_NAME


def _replay(session_key):
    replay = Client()
    replay.cookies[COOKIE] = session_key
    return replay


def _assert_revoked(session_key):
    assert not Session.objects.filter(session_key=session_key).exists()
    replay = _replay(session_key)
    assert replay.get('/api/me/').status_code == 401
    response = replay.get('/dashboard/')
    assert response.status_code == 302 and '/login/' in response['Location']


def test_html_logout_revokes_captured_session(client, people):
    client.force_login(people.alice)
    captured = client.cookies[COOKIE].value
    assert _replay(captured).get('/api/me/').status_code == 200
    response = client.post('/logout/')
    assert response.status_code == 302
    _assert_revoked(captured)


def test_api_logout_revokes_captured_session(client, people):
    client.force_login(people.employer)
    captured = client.cookies[COOKIE].value
    assert _replay(captured).get('/api/me/').status_code == 200
    response = client.post('/api/logout/', content_type='application/json')
    assert response.status_code == 200
    _assert_revoked(captured)
