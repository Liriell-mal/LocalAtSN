"""Ollama adapter restricted to an existing model on IPv4 loopback."""
import http.client
import json
import time
import hashlib
from datetime import datetime, timezone
from .budget import budget


class ModelRequestError(RuntimeError):
    def __init__(self, code, diagnostics):
        super().__init__(code)
        self.diagnostics = diagnostics


def diagnostics(raw, status):
    # Never log a server message: it may echo private prompts or filesystem paths.
    message = raw.decode("utf-8", errors="replace").lower()
    category = "unclassified"
    for label, fragments in (("cuda_initialization", ("shared object initialization failed", "cuda error: initialization error", "cuda initialization failed")),
                             ("memory_allocation", ("out of memory", "failed to allocate")),
                             ("model_loading", ("load failed", "failed to load model", "error loading model", "llama-server process has terminated")),
                             ("context_limit", ("context length", "context window")),
                             ("runner_failure", ("runner", "process exited")),
                             ("invalid_request", ("invalid", "schema"))):
        if any(fragment in message for fragment in fragments):
            category = label; break
    loading = category in {"cuda_initialization", "model_loading"} or any(x in message for x in ("load failed", "failed to load model", "error loading model"))
    return {"http_status": status, "response_bytes": len(raw),
            "response_sha256": hashlib.sha256(raw).hexdigest(),
            "reported_category": category, "failure_phase": "model_initialization" if loading else "undetermined",
            "raw_message_retained": False}


def initialization_failure(error):
    detail = getattr(error, "diagnostics", {})
    return (detail.get("failure_phase") == "model_initialization" or
            detail.get("reported_category") in {"cuda_initialization", "model_loading"} or
            str(error) == "LOCAL_MODEL_INITIALIZATION_FAILED")


