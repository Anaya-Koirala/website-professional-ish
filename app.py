import os
import secrets

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug import Response

import admin
import content
import db
import sanitizer
from helpers import is_legacy, is_mobile

app = Flask(__name__)
app.config["SECRET_KEY"] = secrets.token_hex(64)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.register_blueprint(content.bp)
app.register_blueprint(admin.bp)
db.create_table()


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


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
