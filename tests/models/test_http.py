"""One request over HTTP: rate limit, repeats and named errors."""
import io
import urllib.error

from groundeddraft.models import http
from groundeddraft.models.http import ModelError, TooLong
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


def test_what_it_waits_for_and_what_it_does_not(monkeypatch):
    waited, replies = [], []

    def urlopen(request, timeout):
        reply = replies.pop(0)
        if isinstance(reply, bytes):
            return io.BytesIO(reply)
        raise reply if isinstance(reply, OSError) else urllib.error.HTTPError("https://x/y", 429, "", reply[1], io.BytesIO(reply[0]))
    monkeypatch.setattr(http.time, "sleep", waited.append)
    monkeypatch.setattr(http.urllib.request, "urlopen", urlopen)
    ask = lambda: http.post("https://host.example/y", {}, {"api-key": "secret"}, tries=3)
    replies[:] = [(b"", {"Retry-After": "7"}), (b"Please retry in 2.5s.", {}), b'{"a": 1}']
    assert ask() == {"a": 1} and waited == [8, 3.5]                     # as long as the service asks for, and a second more
    replies[:] = [(b"Limit: 100 requests per day", {})]
    assert "daily limit" in raises(ModelError, ask) and len(waited) == 2
    replies[:] = [urllib.error.URLError("refused")] * 3
    told = raises(ModelError, ask)
    assert "no connection to host.example" in told and "secret" not in told and not replies
    replies[:] = [b"<html>"]
    assert "not JSON" in raises(ModelError, ask)


def test_an_error_is_told_in_the_words_of_the_service():
    assert http.reason('{"error": {"code": 503, "message": "The model is overloaded."}}') == "The model is overloaded." == http.reason('[{"error": {"message": "The model is overloaded."}}]')
    assert http.reason("bad gateway") == "bad gateway" and len(http.reason("x" * 5000)) < 420