class Ollama:
    def __init__(self, model, port=11434, context=8192, timeout=300):
        self.model, self.port, self.context, self.timeout = model, port, context, timeout
        self.calls = []
        self.identity = None
        self.preloaded = False

    def preload(self, attempts=3, backoff=(2, 5)):
        """Load without transcript data. Retry only completed initialization failures."""
        if self.preloaded:
            return
        if attempts not in {1, 2, 3} or len(backoff) < attempts-1:
            raise ValueError("INVALID_LOAD_RETRY_BOUND")
        if self.identity is None:
            self.inspect()
        for attempt in range(attempts):
            if attempt:
                time.sleep(backoff[attempt-1])
            started = time.monotonic()
            row = {"stage": "preload", "attempt": attempt+1, "context": self.context,
                   "started_utc": datetime.now(timezone.utc).isoformat(), "success": False,
                   "backoff_seconds": backoff[attempt-1] if attempt else 0}
            try:
                response = self.request("/api/generate", {"model": self.model, "stream": False,
                    "keep_alive": "5m", "options": {"num_ctx": self.context}})
                resident = [m for m in self.request("/api/ps").get("models", []) if m.get("name") == self.model]
                if not response.get("done") or len(resident) != 1 or resident[0].get("context_length") != self.context:
                    raise ModelRequestError("LOCAL_MODEL_PRELOAD_NOT_READY", {"failure_phase": "model_initialization"})
                row.update(success=True, load_duration=response.get("load_duration"),
                           resident={k: resident[0].get(k) for k in ("name", "digest", "context_length", "size", "size_vram")})
                self.preloaded = True
            except (RuntimeError, ValueError) as error:
                detail = {**getattr(error, "diagnostics", {}), "failure_phase": "model_initialization"}
                row.update(code=str(error) if isinstance(error, ModelRequestError) else type(error).__name__, diagnostics=detail)
                retry = (not detail.get("server_completion_unknown") and
                         detail.get("http_status", 500) >= 500 and attempt+1 < attempts)
                row["retry_scheduled"] = retry
                if not retry:
                    raise ModelRequestError("LOCAL_MODEL_INITIALIZATION_FAILED", detail) from None
            finally:
                row["wall_seconds"] = round(time.monotonic()-started, 4)
                self.calls.append(row)
            if self.preloaded:
                return

    def request(self, path, body=None):
        if path not in {"/api/tags", "/api/version", "/api/ps", "/api/show", "/api/chat", "/api/generate"}:
            raise ValueError("MODEL_API_FORBIDDEN")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
            connection.request("GET" if data is None else "POST", path, data,
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            raw = response.read(16 * 1024 * 1024 + 1)
            if response.status != 200:
                raise ModelRequestError(f"LOCAL_MODEL_HTTP_{response.status}", diagnostics(raw, response.status))
            if len(raw) > 16 * 1024 * 1024:
                raise RuntimeError("LOCAL_MODEL_RESPONSE_TOO_LARGE")
            value = json.loads(raw)
            if "error" in value:
                raise ModelRequestError("LOCAL_MODEL_REQUEST_FAILED", diagnostics(raw, response.status))
            return value
        except TimeoutError:
            raise ModelRequestError("LOCAL_MODEL_TIMEOUT", {"timeout_seconds": self.timeout,
                "server_completion_unknown": True, "automatic_retry": False}) from None
        except (ConnectionError, http.client.HTTPException):
            raise ModelRequestError("LOCAL_MODEL_CONNECTION_FAILED", {"server_completion_unknown": True}) from None
        finally:
            connection.close()

    def installed(self):
        return [m for m in self.request("/api/tags")["models"]
                if not any(x in m["name"].lower() for x in ("cloud", ":remote"))]

    def inspect(self):
        found = [m for m in self.installed() if m["name"] == self.model]
        if len(found) != 1:
            raise ValueError("MODEL_NOT_INSTALLED_LOCALLY")
        details = self.request("/api/show", {"model": self.model})
        if details.get("remote_host") or details.get("remote_model"):
            raise ValueError("REMOTE_MODEL_FORBIDDEN")
        info = details.get("model_info", {})
        self.identity = {**found[0], "runtime": self.request("/api/version")["version"],
                         "capabilities": details.get("capabilities", []),
                         "context_limits": {k: v for k, v in info.items() if k.endswith(".context_length")}}
        return self.identity

    def generate(self, system, prompt, output_tokens=2048, schema=None):
        if self.identity is None:
            self.inspect()
        plan = budget(self.context, system, prompt, output_tokens, schema)
        if not plan["fits"]:
            raise ValueError("CONTEXT_BUDGET_EXCEEDED_NO_TRUNCATION")
        self.preload()
        start = time.monotonic()
        try:
            result = self.request("/api/chat", {"model": self.model, "stream": False,
                "think": False, "format": schema or "json", "keep_alive": "5m",
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "options": {"temperature": 0, "seed": 42, "num_ctx": self.context,
                            "num_predict": output_tokens}})
        except (RuntimeError, ValueError) as error:
            self.calls.append({"stage": "generation", "wall_seconds": round(time.monotonic()-start, 4), "success": False,
                "code": str(error) if isinstance(error, ModelRequestError) else type(error).__name__,
                "diagnostics": getattr(error, "diagnostics", {}), "budget": plan})
            if initialization_failure(error):
                self.preloaded = False
                raise ModelRequestError("LOCAL_MODEL_INITIALIZATION_FAILED", {
                    **getattr(error, "diagnostics", {}), "failure_phase": "model_initialization"}) from None
            raise
        measurement = {"stage": "generation", "wall_seconds": round(time.monotonic() - start, 4),
            "success": False, "budget": plan,
            **{k: result.get(k) for k in ("prompt_eval_count", "eval_count", "load_duration",
                "prompt_eval_duration", "eval_duration", "total_duration", "done_reason")}}
        self.calls.append(measurement)
        if not result.get("done") or result.get("done_reason") == "length":
            measurement['code'] = 'MODEL_OUTPUT_INCOMPLETE'
            raise ValueError("MODEL_OUTPUT_INCOMPLETE")
        content = result.get("message", {}).get("content", "")
        try:
            value = json.loads(content)
        except (ValueError, TypeError):
            measurement['code'] = 'MODEL_OUTPUT_INVALID_JSON'
            raise ValueError("MODEL_OUTPUT_INVALID_JSON") from None
        if not isinstance(value, dict):
            measurement['code'] = 'MODEL_OUTPUT_INVALID_OBJECT'
            raise ValueError("MODEL_OUTPUT_INVALID_OBJECT")
        measurement["success"] = True
        return value

    def unload(self):
        self.preloaded = False
        if self.identity is not None:
            self.request("/api/generate", {"model": self.model, "keep_alive": 0})
