"""Run inside the seeded disposable Recruiter Finder Docker image."""
import re
from html import unescape
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor
from pathlib import Path
import sys

sys.path.insert(0, "/app")
from scripts.seed import DEMO_PASSWORD

BASE = "http://127.0.0.1:8080"

def visible(markup):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())

def get(client, path):
    with client.open(BASE + path, timeout=8) as response:
        return response.read().decode()

def post(client, path, data):
    form = get(client, path)
    token = re.search(r'name="csrf_token"\s+value="([^"]+)"', form).group(1)
    payload = urlencode(dict(data, csrf_token=token)).encode()
    try:
        response = client.open(BASE + path, data=payload, timeout=8)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, response.read().decode()

def session(email):
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    status, _ = post(client, "/auth/login", {"email": email, "password": DEMO_PASSWORD})
    assert status == 200, (email, status)
    return client

def slot(employer, date, start, end):
    status, page = post(employer, "/employer/slots", dict(date=date, start=start, end=end, timezone="UTC"))
    rows = re.findall(r'<p class="job-meta">(.*?)</p>', page, flags=re.S)
    error = "End must be after start." if "End must be after start." in page else ""
    print("POST slot", date, start, end, "UTC:", status, error, [visible(r) for r in rows])
    return status, page

employer = session("daniel@demo.keystone")
control, page = slot(employer, "2030-01-08", "23:00", "23:30")
assert control == 200 and "Slot added" in page
midnight, page = slot(employer, "2030-01-08", "23:45", "00:15")
print("overnight rejection", midnight == 400 and "End must be after start." in page)

for start, end in [("05:15", "05:45"), ("06:15", "06:45")]:
    status, page = slot(employer, "2027-11-07", start, end)
    assert status == 200 and "Slot added" in page

candidate = session("meilin@demo.keystone")
status, profile = post(candidate, "/candidate/profile", dict(display_name="Mei Lin Tan",
    timezone="America/New_York", skills_text="Python, SQL"))
assert status == 200 and "Profile saved" in profile
applications = get(candidate, "/candidate/applications")
path = re.search(r'href="(/candidate/applications/\d+)">Data Analyst</a>', applications).group(1)
detail = get(candidate, path)
rows = re.findall(r'<p class="job-meta">(.*?)</p>\s*<p class="job-actions">\s*<a[^>]+href="([^"]+/book/\d+)"',detail,re.S)
choices = [(visible(markup.rsplit('<p class="job-meta">', 1)[-1]), link) for markup, link in rows]
choices = [(label,link) for label, link in choices if "07 Nov 2027" in label]
print("New York choices", choices)
assert len(choices) == 2 and len({link for _,link in choices}) == 2
print("two distinct choices have same visible time:", choices[0][0] == choices[1][0])
for _, link in choices:
    confirm = get(candidate, link)
    print("confirmation", link, [visible(r) for r in re.findall(r'<p class="job-meta">(.*?)</p>',confirm,re.S)])
