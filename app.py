import os
from datetime import date, datetime
from decimal import Decimal
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")
database_url = os.environ.get("DATABASE_URL", "sqlite:///crm.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), default="")
    phone = db.Column(db.String(40), default="")
    company = db.Column(db.String(120), default="")
    created_at = db.Column(db.Date, default=date.today)


class Lead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), default="")
    source = db.Column(db.String(80), default="Website")
    status = db.Column(db.String(30), default="New")
    follow_up = db.Column(db.Date, nullable=True)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=True)
    status = db.Column(db.String(30), default="Planning")
    deadline = db.Column(db.Date, nullable=True)
    budget = db.Column(db.Numeric(12, 2), default=0)
    client = db.relationship("Client", backref="projects")


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    payment_date = db.Column(db.Date, default=date.today)
    note = db.Column(db.String(200), default="")
    client = db.relationship("Client", backref="payments")


with app.app_context():
    db.create_all()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def parse_date(value):
    return datetime.strptime(value, "%Y-%m-%d").date() if value else None


@app.route("/register", methods=["GET", "POST"])
def register():
    # This CRM is configured for one workspace owner. Existing CRM records remain unchanged.
    if User.query.first():
        flash("The owner account already exists. Please log in.", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not full_name or not email or len(password) < 8:
            flash("Enter your name, a valid email, and a password of at least 8 characters.", "danger")
        else:
            user = User(
                full_name=full_name,
                email=email,
                password_hash=generate_password_hash(password)
            )
            db.session.add(user)
            db.session.commit()
            flash("Owner account created. Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session["user_id"] = user.id
            session["user_name"] = user.full_name
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    clients = Client.query.count()
    leads = Lead.query.count()
    active_projects = Project.query.filter(Project.status != "Completed").count()
    completed_projects = Project.query.filter_by(status="Completed").count()
    revenue = db.session.query(db.func.coalesce(db.func.sum(Payment.amount), 0)).scalar()
    pending = db.session.query(
        db.func.coalesce(db.func.sum(Project.budget), 0)
    ).scalar() - revenue
    recent_projects = Project.query.order_by(Project.id.desc()).limit(5).all()
    return render_template("dashboard.html", clients=clients, leads=leads,
        active_projects=active_projects, completed_projects=completed_projects,
        revenue=revenue, pending=max(pending, 0), recent_projects=recent_projects)


@app.route("/clients", methods=["GET", "POST"])
@login_required
def clients():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Client name is required.", "danger")
        else:
            db.session.add(Client(name=name, email=request.form.get("email", "").strip(),
                phone=request.form.get("phone", "").strip(),
                company=request.form.get("company", "").strip()))
            db.session.commit()
            flash("Client added successfully.", "success")
        return redirect(url_for("clients"))
    search = request.args.get("q", "").strip()
    query = Client.query
    if search:
        query = query.filter(db.or_(Client.name.ilike(f"%{search}%"),
                                    Client.company.ilike(f"%{search}%")))
    return render_template("clients.html", clients=query.order_by(Client.id.desc()).all())


@app.route("/clients/delete/<int:client_id>", methods=["POST"])
@login_required
def delete_client(client_id):
    client = Client.query.get_or_404(client_id)
    Project.query.filter_by(client_id=client.id).update({"client_id": None})
    Payment.query.filter_by(client_id=client.id).update({"client_id": None})
    db.session.delete(client)
    db.session.commit()
    flash("Client deleted.", "success")
    return redirect(url_for("clients"))


@app.route("/leads", methods=["GET", "POST"])
@login_required
def leads():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Lead name is required.", "danger")
        else:
            db.session.add(Lead(name=name, email=request.form.get("email", "").strip(),
                source=request.form.get("source", "Website"),
                status=request.form.get("status", "New"),
                follow_up=parse_date(request.form.get("follow_up"))))
            db.session.commit()
            flash("Lead added successfully.", "success")
        return redirect(url_for("leads"))
    return render_template("leads.html", leads=Lead.query.order_by(Lead.id.desc()).all())


@app.route("/leads/update/<int:lead_id>", methods=["POST"])
@login_required
def update_lead(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    lead.status = request.form.get("status", lead.status)
    db.session.commit()
    flash("Lead status updated.", "success")
    return redirect(url_for("leads"))


@app.route("/leads/delete/<int:lead_id>", methods=["POST"])
@login_required
def delete_lead(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    db.session.delete(lead)
    db.session.commit()
    flash("Lead deleted.", "success")
    return redirect(url_for("leads"))


@app.route("/projects", methods=["GET", "POST"])
@login_required
def projects():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Project title is required.", "danger")
        else:
            db.session.add(Project(title=title,
                client_id=request.form.get("client_id") or None,
                status=request.form.get("status", "Planning"),
                deadline=parse_date(request.form.get("deadline")),
                budget=Decimal(request.form.get("budget") or "0")))
            db.session.commit()
            flash("Project added successfully.", "success")
        return redirect(url_for("projects"))
    return render_template("projects.html",
        projects=Project.query.order_by(Project.id.desc()).all(),
        clients=Client.query.order_by(Client.name).all())


@app.route("/projects/update/<int:project_id>", methods=["POST"])
@login_required
def update_project(project_id):
    project = Project.query.get_or_404(project_id)
    project.status = request.form.get("status", project.status)
    db.session.commit()
    flash("Project status updated.", "success")
    return redirect(url_for("projects"))


@app.route("/projects/delete/<int:project_id>", methods=["POST"])
@login_required
def delete_project(project_id):
    project = Project.query.get_or_404(project_id)
    db.session.delete(project)
    db.session.commit()
    flash("Project deleted.", "success")
    return redirect(url_for("projects"))


@app.route("/payments", methods=["GET", "POST"])
@login_required
def payments():
    if request.method == "POST":
        try:
            amount = Decimal(request.form.get("amount", "0"))
            if amount <= 0:
                raise ValueError
            db.session.add(Payment(client_id=request.form.get("client_id") or None,
                amount=amount, payment_date=parse_date(request.form.get("payment_date")) or date.today(),
                note=request.form.get("note", "").strip()))
            db.session.commit()
            flash("Payment recorded.", "success")
        except Exception:
            db.session.rollback()
            flash("Enter a valid payment amount.", "danger")
        return redirect(url_for("payments"))
    total = db.session.query(db.func.coalesce(db.func.sum(Payment.amount), 0)).scalar()
    return render_template("payments.html", payments=Payment.query.order_by(Payment.id.desc()).all(),
        clients=Client.query.order_by(Client.name).all(), total=total, now=date.today().isoformat())


@app.route("/payments/delete/<int:payment_id>", methods=["POST"])
@login_required
def delete_payment(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    db.session.delete(payment)
    db.session.commit()
    flash("Payment deleted.", "success")
    return redirect(url_for("payments"))


@app.route("/search")
@login_required
def search():
    term = request.args.get("q", "").strip()
    clients = []
    leads = []
    projects = []
    payments = []

    if term:
        pattern = f"%{term}%"
        clients = Client.query.filter(db.or_(
            Client.name.ilike(pattern),
            Client.email.ilike(pattern),
            Client.phone.ilike(pattern),
            Client.company.ilike(pattern)
        )).order_by(Client.id.desc()).limit(50).all()

        leads = Lead.query.filter(db.or_(
            Lead.name.ilike(pattern),
            Lead.email.ilike(pattern),
            Lead.source.ilike(pattern),
            Lead.status.ilike(pattern)
        )).order_by(Lead.id.desc()).limit(50).all()

        projects = Project.query.outerjoin(Client).filter(db.or_(
            Project.title.ilike(pattern),
            Project.status.ilike(pattern),
            Client.name.ilike(pattern)
        )).order_by(Project.id.desc()).limit(50).all()

        payments = Payment.query.outerjoin(Client).filter(db.or_(
            Payment.note.ilike(pattern),
            Client.name.ilike(pattern)
        )).order_by(Payment.id.desc()).limit(50).all()

    total_results = len(clients) + len(leads) + len(projects) + len(payments)
    return render_template(
        "search.html",
        term=term,
        clients=clients,
        leads=leads,
        projects=projects,
        payments=payments,
        total_results=total_results
    )


if __name__ == "__main__":
    app.run(debug=True)
