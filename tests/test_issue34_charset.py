import io

import pytest


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('charset', ['hex', 'base64_codec'])
def test_non_text_charset_does_not_500(charset, settings):
    settings.ALLOWED_HOSTS = ['*']
    from config.wsgi import application
    body = b'username=a&password=b'
    status = []
    environ = {'REQUEST_METHOD': 'GET', 'PATH_INFO': '/', 'QUERY_STRING': 'q=x', 'SERVER_NAME': 'testserver', 'SERVER_PORT': '80',
               'wsgi.url_scheme': 'http', 'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),
               'CONTENT_TYPE': f'application/x-www-form-urlencoded; charset={charset}', 'wsgi.errors': io.StringIO()}
    application(environ, lambda s, h, *a: status.append(s))
    assert not status[0].startswith('5'), status
