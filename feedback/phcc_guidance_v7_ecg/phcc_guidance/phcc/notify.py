"""Call-staff trigger: the single place where 'a patient needs help' leaves the examination software.

When the patient presses Call staff, Workflow.request_assist() raises an 'assist_requested' event and the
pipeline passes it to AssistNotifier.trigger(). That does ALL of the following, so there is always something
observable, and so you have one obvious place to plug in the real thing later:

  1. adds it to the open-requests list shown on the staff screen  (http://127.0.0.1:8005/staff)
  2. appends it to data/assist_requests.jsonl                      (permanent record)
  3. calls every function registered with register_handler()       (<- plug in a real call system here)
  4. POSTs JSON to Config.assist_webhook_url if one is set         (<- or point this at a real service)
  5. beeps on this computer (Windows) and prints to the console
"""
import json
import threading
import time
import urllib.request

from .config import CONFIG, Config


class AssistNotifier:
    def __init__(self, cfg: Config = CONFIG):
        self.cfg = cfg
        self.handlers = []
        self.requests = {}
        self._n = 0
        self._lock = threading.Lock()

    def register_handler(self, fn):
        """fn(request: dict) is called for every new request. Exceptions in a handler are caught and printed."""
        self.handlers.append(fn)

    def trigger(self, info: dict) -> dict:
        with self._lock:
            self._n += 1
            req = {"id": self._n, "ts": time.time(), "status": "open", **info}
            self.requests[req["id"]] = req
        self._append_log(req)
        print(f"[ASSIST] request {req['id']}: {req.get('exam_title')} / {req.get('step_title')} "
              f"({req.get('state')}) {req.get('message', '')}")
        for fn in list(self.handlers):
            try:
                fn(req)
            except Exception as e:
                print(f"[ASSIST] handler error: {e}")
        if self.cfg.assist_webhook_url:
            threading.Thread(target=self._post, args=(req,), daemon=True).start()
        if self.cfg.assist_beep:
            threading.Thread(target=self._beep, daemon=True).start()
        return req

    def open_requests(self):
        with self._lock:
            return [r for r in self.requests.values() if r["status"] == "open"]

    def acknowledge(self, req_id: int):
        with self._lock:
            r = self.requests.get(req_id)
            if not r or r["status"] != "open":
                return None
            r["status"], r["acknowledged_at"] = "acknowledged", time.time()
        self._append_log(r)
        return r

    # ---- internals -----------------------------------------------------------------------
    def _append_log(self, req):
        try:
            self.cfg.assist_log.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cfg.assist_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(req) + "\n")
        except OSError as e:
            print(f"[ASSIST] could not write log: {e}")

    def _post(self, req):
        try:
            data = json.dumps(req).encode()
            r = urllib.request.Request(self.cfg.assist_webhook_url, data=data,
                                       headers={"Content-Type": "application/json"})
            urllib.request.urlopen(r, timeout=5).read()
        except Exception as e:
            print(f"[ASSIST] webhook failed: {e}")

    @staticmethod
    def _beep():
        try:
            import winsound
            for _ in range(2):
                winsound.Beep(1000, 250)
        except Exception:
            pass
