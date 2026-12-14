"""
Per-organization cache keys for the task analytics dashboard.

Each organization's analytics key contains a version number. Any change to
a task or project in that organization bumps the version, so the next
dashboard request recomputes the stats; old entries expire on their own.
"""
import time

from django.core.cache import cache


def _version_key(org_id):
    return f'org:{org_id}:task_analytics:version'


def _new_version():
    # Milliseconds since the epoch, so a version lost from Redis never
    # restarts at a number that old cached entries already use.
    return int(time.time() * 1000)


def analytics_cache_key(org_id):
    key = _version_key(org_id)
    version = cache.get(key)
    if version is None:
        cache.add(key, _new_version(), timeout=None)
        version = cache.get(key)
    return f'org:{org_id}:task_analytics:v{version}'


def invalidate_org_analytics(org_id):
    try:
        cache.incr(_version_key(org_id))
    except ValueError:
        cache.set(_version_key(org_id), _new_version(), timeout=None)
