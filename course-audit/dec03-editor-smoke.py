"""Check three ordinary edit/display flows on a disposable seeded Pairwise instance."""
import json
import sys
import subprocess
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

base = 'http://127.0.0.1:8080'
def db(code):
    return subprocess.check_output(['docker', 'exec', 'dec03', 'python', 'manage.py', 'shell', '-c', code], text=True).splitlines()[-1]

def open_session(user):
    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--disable-dev-shm-usage')
    browser = webdriver.Chrome(options=options)
    browser.set_window_size(1280, 1000)
    browser.get(base + '/login/')
    browser.find_element(By.NAME, 'username').send_keys(user)
    browser.find_element(By.NAME, 'password').send_keys('Pairwise-demo-2026!')
    browser.execute_script("document.querySelector('main form button[type=submit]').form.requestSubmit()")
    return browser

def measure():
    job = db("from recruit.models import Slot; print(Slot.objects.filter(employer__username='north').order_by('pk').first().job_id)")
    db("from recruit.models import Job; print(Job.objects.filter(pk="+job+").update(title='W'*180))")
    employer = open_session('north')
    try:
        employer.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width':320,'height':800,'mobile':False,'deviceScaleFactor':1})
        employer.get(base + '/slots/')
        layout = employer.execute_script("return [window.innerWidth, document.documentElement.clientWidth, document.documentElement.scrollWidth]")
        employer.execute_cdp_cmd('Emulation.clearDeviceMetricsOverride', {})
        employer.get(base + '/jobs/' + job + '/edit/')
        title = employer.find_element(By.NAME, 'title')
        title.clear()
        employer.execute_script("arguments[0].focus()",title)
        new_title = '🦋'*91
        employer.execute_cdp_cmd('Input.insertText', {'text':new_title})
        entered = title.get_property('value')
        employer.execute_script("document.querySelector('main form button[type=submit]').form.requestSubmit()")
        persisted = db("from recruit.models import Job; print(Job.objects.get(pk="+job+").title)")
    finally:
        employer.quit()
    db("from recruit.models import User; print(User.objects.filter(username='alice').update(resume='R'*49998+'\\n\\n'))")
    candidate = open_session('alice')
    try:
        candidate.get(base + '/profile/')
        name = candidate.find_element(By.NAME,'display_name')
        name.clear()
        name.send_keys('Audit Alice')
        candidate.execute_script("document.querySelector('main form button[type=submit]').form.requestSubmit()")
        profile = db("import json; from recruit.models import User; u=User.objects.get(username='alice'); print(json.dumps([u.display_name=='Audit Alice',u.resume=='R'*49998+'\\n\\n']))")
    finally:
        candidate.quit()
    result = {'viewport_client_and_scroll_widths':layout,'title_entered_codepoints':len(entered),'title_saved_codepoints':len(persisted),'profile_name_saved_and_exact_resume_preserved':json.loads(profile)}
    print(json.dumps(result))
    if sys.argv[1] == 'baseline':
        return layout[0] == 320 and layout[2] > layout[1] and len(entered) == len(persisted) == 90 and json.loads(profile) == [False, True]
    return layout[0] == 320 and layout[1] == layout[2] and entered==persisted==new_title and json.loads(profile)==[True,True]

if __name__=='__main__':
    if not measure():
        raise SystemExit('One or more browser regressions remain on the checked commit.')
