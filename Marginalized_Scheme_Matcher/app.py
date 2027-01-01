import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, session
from database import (
    init_db, create_user, get_user_by_email, verify_password,
    save_profile, get_profile, match_schemes_for_user,
    get_all_schemes, add_new_scheme, toggle_scheme_status,
    save_user_application, get_user_applications,delete_user_application
)


app = Flask(__name__)
app.secret_key = "marginalized-scheme-matcher-local-key"

init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/schemes")
def browse_schemes():
    all_schemes = get_all_schemes(active_only=False)
    return render_template("browse_schemes.html", schemes=all_schemes)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "error")
            return redirect(url_for("register"))

        if create_user(name, email, password):
            flash("Account created! Please log in.", "success")
            return redirect(url_for("login"))
        else:
            flash("Email already registered.", "error")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_user_by_email(email)

        if user and verify_password(user, password):
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            session["role"] = user["role"]
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    profile, open_matches, closed_matches, near_misses = match_schemes_for_user(session["user_id"])
    all_schemes_count = len(get_all_schemes(active_only=True))
    return render_template(
        "dashboard.html",
        profile=profile,
        matches=open_matches,
        closed_count=len(closed_matches),
        total_schemes=all_schemes_count
    )

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        selected_sector = request.form.get("business_sector", "")
        custom_sector = request.form.get("custom_business_sector", "").strip()
        final_sector = custom_sector if (selected_sector == "Other" and custom_sector) else selected_sector

        data = {
            "state": request.form.get("state"),
            "district": request.form.get("district", "").strip(),
            "area_type": request.form.get("area_type"),
            "gender": request.form.get("gender"),
            "social_category": request.form.get("social_category"),
            "age": int(request.form.get("age", 18)),
            "education": request.form.get("education"),
            "business_sector": final_sector,
            "support_needed": request.form.get("support_needed"),
            "business_idea": request.form.get("business_idea", "").strip(),
            "funding_required": float(request.form.get("funding_required") or 0)
        }
        try:
            save_profile(session["user_id"], data)
            flash("Profile saved! Matching across all government scheme categories...", "success")
            return redirect(url_for("recommendations"))
        except sqlite3.IntegrityError:
            session.clear()
            flash("Session expired. Please log in again.", "error")
            return redirect(url_for("login"))

    existing_profile = get_profile(session["user_id"])
    return render_template("profile.html", profile=existing_profile)

@app.route("/recommendations")
def recommendations():
    if "user_id" not in session:
        return redirect(url_for("login"))

    profile, open_matches, closed_matches, near_misses = match_schemes_for_user(session["user_id"])
    if not profile:
        flash("Please complete your business profile first.", "error")
        return redirect(url_for("profile"))

    return render_template(
        "recommendations.html",
        profile=profile,
        open_matches=open_matches,
        closed_matches=closed_matches,
        near_misses=near_misses
    )

# --- ADMIN ROUTES ---
@app.route("/admin")
def admin_dashboard():
    if session.get("role") != "admin":
        flash("Administrator login required.", "error")
        return redirect(url_for("login"))
    schemes = get_all_schemes(active_only=False)
    return render_template("admin_dashboard.html", schemes=schemes)

