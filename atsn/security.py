"""Process-local guards; not a firewall for native libraries or Ollama."""
import os
import sys


def network_guard(event, args):
    if event in {"socket.connect", "socket.sendto"}:
        address = args[-1]
        if not isinstance(address, tuple) or address[0] not in {"127.0.0.1", "::1"}:
            raise PermissionError("EXTERNAL_NETWORK_DISABLED")
    if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
        if args[0] not in {None, "127.0.0.1", "::1", "localhost"}:
            raise PermissionError("EXTERNAL_DNS_DISABLED")


def offline():
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                "HF_HUB_DISABLE_XET", "DO_NOT_TRACK", "PYTHONDONTWRITEBYTECODE"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.addaudithook(network_guard)
