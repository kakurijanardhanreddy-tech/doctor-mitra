"""Stops one computer from flooding the public forms."""
from django.core.cache import cache


def too_many(request, name, limit=5, seconds=600):
    key = f"rate:{name}:{request.META.get('REMOTE_ADDR', '')}"
    cache.add(key, 0, seconds)
    try:
        return cache.incr(key) > limit
    except ValueError:  # expired between the two lines
        return False
