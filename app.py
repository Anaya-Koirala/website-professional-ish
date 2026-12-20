import os
import re
import secrets
import sqlite3
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug import Response
from werkzeug.security import check_password_hash

import db
import sanitizer

app = Flask(__name__)
app.config["SECRET_KEY"] = secrets.token_hex(64)
db.create_table()


def _verify_key(password: str) -> bool:
    load_dotenv()
    hashed = os.getenv("ADMIN_KEY_HASH")
    if hashed is None:
        return False
    return check_password_hash(hashed, password)


def is_mobile() -> bool:
    ua = request.headers.get("User-Agent", "").lower()
    return any(x in ua for x in ["iphone", "android", "mobile", "ipad"])


def is_legacy() -> bool:
    return session.get("legacy", False)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("manage"))
        return f(*args, **kwargs)

    return decorated


@app.route("/")
def index() -> str:
    mobile = is_mobile()
    legacy = is_legacy()
    if legacy:
        return redirect(url_for("home"))
    return render_template(
        "index.html" if mobile else "desktop.html", mobile=mobile, legacy=legacy
    )


@app.route("/home")
def home():
    return render_template("index.html", mobile=is_mobile(), legacy=is_legacy())


@app.route("/legacy")
def legacy_enter():
    session["legacy"] = True
    return redirect(url_for("home"))


@app.route("/legacy/exit")
def legacy_exit():
    session.pop("legacy", None)
    return redirect(url_for("index"))


@app.route("/writings")
def writings():
    return render_template(
        "writings.html",
        mobile=is_mobile(),
        legacy=is_legacy(),
        content=db.get_all("writings"),
    )


@app.route("/messages")
def messages():
    return render_template(
        "messages.html",
        mobile=is_mobile(),
        legacy=is_legacy(),
        content=db.get_all("messages"),
    )


@app.route("/read/<int:post_id>")
def read(post_id: int) -> str:
    return render_template(
        "read.html",
        mobile=is_mobile(),
        legacy=is_legacy(),
        post=db.get_post("writings", post_id),
    )


@app.route("/contact")
def contact() -> str:
    return render_template("contact.html", legacy=is_legacy(), mobile=is_mobile())


@app.route("/create-messages", methods=["GET", "POST"])
def create_messages() -> Response | str:

    if request.method == "POST":
        username: str = request.form.get("username", "").strip()
        content: str = request.form.get("content", "").strip()
        safe_content = sanitizer.sanitize(content)
        db.create_post("messages", username, safe_content)
        return redirect(url_for("messages"))

    return render_template(
        "create_messages.html", legacy=is_legacy(), mobile=is_mobile()
    )


@app.route("/manage", methods=["GET", "POST"])
def manage():
    if request.method == "POST":
        action: str | None = request.form.get("action")
        if action == "login":
            password: str = request.form.get("password", "")
            if _verify_key(password):
                session["admin"] = True
                return redirect(url_for("manage"))
            return render_template(
                "manage.html", authenticated=False, error="Incorrect password."
            )

    if not session.get("admin"):
        return render_template("manage.html", authenticated=False, error=None)

    if request.method == "POST":
        action: str | None = request.form.get("action")

        if action == "new_writing":
            username: str = request.form.get("username", "").strip()
            content: str = request.form.get("content", "").strip()
            safe_content = sanitizer.sanitize(content)
            db.create_post("writings", username, safe_content)
            return redirect(url_for("manage"))

    return render_template(
        "manage.html",
        authenticated=True,
        messages=db.get_all("messages"),
        writings=db.get_all("writings"),
        courses=db.get_items("courses"),
        projects=db.get_items("projects"),
    )


@app.route("/manage/logout")
def manage_logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


@app.route("/delete/<table>/<int:post_id>", methods=["POST"])
@admin_required
def delete_post(table: str, post_id: int):
    if table not in ("messages", "writings", "courses", "projects"):
        return redirect(url_for("manage"))
    db.delete_post(table, post_id)
    return redirect(url_for("manage"))


@app.route("/manage/edit/<table>/<int:post_id>", methods=["GET", "POST"])
@admin_required
def edit_post(table: str, post_id: int):
    if table not in ("messages", "writings"):
        abort(404)
    post = db.get_post(table, post_id)
    if post is None:
        abort(404)

    error = None
    username, content = post[1], post[3]
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        content = request.form.get("content", "").strip()
        if not username or not content:
            error = "Username and content are required."
        elif len(username) > 30:
            error = "Username must be 30 characters or fewer."
        else:
            db.update_post(table, post_id, username, sanitizer.sanitize(content))
            return redirect(url_for("manage"))

    return render_template(
        "manage_post.html",
        table=table,
        post=post,
        username=username,
        content=content,
        error=error,
    )


