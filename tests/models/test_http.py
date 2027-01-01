"""One request over HTTP: rate limit, repeats and named errors."""
import io
import urllib.error

from docretrieval.models import http
from docretrieval.models.http import ModelError, TooLong
from helpers import raises


def test_http_errors(monkeypatch):
    calls = []

    def fail(code, text):
        def urlopen(request, timeout):
            calls.append(code)
            raise urllib.error.HTTPError(request.full_url, code, "", {}, io.BytesIO(text))
        return urlopen
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    for code, text, kind, times in ((429, b"slow down", ModelError, 3), (400, b"exceeds maximum context length", TooLong, 1), (401, b"bad key", ModelError, 1)):
        calls.clear()
        monkeypatch.setattr(http.urllib.request, "urlopen", fail(code, text))
        assert str(code) in raises(kind, lambda: http.post("https://x/y", {}, {}, tries=3)) and len(calls) == times


def test_pace_uses_the_real_size_once_known(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(http.time, "time", lambda: now[0])
    monkeypatch.setattr(http.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    pace = http.Pace(100)
    first = pace.wait(60)
    pace.used(first, 40)
    pace.wait(60)
    assert now[0] == 1000                       # 40 + 60 fit
    pace.wait(60)
    assert 1061 <= now[0] < 1063                # the third has to wait for the first two to leave the minute
