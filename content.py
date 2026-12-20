import re

from flask import Blueprint, abort, render_template

import db
from helpers import is_legacy, is_mobile

bp = Blueprint("content", __name__)

STORAGE_URL = "https://storage.koirala.xyz"
REL_LINK = re.compile(
    r"""\b((?:src|href)=)(["'])(?![a-zA-Z][\w+.-]*:|[/#?])([^"']*)\2"""
)


def _course_num(number: str) -> int:
    m = re.search(r"\d+", number or "")
    return int(m[0]) if m else 0


@bp.route("/courses")
def courses_list():
    courses = db.get_items("courses")
    for c in courses:
        c["dept"] = c["number"].split()[0] if c["number"] else ""
    courses.sort(key=lambda c: (not c["enabled"], -_course_num(c["number"]), c["number"]))
    return render_template(
        "courses.html", courses=courses, legacy=is_legacy(), mobile=is_mobile()
    )


@bp.route("/course/<slug>")
def course_page(slug: str):
    course = db.get_item("courses", "slug", slug)
    if not course or not course["enabled"]:
        abort(404)
    base = f"{STORAGE_URL}/courses/{course['slug']}/"
    body = REL_LINK.sub(lambda m: m[1] + m[2] + base + m[3] + m[2], course["content"])
    return render_template(
        "course.html", course=course, body=body, legacy=is_legacy(), mobile=is_mobile()
    )


@bp.route("/projects")
def projects():
    return render_template(
        "projects.html",
        projects=db.get_items("projects"),
        legacy=is_legacy(),
        mobile=is_mobile(),
    )


@bp.route("/project/<slug>")
def project_demo(slug: str):
    project = db.get_item("projects", "slug", slug)
    if not project or not project["url"]:
        abort(404)
    return render_template("project_demo.html", project=project)
