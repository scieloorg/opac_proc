from flask import Blueprint, abort, current_app, flash, redirect, render_template, url_for
from flask_login import current_user
from flask_wtf import FlaskForm
from redis import Redis
from wtforms import HiddenField

from opac_proc.core.scilista import TERMINAL, current_run, submit

panel = Blueprint("scilista", __name__, url_prefix="/scilista")
MAX_BYTES = 1024 * 1024


class StartForm(FlaskForm):
    previous = HiddenField()


def allowed():
    return (current_app.config["SCILISTA_ENABLED"] and current_user.is_authenticated
            and current_user.active
            and current_user.get_id() in current_app.config["SCILISTA_OPERATORS"])


@panel.app_context_processor
def menu():
    return {"can_process_scilista": allowed}


@panel.before_request
def authorize():
    if not current_app.config["SCILISTA_ENABLED"]:
        abort(404)
    if not allowed():
        abort(403)


@panel.get("/")
def index():
    cfg = current_app.config
    previous, job = current_run(Redis(**cfg["REDIS_SETTINGS"]), cfg["OPAC_PROC_COLLECTION"])
    status = job.get_status() if job else None
    form = StartForm(previous=previous)
    return render_template("scilista.html", form=form, job=job, status=status,
                           active=job and status not in TERMINAL)


@panel.post("/start")
def start():
    form = StartForm()
    if not form.validate_on_submit():
        abort(400)
    cfg = current_app.config
    try:
        with open(cfg["SCILISTA_FILE"], "rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or not data.strip():
            raise ValueError
        snapshot = data.decode("utf-8-sig")
    except (OSError, ValueError):
        abort(422, description="Arquivo scilista indisponível, vazio ou inválido.")
    created = submit(Redis(**cfg["REDIS_SETTINGS"]), cfg["OPAC_PROC_COLLECTION"],
                     form.previous.data or "", current_user.get_id(), snapshot)
    flash("Lote enviado." if created else "O lote atual já foi solicitado.")
    return redirect(url_for("scilista.index"), code=303)
