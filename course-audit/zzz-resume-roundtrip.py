"""Check FP-CAN-1 using Chrome against a disposable seeded TeamZzz Docker container."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

APP = 'http://127.0.0.1:18081'
CONTAINER = sys.argv[1] if len(sys.argv) > 1 else 'csc4801-teamzzz'
SAMPLE = '\n\nEducation\nBSc in Statistics'
ELEMENT = 'element-6066-11e4-a52e-4f735466cecf'

def from_container(python):
    return subprocess.check_output(['docker', 'exec', CONTAINER, 'python', '-c', python], text=True).strip()

def saved_text():
    code = """import os, sqlite3, json
with sqlite3.connect('file:' + os.environ['DATABASE_PATH'] + '?mode=ro', uri=True) as db:
    print(json.dumps(db.execute("SELECT p.resume_text FROM candidate_profiles p JOIN users u ON p.user_id=u.id WHERE u.username='alice'").fetchone()[0]))"""
    return json.loads(from_container(code)).replace('\r\n', '\n')

def main():
    driver = shutil.which('chromedriver')
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if not driver or not chrome:
        raise RuntimeError('This check requires matching Chrome and ChromeDriver on PATH.')
    print(subprocess.check_output([chrome, '--version'], text=True).strip())
    print(subprocess.check_output([driver, '--version'], text=True).strip())
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    local = build_opener(ProxyHandler({}))
    def call(method, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request('http://127.0.0.1:' + str(port) + path, method=method, data=data,
                      headers={'Content-Type': 'application/json'})
        try:
            with local.open(req, timeout=30) as response:
                return json.load(response)['value']
        except HTTPError as error:
            raise RuntimeError(error.read().decode()[:1200]) from error
    with subprocess.Popen([driver, '--port=' + str(port)], stdout=subprocess.DEVNULL) as process:
        try:
            for attempt in range(50):
                try:
                    if call('GET', '/status')['ready']:
                        break
                except URLError:
                    pass
                time.sleep(0.1)
            caps = {'browserName': 'chrome', 'goog:chromeOptions': {'binary': chrome, 'args': [
                '--headless=new','--disable-background-networking','--no-first-run','--disable-dev-shm-usage']}}
            session = '/session/' + call('POST', '/session', {'capabilities': {'alwaysMatch': caps}})['sessionId']
            def element(css):
                return session + '/element/' + call('POST', session + '/element',
                    {'using': 'css selector', 'value': css})[ELEMENT]
            def click(css):
                call('POST', element(css) + '/click', {})
            def type_text(css, value):
                call('POST', element(css) + '/value', {'text': value})
            def form_value():
                return call('GET', element('textarea[name="resume_text"]') + '/property/value')
            try:
                call('POST', session + '/url', {'url': APP + '/auth/login'})
                type_text('input[name="username"]', 'alice')
                type_text('input[name="password"]', from_container('from recruiting.seed import DEMO_PASSWORD;print(DEMO_PASSWORD)'))
                click('main button[type="submit"]')
                click('nav a[href="/candidate/profile"]')
                click('main a[href*="/candidate/resume/"]')
                field = 'textarea[name="resume_text"]'
                call('POST', element(field) + '/clear', {})
                type_text(field, SAMPLE)
                before = form_value()
                click('main button[type="submit"]')
                first_stored, first_reopened = saved_text(), form_value()
                click('main button[type="submit"]')
                second_stored, second_reopened = saved_text(), form_value()
                result = {'entered_in_browser': before, 'database_after_first_save': first_stored,
                          'editor_after_first_save': first_reopened,
                          'database_after_unchanged_second_save': second_stored,
                          'editor_after_second_save': second_reopened}
                print(json.dumps(result, ensure_ascii=False))
                if (before, first_stored, first_reopened, second_stored, second_reopened) != (
                        SAMPLE, SAMPLE, SAMPLE[1:], SAMPLE[1:], SAMPLE[2:]):
                    raise SystemExit('The proposed loss of one leading newline per save was not verified.')
            finally:
                call('DELETE', session)
        finally:
            process.terminate()
if __name__ == '__main__':
    main()
