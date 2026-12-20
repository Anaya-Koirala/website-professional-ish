"""Sanitize user-submitted HTML (message board + writings).

Sanitized HTML is rendered on pages that share an origin with the desktop and
/manage, so anything that slips through can act as the site. Beyond stripping
scripts, this blocks page-covering overlays (CSS filter), same-site framing,
relative-URL GET requests (e.g. <img src="/manage/logout">) and sandbox escapes.
"""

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

# Layout-safe CSS only: nothing that can position, layer, hide or overlap content
# (no position/z-index/top/left/transform/opacity/margin/background shorthand+url()).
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

# Embedded pages may run their own scripts but cannot navigate the parent page.
IFRAME_SANDBOX = "allow-scripts allow-same-origin allow-popups allow-presentation"
OWN_HOSTS = {"koirala.xyz", "www.koirala.xyz", "localhost", "127.0.0.1"}


def _filter_attr(tag: str, attr: str, value: str) -> str | None:
    if attr in ("src", "href"):
        # Absolute http(s) only: relative URLs would fire requests at this site.
        if not value.strip().lower().startswith(("http://", "https://")):
            return None
        # Never frame this site itself (clickjacking /manage, sandbox escape).
        # hostname is already lowercased; strip the trailing dot ("koirala.xyz.").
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