@app.route("/admin/add-scheme", methods=["GET", "POST"])
def admin_add_scheme():
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    if request.method == "POST":
        data = {
            "scheme_code": request.form.get("scheme_code", "").strip().upper(),
            "scheme_name": request.form.get("scheme_name", "").strip(),
            "scheme_type": request.form.get("scheme_type"),
            "gov_level": request.form.get("gov_level"),
            "applicable_state": request.form.get("applicable_state"),
            "target_categories": ",".join(request.form.getlist("target_categories")) or "SC,ST,OBC,Minority,General",
            "target_genders": ",".join(request.form.getlist("target_genders")) or "Female,Male,Transgender",
            "min_age": int(request.form.get("min_age", 18)),
            "max_amount": float(request.form.get("max_amount") or 0),
            "benefit_details": request.form.get("benefit_details", "").strip(),
            "description": request.form.get("description", "").strip(),
            "required_documents": request.form.get("required_documents", "").strip(),
            "official_url": request.form.get("official_url", "").strip(),
            "application_status": request.form.get("application_status", "Open"),
            "closing_date": request.form.get("closing_date", "Ongoing").strip() or "Ongoing"
        }
        if add_new_scheme(data):
            flash("New government scheme added successfully!", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Scheme code already exists.", "error")

    return render_template("admin_add_scheme.html")

@app.route("/admin/toggle/<int:scheme_id>", methods=["POST"])
def admin_toggle(scheme_id):
    if session.get("role") != "admin":
        return redirect(url_for("login"))
    toggle_scheme_status(scheme_id)
    flash("Scheme status updated.", "success")
    return redirect(url_for("admin_dashboard"))

# --- DISTRICT HELP CENTER (DIC & e-Sevai) FINDER ---
TN_DIC_OFFICES = {
    "cuddalore": {"office": "District Industries Centre (DIC), Cuddalore", "address": "SIDCO Industrial Estate, Semmandalam, Cuddalore - 607001", "helpline": "04142-290116"},
    "tiruppur": {"office": "District Industries Centre (DIC), Tiruppur", "address": "Kumaran Commercial Complex, Tiruppur - 641601", "helpline": "0421-2240566"},
    "chennai": {"office": "Regional Joint Director of Industries & Commerce, Chennai", "address": "Thiru-Vi-Ka Industrial Estate, Guindy, Chennai - 600032", "helpline": "044-22501621"},
    "coimbatore": {"office": "District Industries Centre (DIC), Coimbatore", "address": "No. 2, Raja Street, Town Hall, Coimbatore - 641001", "helpline": "0422-2397311"},
    "madurai": {"office": "District Industries Centre (DIC), Madurai", "address": "Alagar Kovil Main Road, Tallakulam, Madurai - 625002", "helpline": "0452-2532535"},
    "salem": {"office": "District Industries Centre (DIC), Salem", "address": "Five Roads, Fairlands, Salem - 636004", "helpline": "0427-2448505"},
    "trichy": {"office": "District Industries Centre (DIC), Tiruchirappalli", "address": "Developed Plots Estate, Thuvakudi, Trichy - 620015", "helpline": "0431-2500114"},
    "villupuram": {"office": "District Industries Centre (DIC), Villupuram", "address": "Master Plan Complex, Collectorate Campus, Villupuram - 605602", "helpline": "04146-222436"}
}

@app.route("/applications", methods=["GET", "POST"])
def applications():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        scheme_id = int(request.form.get("scheme_id"))
        status = request.form.get("status", "Documents Ready")
        reference_no = request.form.get("reference_no", "").strip()
        notes = request.form.get("notes", "").strip()

        save_user_application(session["user_id"], scheme_id, status, reference_no, notes)
        flash("Your application progress has been updated!", "success")
        return redirect(url_for("applications"))

    user_apps = get_user_applications(session["user_id"])
    profile = get_profile(session["user_id"])

    dic_info = None
    if profile and profile["district"]:
        dist_key = profile["district"].strip().lower()
        dic_info = TN_DIC_OFFICES.get(dist_key, {
            "office": f"District Industries Centre (DIC) & e-Sevai Maiyam — {profile['district']}",
            "address": f"Collectorate / Industrial Estate Campus, {profile['district']}, {profile['state']}",
            "helpline": "State MSME Toll-Free: 1800-425-5656 / e-Sevai Helpline: 1800-425-6000"
        })

    return render_template("applications.html", applications=user_apps, profile=profile, dic_info=dic_info)


@app.route("/applications/delete/<int:app_id>", methods=["POST"])
def remove_application(app_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    delete_user_application(session["user_id"], app_id)
    flash("Removed from tracker.", "success")
    return redirect(url_for("applications"))

@app.route("/apply-guide/<int:scheme_id>")
def apply_guide(scheme_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    profile = get_profile(session["user_id"])
    if not profile:
        flash("Please complete your entrepreneur profile first.", "error")
        return redirect(url_for("profile"))

    schemes = get_all_schemes(active_only=False)
    selected_scheme = next((s for s in schemes if s["id"] == scheme_id), None)

    if not selected_scheme:
        flash("Scheme not found.", "error")
        return redirect(url_for("recommendations"))

    # Automatically add to user's application tracker at Step 1 if not already tracked
    save_user_application(
        session["user_id"],
        scheme_id,
        status="Documents Ready",
        notes="Opened guided application helper."
    )

    documents = [d.strip() for d in selected_scheme["required_documents"].split(",")]
    return render_template(
        "apply_guide.html",
        profile=profile,
        scheme=selected_scheme,
        documents=documents
    )

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("index"))

@app.route("/project-report/<int:scheme_id>")
def project_report(scheme_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    profile = get_profile(session["user_id"])
    if not profile:
        flash("Please complete your entrepreneur profile first.", "error")
        return redirect(url_for("profile"))

    schemes = get_all_schemes(active_only=False)
    selected_scheme = next((s for s in schemes if s["id"] == scheme_id), None)

    if not selected_scheme:
        flash("Scheme not found.", "error")
        return redirect(url_for("recommendations"))

    # Calculate Smart Financial Breakdown based on Scheme Rules
    project_cost = float(profile["funding_required"] or 0)
    subsidy_rate = 0.0
    if "35%" in selected_scheme["benefit_details"] and profile["area_type"] == "Rural":
        subsidy_rate = 0.35
    elif "35%" in selected_scheme["benefit_details"]:
        subsidy_rate = 0.35 if profile["social_category"] in ("SC", "ST") else 0.25
    elif "25%" in selected_scheme["benefit_details"]:
        subsidy_rate = 0.25

    estimated_subsidy = round(project_cost * subsidy_rate)
    owner_contribution = round(project_cost * 0.05) if subsidy_rate > 0 else 0
    net_loan = max(0, round(project_cost - estimated_subsidy - owner_contribution))

    from datetime import date
    report_data = {
        "date": date.today().strftime("%d %B %Y"),
        "project_cost": int(project_cost),
        "subsidy_percent": int(subsidy_rate * 100),
        "estimated_subsidy": estimated_subsidy,
        "owner_contribution": owner_contribution,
        "net_loan": net_loan,
        "documents": [d.strip() for d in selected_scheme["required_documents"].split(",")]
    }

    return render_template(
        "project_report.html",
        profile=profile,
        scheme=selected_scheme,
        report=report_data
    )


if __name__ == "__main__":
    app.run(debug=True)
