"""Wait for the complete local web/database runtime before seed or tests."""
import time
import urllib.error
import urllib.request


def main():
    deadline = time.monotonic() + 60
    last_error = 'not ready'
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen('http://127.0.0.1:8080/health/', timeout=2) as response:
                if response.status == 200:
                    print(response.read().decode())
                    return 0
        except (OSError, urllib.error.URLError) as error:
            last_error = str(error)
        time.sleep(1)
    print(f'Runtime did not become ready within 60 seconds: {last_error}')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