STORAGE_URL = "https://storage.koirala.xyz"
# relative src/href values (no scheme, not starting with / # or ?)
REL_LINK = re.compile(
    r"""\b((?:src|href)=)(["'])(?![a-zA-Z][\w+.-]*:|[/#?])([^"']*)\2"""
)
SLUG = re.compile(r"^[a-z0-9_-]+$")


def _course_num(number: str) -> int:
    """First number in a course number: 'CS 111/112' -> 111, 'MATH 342' -> 342."""
    m = re.search(r"\d+", number or "")
    return int(m[0]) if m else 0


@app.route("/courses")
def courses_list():
    courses = db.get_items("courses")
    for c in courses:
        c["dept"] = c["number"].split()[0] if c["number"] else ""
    # enabled first, then by course number (e.g. 342 in "MATH 342") high to low
    courses.sort(key=lambda c: (not c["enabled"], -_course_num(c["number"]), c["number"]))
    return render_template(
        "courses.html", courses=courses, legacy=is_legacy(), mobile=is_mobile()
    )


@app.route("/course/<slug>")
def course_page(slug: str):
    course = db.get_item("courses", "slug", slug)
    if not course or not course["enabled"]:
        abort(404)
    # relative links (e.g. "notes.pdf") point at the course's folder on storage
    base = f"{STORAGE_URL}/courses/{course['slug']}/"
    body = REL_LINK.sub(lambda m: m[1] + m[2] + base + m[3] + m[2], course["content"])
    return render_template(
        "course.html", course=course, body=body, legacy=is_legacy(), mobile=is_mobile()
    )


@app.route("/projects")
def projects():
    return render_template(
        "projects.html",
        projects=db.get_items("projects"),
        legacy=is_legacy(),
        mobile=is_mobile(),
    )


@app.route("/project/<slug>")
def project_demo(slug: str):
    project = db.get_item("projects", "slug", slug)
    if not project or not project["url"]:
        abort(404)
    return render_template("project_demo.html", project=project)


def _url_field(form, field: str, default: str) -> str | None:
    """Blank -> default, typed value -> itself, 'none' checkbox -> None."""
    if form.get(f"{field}_none"):
        return None
    return form.get(field, "").strip() or default


def _item_from_form(kind: str, form) -> dict:
    slug = form.get("slug", "").strip().lower()
    if not SLUG.match(slug):
        raise ValueError("Short name may only contain a-z, 0-9, - and _.")
    if kind == "courses":
        return {
            "slug": slug,
            "number": form.get("number", "").strip(),
            "name": form.get("name", "").strip(),
            "enabled": 1 if form.get("enabled") else 0,
            "content": form.get("content", "").strip(),
        }
    project = {
        "slug": slug,
        "name": slug,
        "description": form.get("description", "").strip(),
        "url": _url_field(form, "url", f"https://{slug}.koirala.xyz"),
        "github": _url_field(form, "github", f"https://github.com/Anaya-Koirala/{slug}"),
        "thumbnail": form.get("thumbnail", "").strip() or None,
    }
    for field in ("url", "github", "thumbnail"):
        if project[field] and not project[field].startswith(("https://", "http://")):
            raise ValueError(f"{field} must start with http:// or https://")
    return project


@app.route("/manage/<kind>/<item_id>", methods=["GET", "POST"])
@admin_required
def manage_item(kind: str, item_id: str):
    if kind not in ("courses", "projects"):
        abort(404)
    if item_id == "new":
        item, num_id = None, None
    else:
        if not item_id.isdigit():
            abort(404)
        num_id = int(item_id)
        item = db.get_item(kind, "id", num_id)
        if item is None:
            abort(404)

    error = None
    if request.method == "POST":
        try:
            data = _item_from_form(kind, request.form)
            db.save_item(kind, data, num_id)
            return redirect(url_for("manage"))
        except ValueError as e:
            error = str(e)
        except sqlite3.IntegrityError:
            error = "That short name is already used."
        item = {**(item or {}), **request.form, "enabled": bool(request.form.get("enabled"))}

    return render_template("manage_item.html", kind=kind, item=item, error=error)


if __name__ == "__main__":
    app.run(debug=True)
