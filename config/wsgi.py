import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_wsgi_application()

import codecs
import re

_django_application = application
_CHARSET = re.compile(r';\s*charset\s*=\s*"?([^;"\s]+)"?', re.I)


def application(environ, start_response):
    """Drop a Content-Type charset that names a non-text codec (hex, base64_codec); Django would raise 500."""
    ctype = environ.get('CONTENT_TYPE', '')
    m = _CHARSET.search(ctype)
    if m:
        try:
            text = codecs.lookup(m.group(1))._is_text_encoding
        except LookupError:
            text = True
        if not text:
            environ['CONTENT_TYPE'] = _CHARSET.sub('', ctype)
    return _django_application(environ, start_response)
