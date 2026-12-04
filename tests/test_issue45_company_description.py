"""Issue #45: a company description edited through the browser form must persist."""
from django.urls import reverse


def test_browser_company_description_edit_is_saved(client, people):
    client.force_login(people.employer)
    response = client.post(reverse('company'), {
        'company_name': people.employer.company_name,
        'company_description': 'Updated audit company description',
    })
    assert response.status_code == 302
    people.employer.refresh_from_db()
    assert people.employer.company_description == 'Updated audit company description'
