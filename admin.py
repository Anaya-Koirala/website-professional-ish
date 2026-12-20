import os
import re
import secrets
import sqlite3
from functools import wraps

from dotenv import load_dotenv
from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import db
import sanitizer

bp = Blueprint("admin", __name__)

SLUG = re.compile(r"^[a-z0-9_-]+$")


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    return session["csrf"]


@bp.app_context_processor
def inject_csrf_token():
    return {"csrf_token": csrf_token}


@bp.before_request
def check_csrf():
    if request.method != "POST":
        return
    expected = session.get("csrf", "")
    sent = request.form.get("csrf_token", "")
    if not expected or not secrets.compare_digest(sent, expected):
        abort(400)


def _verify_key(password: str) -> bool:
    load_dotenv()
    hashed = os.getenv("ADMIN_KEY_HASH")
    if hashed is None:
        return False
    return check_password_hash(hashed, password)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin.manage"))
        return f(*args, **kwargs)

    return decorated


@bp.route("/manage", methods=["GET", "POST"])
def manage():
    if request.method == "POST":
        action: str | None = request.form.get("action")
        if action == "login":
            password: str = request.form.get("password", "")
            if _verify_key(password):
                session["admin"] = True
                return redirect(url_for("admin.manage"))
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
            return redirect(url_for("admin.manage"))

    return render_template(
        "manage.html",
        authenticated=True,
        messages=db.get_all("messages"),
        writings=db.get_all("writings"),
        courses=db.get_items("courses"),
        projects=db.get_items("projects"),
    )


@bp.route("/manage/logout")
def manage_logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


@bp.route("/delete/<table>/<int:post_id>", methods=["POST"])
@admin_required
def delete_post(table: str, post_id: int):
    if table not in ("messages", "writings", "courses", "projects"):
        return redirect(url_for("admin.manage"))
    db.delete_post(table, post_id)
    return redirect(url_for("admin.manage"))


@bp.route("/manage/edit/<table>/<int:post_id>", methods=["GET", "POST"])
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
            return redirect(url_for("admin.manage"))

    return render_template(
        "manage_post.html",
        table=table,
        post=post,
        username=username,
        content=content,
        error=error,
    )


def _url_field(form, field: str, default: str) -> str | None:
    if form.get(f"{field}_none"):
        return None
    return form.get(field, "").strip() or default


def course_slug(number: str) -> str:
    """'CS 201' -> 'cs201'."""
    return re.sub(r"\s+", "", number.lower())


def _item_from_form(kind: str, form) -> dict:
    if kind == "courses":
        number = form.get("number", "").strip()
        slug = course_slug(number)
        if not SLUG.match(slug):
            raise ValueError("Course number may only contain letters, digits, spaces, - and _.")
        return {
            "slug": slug,
            "number": number,
            "name": form.get("name", "").strip(),
            "enabled": 1 if form.get("enabled") else 0,
            "content": form.get("content", "").strip(),
        }
    slug = form.get("slug", "").strip().lower()
    if not SLUG.match(slug):
        raise ValueError("Short name may only contain a-z, 0-9, - and _.")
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


@bp.route("/manage/<kind>/<item_id>", methods=["GET", "POST"])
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
            return redirect(url_for("admin.manage"))
        except ValueError as e:
            error = str(e)
        except sqlite3.IntegrityError:
            error = (
                "A course with that number already exists."
                if kind == "courses"
                else "That short name is already used."
            )
        item = {**(item or {}), **request.form, "enabled": bool(request.form.get("enabled"))}

    return render_template("manage_item.html", kind=kind, item=item, error=error)
