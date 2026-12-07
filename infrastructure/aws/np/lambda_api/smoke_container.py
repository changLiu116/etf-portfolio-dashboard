"""Exercise the Lambda container through its local runtime emulator."""

from __future__ import annotations

import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


ENDPOINT = "http://127.0.0.1:9000/2015-03-31/functions/function/invocations"


def invoke(path: str, authorization: str | None = None) -> dict:
    headers = {"host": "localhost"}
    if authorization is not None:
        headers["authorization"] = authorization
    event = {
        "version": "2.0", "routeKey": "$default", "rawPath": path,
        "rawQueryString": "", "headers": headers,
        "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1", "userAgent": "smoke"}, "stage": "$default"},
        "isBase64Encoded": False,
    }
    request = Request(ENDPOINT, data=json.dumps(event).encode(), headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def main() -> None:
    for attempt in range(20):
        try:
            health = invoke("/health")
            break
        except URLError:
            if attempt == 19:
                raise
            time.sleep(1)
    if health.get("statusCode") != 200 or json.loads(health.get("body", "{}")) != {"status": "ok"}:
        raise RuntimeError(f"Lambda health smoke failed: {health.get('statusCode')}")
    if invoke("/me").get("statusCode") != 401:
        raise RuntimeError("Unauthenticated account request was not rejected")
    if invoke("/me", "Bearer malformed-token").get("statusCode") != 401:
        raise RuntimeError("Malformed access token was not rejected")
    print("Lambda container smoke passed: /health 200, /me 401 without or with malformed token")


if __name__ == "__main__":
    main()
