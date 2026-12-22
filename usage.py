"""Local guardrails, independent of provider quotas."""
from collections import deque
from threading import Lock
from time import monotonic
import os

lock = Lock()
attempts = deque()


def limit(key, default):
    try:
        return max(0,int(os.getenv(key, default)))
    except ValueError:
        return default


def reserve(scan):
    with lock:
        if scan.ai_actions >= limit("TRACEGAP_AI_ACTIONS_PER_SCAN",20):
            return False
        scan.ai_actions += 1
        return True


def outbound():
    with lock:
        now = monotonic()
        while attempts and now-attempts[0]>=60:
            attempts.popleft()
        if len(attempts)>=limit("TRACEGAP_AI_REQUESTS_PER_MINUTE",30):
            return False
        attempts.append(now)
        return True


def record(scan, response):
    data=response.get("usageMetadata") or {}
    with lock:
        scan.ai_responses+=1
        scan.reported_tokens+=int(data.get("totalTokenCount") or 0)
        if not data.get("totalTokenCount"):
            scan.unmetered+=1


def summary(scan):
    with lock:
        return dict(actions=scan.ai_actions,limit=limit("TRACEGAP_AI_ACTIONS_PER_SCAN",20),
                    reportedTokens=scan.reported_tokens,unmetered=scan.unmetered,responses=scan.ai_responses)
