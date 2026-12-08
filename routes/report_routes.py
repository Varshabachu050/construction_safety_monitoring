from flask import Blueprint, abort, request, send_from_directory

import config
from services import report_service

reports = Blueprint("reports", __name__)


@reports.route("/create", methods=["POST"])
def create():
    kind = request.form.get("format")
    if kind not in ("pdf", "csv"):
        abort(404)
    filters = {k: request.form[k] for k in ("id", "video_id", "category") if request.form.get(k)}
    maker = report_service.create_pdf if kind == "pdf" else report_service.create_csv
    return send_from_directory(config.REPORT_DIR, maker(filters), as_attachment=True)


@reports.route("/download/<name>")
def download(name):
    return send_from_directory(config.REPORT_DIR, name, as_attachment=True)
