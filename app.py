"""Flask entry point: routes + authentication only. Research logic lives in analysis/."""
import json, logging
from flask import (Flask, render_template, redirect, url_for, request, flash, abort,
                   send_from_directory, session)
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config, BASE_DIR
from models import db, User
from forms import RegisterForm, LoginForm
from analysis import run_pipeline, PipelineError
from analysis.topic_config import TOPIC

logging.basicConfig(level=logging.INFO)
app = Flask(__name__, instance_relative_config=True)
app.config.from_object(Config)
(BASE_DIR / "instance").mkdir(exist_ok=True)

db.init_app(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to open the research dashboard."
login_manager.login_message_category = "warning"

with app.app_context():
    db.create_all()          # creates an EMPTY account database on first run


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.template_filter("fmt")
def fmt(v, nd=2):
    return "n/a" if v is None else f"{v:.{nd}f}"


def load_results():
    p = Config.OUTPUT_DIR / "tables" / "results.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else None


# ---------------- public pages ----------------
@app.route("/")
def home():
    return render_template("home.html", t=TOPIC)


@app.route("/about")
def about():
    return render_template("about.html", t=TOPIC)


# ---------------- authentication ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(email=form.email.data.strip().lower(),
                    password=generate_password_hash(form.password.data))
        db.session.add(user)
        db.session.commit()
        flash("Registration successful! Please sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            session.permanent = True
            flash("Signed in successfully.", "success")
            return redirect(safe_next(request.args.get("next")) or url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])          # POST + CSRF token (state-changing)
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    return render_template("signed_out.html")


# ---------------- protected research views ----------------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", r=load_results(), t=TOPIC)


@app.route("/data")
@login_required
def data_view():
    return render_template("data.html", r=load_results(), t=TOPIC)


@app.route("/run-analysis", methods=["POST"])
@login_required
def run_analysis_route():
    try:
        run_pipeline(TOPIC, BASE_DIR)
        flash("Analysis regenerated from the approved dataset.", "success")
    except PipelineError as e:                    # expected, readable errors
        app.logger.warning("Pipeline error: %s", e)
        flash(f"Analysis could not run: {e}", "error")
    except Exception:                             # unexpected: log details, show generic message
        app.logger.exception("Unexpected pipeline failure")
        flash("Unexpected error while running the analysis. Details were written to the server log.", "error")
    return redirect(request.referrer if request.referrer and request.referrer.startswith(request.host_url)
                    else url_for("dashboard"))


@app.route("/outputs/<kind>/<path:filename>")
@login_required
def protected_output(kind, filename):
    if kind not in ("static", "animations", "tables"):
        abort(404)
    return send_from_directory(Config.OUTPUT_DIR / kind, filename)


# ---------------- error handlers ----------------
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


@app.errorhandler(CSRFError)
def csrf_error(e):
    flash("Your form expired or was invalid. Please try again.", "warning")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)
