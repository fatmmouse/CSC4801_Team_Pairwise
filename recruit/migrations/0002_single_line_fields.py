"""Normalize single-line fields stored before line breaks were rejected (#27).

Policy: each run of line breaks (CRLF, CR or LF) becomes one space, and leading
or trailing whitespace introduced that way is stripped. A value without line
breaks is left byte-for-byte unchanged. After this migration every stored job
title, display name and company name round-trips through its one-line browser
input, so a description-only edit no longer rewrites the title.
"""
import re

from django.db import migrations

LINE_BREAKS = re.compile(r'[\r\n]+')
FIELDS = [('Job', 'title'), ('User', 'display_name'), ('User', 'company_name')]


def single_line(value):
    if not value or ('\n' not in value and '\r' not in value):
        return value
    return LINE_BREAKS.sub(' ', value).strip()


def normalize_single_line_fields(apps, schema_editor):
    for model_name, field in FIELDS:
        model = apps.get_model('recruit', model_name)
        for pk, value in model.objects.filter(**{f'{field}__regex': r'[\r\n]'}).values_list('pk', field):
            model.objects.filter(pk=pk).update(**{field: single_line(value)})


class Migration(migrations.Migration):
    dependencies = [('recruit', '0001_initial')]
    operations = [migrations.RunPython(normalize_single_line_fields, migrations.RunPython.noop)]
