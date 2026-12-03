from django import template
from django.utils import formats, timezone

register = template.Library()


def _clock(value):
    precision = 'auto' if value.second or value.microsecond else 'minutes'
    return value.time().isoformat(timespec=precision)


@register.filter
def slot_interval(slot):
    """Render a Shanghai-time interval beneath its displayed start date."""
    zone = timezone.get_default_timezone()
    start = timezone.localtime(slot.start, zone)
    end = timezone.localtime(slot.end, zone)
    end_label = _clock(end)
    if end.date() != start.date():
        end_label = f"{formats.date_format(end, 'j M Y')} {end_label}"
    return f'{_clock(start)}–{end_label}'
