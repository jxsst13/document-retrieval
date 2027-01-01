"""One way to call a model over HTTP: waits for the rate limit, tries again a bounded number of times, names the reason."""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request


class ModelError(RuntimeError):
    """A model could not be asked. The message is safe to show: it never holds the key."""


class TooLong(ModelError):
    """The request is over the model's input limit."""


def reason(text):
    """What an error reply says, without the JSON around it."""
    try:
        reply = json.loads(text)
        reply = reply[0] if isinstance(reply, list) else reply
        error = reply.get("error", reply)
        text = str(error["message"] if isinstance(error, dict) else error)
    except (ValueError, KeyError, IndexError, AttributeError):
        pass
    return text if len(text) <= 400 else text[:400] + " …"


class Pace:
    """Keeps the tokens sent in any minute under a limit; None means no limit."""

    def __init__(self, per_minute=None):
        self.per_minute, self.sent, self.lock = per_minute, [], threading.Lock()

    def wait(self, tokens):
        """Waits until this many tokens fit. -> an entry to pass to used() when the real number is known."""
        entry = [time.time(), tokens]
        while self.per_minute:
            with self.lock:
                now = time.time()
                self.sent = [e for e in self.sent if now - e[0] < 61]
                if not self.sent or sum(n for _, n in self.sent) + tokens <= self.per_minute:
                    entry[0] = now
                    self.sent.append(entry)
                    break
                pause = self.sent[0][0] + 61 - now
            time.sleep(min(1, max(0.05, pause)))        # look again soon: a reply may show that less was used than estimated
        return entry

    def used(self, entry, tokens):
        with self.lock:
            entry[1] = tokens


def post(url, body, headers, *, tries=5, timeout=180):
    data = json.dumps(body).encode()
    for attempt in range(1, tries + 1):
        try:
            request = urllib.request.Request(url, data, {"Content-Type": "application/json", **headers})
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as error:
            text = error.read().decode(errors="replace")[:20_000]
            if error.code == 413 or error.code in (400, 422) and re.search(r"too (long|large|many tokens)|context (length|window)|max\w* .{0,40}tokens|token limit", text, re.I):
                raise TooLong(f"HTTP {error.code}: {reason(text)}") from None
            if error.code == 429 and re.search(r"per ?day", text, re.I):         # waiting a minute does not help
                raise ModelError(f"the daily limit of this model is used up: {reason(text)}") from None
            if error.code not in (408, 429, 500, 502, 503, 504, 529) or attempt == tries:
                raise ModelError(f"HTTP {error.code}: {reason(text)}") from None
            named = re.search(r"retry in ([\d.]+)s", text)          # Google says it in the text, others in a header
            after = error.headers.get("Retry-After", "") or (named.group(1).rstrip(".") if named else "")
            time.sleep(min(60, float(after) + 1) if re.fullmatch(r"\d+(\.\d+)?", after) else min(60, 2 ** attempt * 2))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt == tries:
                raise ModelError(f"no connection to {url.split('/')[2]}: {error}") from None
            time.sleep(2 * attempt)
        except ValueError:
            raise ModelError("the reply is not JSON") from None
