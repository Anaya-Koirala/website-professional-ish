from flask import request, session


def is_mobile() -> bool:
    ua = request.headers.get("User-Agent", "").lower()
    return any(x in ua for x in ["iphone", "android", "mobile", "ipad"])


def is_legacy() -> bool:
    return session.get("legacy", False)
