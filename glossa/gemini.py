"""Google Gemini client: a slow or failed model is backed up by the next one."""
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import requests

API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
MODELS = {"fast": "gemini-3.1-flash-lite", "smart": "gemini-3-flash-preview"}
SPARE = "gemini-flash-lite-latest"  # tried when both main models are down
BACKUP_AFTER = {"fast": 2.0, "smart": 3.0}  # start the next model if the chosen one is this slow
DEADLINE = 25  # seconds to keep trying before showing an error
NEXT_AFTER = 2.5  # start one more after this long
RETRY_PAUSE = 0.7  # when every running request has failed
MAX_TRIES = 8


class BadKey(Exception):
    pass


class Blocked(Exception):
    pass


def is_bad_key(resp):
    if resp.status_code == 401:
        return True
    return resp.status_code in (400, 403) and ("API_KEY_INVALID" in resp.text or "API key" in resp.text)


def retry_delay(resp):
    """Seconds Google asks to wait after a quota error."""
    try:
        for detail in resp.json()["error"].get("details", []):
            if "retryDelay" in detail:
                return float(detail["retryDelay"].rstrip("s"))
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return 60


def out_of_quota(errors, models):
    """Every model has just answered 429, so asking again right away is pointless."""
    codes = [getattr(getattr(e, "response", None), "status_code", None) for e in errors]
    return len(codes) == len(models) and set(codes) == {429}


def explain(error):
    """A short message for the window instead of a raw error."""
    code = getattr(getattr(error, "response", None), "status_code", None)
    if isinstance(error, BadKey):
        return "Gemini did not accept the API key. Check it in Settings."
    if isinstance(error, Blocked):
        return "Gemini declined to process this text."
    if code == 429:
        return "Your Gemini quota is used up on every model for now. Try again a little later."
    if code == 403:
        return "Gemini refused access (403). Check that your key and region allow the Gemini API."
    if code == 404:
        return "Google no longer offers the models this version uses. Check for a Glossa update."
    if (code and code >= 500) or isinstance(error, requests.Timeout):
        return "Gemini is overloaded and did not answer. Try again in a minute."
    if isinstance(error, requests.ConnectionError):
        return "Can't reach Gemini. Check your internet connection or VPN."
    return "Gemini returned an incomplete answer. Try again."


class Gemini:
    def __init__(self, get_key, api_url=API_URL):
        self.get_key = get_key
        self.api_url = api_url
        self.resting = {}  # model -> time until which it goes last in line
        self.pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="gemini")
        self.http = requests.Session()
        self.http.mount("https://", requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=8))

    def _rest(self, model, seconds):
        self.resting[model] = time.time() + seconds

    def _call(self, model, key, system, user, read_timeout):
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"parts": [{"text": user}]}]}
        if model == MODELS["smart"]:
            body["generationConfig"] = {"thinkingConfig": {"thinkingLevel": "MINIMAL"}}
        try:
            resp = self.http.post(f"{self.api_url}/{model}:generateContent", json=body,
                                  timeout=(4, read_timeout), headers={"x-goog-api-key": key})
        except requests.RequestException:
            self._rest(model, 15)
            raise
        if is_bad_key(resp):
            raise BadKey()
        if resp.status_code == 429:
            self._rest(model, min(max(retry_delay(resp), 10), 6 * 3600))
        elif resp.status_code == 404:
            self._rest(model, 3600)
        elif resp.status_code >= 500:
            self._rest(model, 30)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("candidates"):
            raise Blocked()
        candidate = data["candidates"][0]
        reason = candidate.get("finishReason")
        if reason in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "RECITATION"):
            raise Blocked()
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        if not text or reason not in (None, "STOP"):
            raise RuntimeError(f"incomplete answer: {reason}")
        return text

    def ask(self, system, user, which="fast"):
        """Returns (text, error message); one of them is None."""
        key = self.get_key()
        if not key:
            return None, "Add your Gemini API key in Settings first."
        other = "fast" if which == "smart" else "smart"
        t0 = time.time()
        order = [MODELS[which], MODELS[other], SPARE]
        order.sort(key=lambda m: self.resting.get(m, 0) > t0)  # resting models go last
        read_timeout = min(60, 10 + len(user) / 150)  # long texts take longer to write
        deadline = max(DEADLINE, read_timeout + 5)
        jobs, last, next_at = [], None, t0
        while time.time() - t0 < deadline:
            if time.time() >= next_at and len(jobs) < MAX_TRIES:
                model = order[len(jobs) % len(order)]
                jobs.append(self.pool.submit(self._call, model, key, system, user, read_timeout))
                next_at = time.time() + (BACKUP_AFTER[which] if len(jobs) == 1 else NEXT_AFTER)
            for job in jobs:
                if job.done():
                    if job.exception() is None:
                        return job.result(), None
                    last = job.exception()
                    if isinstance(last, (BadKey, Blocked)):  # another try would not help
                        return None, explain(last)
            pending = [job for job in jobs if not job.done()]
            if not pending:
                if len(jobs) >= MAX_TRIES or out_of_quota([job.exception() for job in jobs[-len(order):]], order):
                    break
                next_at = min(next_at, time.time() + RETRY_PAUSE)
            # With no tries left there is nothing to start: just wait for the running ones.
            pause = 0.5 if len(jobs) >= MAX_TRIES else max(0.05, next_at - time.time())
            if pending:
                wait(pending, timeout=pause, return_when=FIRST_COMPLETED)
            else:
                time.sleep(pause)
        return None, explain(last or requests.Timeout())
