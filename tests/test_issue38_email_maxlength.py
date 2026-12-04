"""#38: the register email input must not carry a native maxlength (SPEC.md auth inputs rule)."""
import re

from django.urls import reverse


def test_register_email_input_has_no_native_maxlength(client, db):
    html = client.get(reverse('register')).content.decode()
    tag = re.search(r'<input[^>]*name="email"[^>]*>', html).group(0)
    assert 'maxlength' not in tag, tag
