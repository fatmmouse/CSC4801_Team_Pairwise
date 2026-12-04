"""Issue #43: the employer's applicant row must pre-select the application's current status."""
import re

from recruit.models import Application


def _selected_options(html, application_pk):
    select = html.split(f'<select id="status-{application_pk}" name="status">')[1].split('</select>')[0]
    return re.findall(r'<option value="([^"]+)" selected', select)


def test_applicant_row_preselects_current_status(client, people, job, interviewing):
    pending = Application.objects.create(candidate=people.bob, job=job, status='Pending')
    client.force_login(people.employer)

    response = client.get(f'/jobs/{job.pk}/')

    assert response.status_code == 200
    html = response.content.decode()
    # Interviewing is not the first option, so a missing `selected` would display Pending instead.
    assert _selected_options(html, interviewing.pk) == ['Interviewing']
    assert _selected_options(html, pending.pk) == ['Pending']
