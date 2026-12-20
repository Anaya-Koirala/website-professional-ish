from urllib.parse import urlsplit

import nh3

ALLOWED_TAGS = set(nh3.ALLOWED_TAGS) | {
    "video",
    "audio",
    "source",
    "iframe",
    "font",
    "center",
}

ALLOWED_ATTRS = {
    "*": {"style"},
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "width", "height"},
    "iframe": {"src", "width", "height", "allowfullscreen"},
    "audio": {"src", "controls", "loop", "muted"},
    "video": {"src", "controls", "width", "height", "muted", "loop"},
    "source": {"src", "type"},
    "table": {"border"},
}

ALLOWED_CSS = {
    "color",
    "background-color",
    "text-align",
    "text-decoration",
    "font-size",
    "font-weight",
    "font-style",
    "font-family",
    "line-height",
    "width",
    "height",
    "max-width",
    "max-height",
    "padding",
    "border",
    "border-collapse",
    "vertical-align",
}

IFRAME_SANDBOX = "allow-scripts allow-same-origin allow-popups allow-presentation"
OWN_HOSTS = {"koirala.xyz", "www.koirala.xyz", "localhost", "127.0.0.1"}


def _filter_attr(tag: str, attr: str, value: str) -> str | None:
    if attr in ("src", "href"):
        if not value.strip().lower().startswith(("http://", "https://")):
            return None
        host = (urlsplit(value.strip()).hostname or "").rstrip(".")
        if tag == "iframe" and host in OWN_HOSTS:
            return None
    return value


def sanitize(raw_html: str) -> str:
    return nh3.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        clean_content_tags={"script", "style"},
        attributes=ALLOWED_ATTRS,
        attribute_filter=_filter_attr,
        set_tag_attribute_values={"iframe": {"sandbox": IFRAME_SANDBOX}},
        filter_style_properties=ALLOWED_CSS,
        strip_comments=True,
        url_schemes={"http", "https"},
    )
