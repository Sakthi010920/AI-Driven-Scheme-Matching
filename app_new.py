
from functools import wraps
from bs4 import BeautifulSoup
import argostranslate.translate

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    jsonify
)

from database import (
    create_tables,
    create_user,
    get_user_by_email,
    verify_password,
    get_db_connection,
    generate_scheme_recommendations,
    get_entrepreneur_profile,
    save_entrepreneur_profile
)

app = Flask(__name__)

app.config["SECRET_KEY"] = "schemeconnect-ai-secret-key"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

create_tables()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        if get_user_by_email(email):
            flash("This email is already registered.", "error")
            return redirect(url_for("register"))

        create_user(name, email, password)

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = get_user_by_email(email)

        if not user or not verify_password(user, password):
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]

        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))

        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    return render_template("dashboard.html")


@app.route("/admin")
def admin_dashboard():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        scheme_count = connection.execute(
            "SELECT COUNT(*) FROM schemes WHERE is_active = 1"
        ).fetchone()[0]

        return render_template(
            "admin_dashboard.html",
            scheme_count=scheme_count
        )

    finally:
        connection.close()




@app.route("/admin/add-scheme", methods=["GET", "POST"])
def add_scheme():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            from datetime import date

            scheme_name = request.form.get("scheme_name", "").strip()
            government_level = request.form.get("government_level", "").strip()
            state = request.form.get("state", "").strip()
            description = request.form.get("description", "").strip()

            official_url = request.form.get("official_url", "").strip()
            source_url = request.form.get("source_url", "").strip()
            status_source_url = request.form.get("status_source_url", "").strip()

            application_status = request.form.get(
                "application_status", ""
            ).strip()

            status_verified_at = request.form.get(
                "status_verified_at", ""
            ).strip()

            application_start_date = request.form.get(
                "application_start_date", ""
            ).strip()

            application_closing_date = request.form.get(
                "application_closing_date", ""
            ).strip()

            allowed_statuses = {
                "active",
                "temporarily_closed",
                "closed"
            }

            if not all([
                scheme_name,
                government_level,
                description,
                official_url,
                source_url,
                status_source_url,
                status_verified_at,
                application_status
            ]):
                flash("Please complete all required fields.", "error")
                return redirect(url_for("add_scheme"))

            if government_level not in ("central", "state"):
                flash("Invalid government level.", "error")
                return redirect(url_for("add_scheme"))

            if application_status not in allowed_statuses:
                flash("Invalid application status.", "error")
                return redirect(url_for("add_scheme"))

            if government_level == "state" and not state:
                flash("Please enter the State / UT for a state scheme.", "error")
                return redirect(url_for("add_scheme"))

            if bool(application_start_date) != bool(application_closing_date):
                flash(
                    "Please enter both application start and closing dates, or leave both empty.",
                    "error"
                )
                return redirect(url_for("add_scheme"))

            try:
                date.fromisoformat(status_verified_at)

                if application_start_date:
                    start_date = date.fromisoformat(application_start_date)
                    closing_date = date.fromisoformat(application_closing_date)

                    if closing_date < start_date:
                        flash(
                            "Application closing date cannot be earlier than start date.",
                            "error"
                        )
                        return redirect(url_for("add_scheme"))

            except ValueError:
                flash("Please enter valid dates.", "error")
                return redirect(url_for("add_scheme"))

            connection.execute("""
                INSERT INTO schemes (
                    scheme_name,
                    government_level,
                    state,
                    description,
                    benefits,
                    target_beneficiaries,
                    required_documents,
                    official_url,
                    scheme_type,
                    ministry,
                    source_url,
                    application_status,
                    status_source_url,
                    status_verified_at,
                    application_start_date,
                    application_closing_date,
                    verification_notes,
                    is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (
                scheme_name,
                government_level,
                state or None,
                description,
                request.form.get("benefits", "").strip(),
                request.form.get("target_beneficiaries", "").strip(),
                request.form.get("required_documents", "").strip(),
                official_url,
                request.form.get("scheme_type", "scheme").strip(),
                request.form.get("ministry", "").strip(),
                source_url,
                application_status,
                status_source_url,
                status_verified_at,
                application_start_date or None,
                application_closing_date or None,
                "Details and application status checked by administrator."
            ))

            connection.commit()

            session.pop("_flashes", None)
            return redirect(url_for("admin_dashboard"))

        return render_template("add_scheme.html")

    finally:
        connection.close()

        

@app.route("/admin/schemes")
def admin_schemes():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        schemes = connection.execute("""
            SELECT *
            FROM schemes
            WHERE is_active = 1
            ORDER BY id DESC
        """).fetchall()

        return render_template(
            "admin_schemes.html",
            schemes=schemes
        )

    finally:
        connection.close()



@app.route("/admin/edit-scheme/<int:scheme_id>", methods=["GET", "POST"])
def edit_scheme(scheme_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    from datetime import date

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        scheme = connection.execute(
            "SELECT * FROM schemes WHERE id = ?",
            (scheme_id,)
        ).fetchone()

        if not scheme:
            flash("Scheme not found.", "error")
            return redirect(url_for("admin_schemes"))

        if request.method == "POST":

            scheme_name = request.form.get("scheme_name", "").strip()
            government_level = request.form.get("government_level", "").strip()
            state = request.form.get("state", "").strip()
            description = request.form.get("description", "").strip()
            official_url = request.form.get("official_url", "").strip()
            source_url = request.form.get("source_url", "").strip()
            status_source_url = request.form.get("status_source_url", "").strip()
            application_status = request.form.get("application_status", "").strip()
            status_verified_at = request.form.get("status_verified_at", "").strip()

            application_start_date = request.form.get(
                "application_start_date", ""
            ).strip()

            application_closing_date = request.form.get(
                "application_closing_date", ""
            ).strip()

            allowed_statuses = {
                "active",
                "temporarily_closed",
                "closed"
            }

            if not all([
                scheme_name,
                government_level,
                description,
                official_url,
                source_url,
                status_source_url,
                application_status,
                status_verified_at
            ]):
                flash("Please complete all required fields.", "error")

            elif government_level not in ("central", "state"):
                flash("Invalid government level.", "error")

            elif application_status not in allowed_statuses:
                flash("Invalid application status.", "error")

            elif government_level == "state" and not state:
                flash("Please enter the State / UT for a state scheme.", "error")

            elif bool(application_start_date) != bool(application_closing_date):
                flash(
                    "Enter both application dates or leave both empty.",
                    "error"
                )

            else:
                try:
                    date.fromisoformat(status_verified_at)

                    if application_start_date:
                        start_date = date.fromisoformat(application_start_date)
                        closing_date = date.fromisoformat(application_closing_date)

                        if closing_date < start_date:
                            raise ValueError

                    connection.execute("""
                        UPDATE schemes
                        SET scheme_name = ?,
                            government_level = ?,
                            state = ?,
                            description = ?,
                            benefits = ?,
                            target_beneficiaries = ?,
                            required_documents = ?,
                            official_url = ?,
                            scheme_type = ?,
                            ministry = ?,
                            source_url = ?,
                            application_status = ?,
                            status_source_url = ?,
                            status_verified_at = ?,
                            application_start_date = ?,
                            application_closing_date = ?,
                            verification_notes = ?
                        WHERE id = ?
                    """, (
                        scheme_name,
                        government_level,
                        state or None,
                        description,
                        request.form.get("benefits", "").strip(),
                        request.form.get("target_beneficiaries", "").strip(),
                        request.form.get("required_documents", "").strip(),
                        official_url,
                        request.form.get("scheme_type", "scheme").strip(),
                        request.form.get("ministry", "").strip(),
                        source_url,
                        application_status,
                        status_source_url,
                        status_verified_at,
                        application_start_date or None,
                        application_closing_date or None,
                        "Scheme details and application status checked by administrator.",
                        scheme_id
                    ))

                    connection.commit()

                    flash("Government scheme updated successfully.", "success")
                    return redirect(url_for("admin_schemes"))

                except ValueError:
                    flash("Please enter valid dates. Closing date cannot be earlier than start date.", "error")

        updated_scheme = connection.execute(
            "SELECT * FROM schemes WHERE id = ?",
            (scheme_id,)
        ).fetchone()

        return render_template(
            "edit_scheme.html",
            scheme=updated_scheme
        )

    finally:
        connection.close()



@app.route("/admin/eligibility", methods=["GET", "POST"])
def manage_eligibility():
    from urllib.parse import urlparse
    from datetime import date

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            scheme_id = request.form.get("scheme_id", type=int)

            names = request.form.getlist("criterion_name[]")
            operators = request.form.getlist("operator[]")
            values = request.form.getlist("criterion_value[]")
            descriptions = request.form.getlist("criterion_description[]")
            sources = request.form.getlist("source_url[]")
            dates = request.form.getlist("verified_at[]")

            allowed_fields = {
                "applicant_age",
                "annual_family_income",
                "social_category",
                "gender",
                "state",
                "business_type",
                "business_stage",
                "investment_required",
                "project_cost",
                "education_level",
                "project_area",
                "previous_government_subsidy",
                "previous_pmegp_mudra_loan",
                "family_member_received_pmegp"
            }

            allowed_operators = {"=", "!=", ">", ">=", "<", "<="}

            scheme = connection.execute(
                "SELECT id FROM schemes WHERE id = ? AND is_active = 1",
                (scheme_id,)
            ).fetchone() if scheme_id else None

            if not scheme:
                flash("Please select a valid active scheme.", "error")
                return redirect(url_for("manage_eligibility"))

            row_count = len(names)

            if not row_count or not all(
                len(items) == row_count
                for items in [operators, values, descriptions, sources, dates]
            ):
                flash("Please complete all eligibility condition fields.", "error")
                return redirect(url_for("manage_eligibility"))

            prepared_rules = []

            for index in range(row_count):
                name = names[index].strip()
                operator = operators[index].strip()
                value = values[index].strip()
                description = descriptions[index].strip()
                source_url = sources[index].strip()
                verified_at = dates[index].strip()

                mandatory = (
                    1 if request.form.get(f"is_mandatory_{index}") == "1"
                    else 0
                )

                verified = (
                    1 if request.form.get(f"is_verified_{index}") == "1"
                    else 0
                )

                if name not in allowed_fields:
                    flash(f"Condition {index + 1}: Invalid profile field.", "error")
                    return redirect(url_for("manage_eligibility"))

                if operator not in allowed_operators:
                    flash(f"Condition {index + 1}: Invalid operator.", "error")
                    return redirect(url_for("manage_eligibility"))

                if not value or not description:
                    flash(f"Condition {index + 1}: Value and description are required.", "error")
                    return redirect(url_for("manage_eligibility"))

                parsed_url = urlparse(source_url)
                hostname = (parsed_url.hostname or "").lower()

                official_domain = (
                    hostname == "gov.in"
                    or hostname.endswith(".gov.in")
                    or hostname == "nic.in"
                    or hostname.endswith(".nic.in")
                )

                if (
                    parsed_url.scheme != "https"
                    or not official_domain
                ):
                    flash(
                        f"Condition {index + 1}: Use an official HTTPS government source URL (.gov.in or .nic.in).",
                        "error"
                    )
                    return redirect(url_for("manage_eligibility"))

                if not verified:
                    flash(
                        f"Condition {index + 1}: Confirm that you checked the official source.",
                        "error"
                    )
                    return redirect(url_for("manage_eligibility"))

                try:
                    date.fromisoformat(verified_at)
                except ValueError:
                    flash(
                        f"Condition {index + 1}: Enter a valid verification date.",
                        "error"
                    )
                    return redirect(url_for("manage_eligibility"))

                prepared_rules.append((
                    scheme_id,
                    name,
                    operator,
                    value,
                    mandatory,
                    description,
                    source_url,
                    verified_at,
                    1
                ))

            connection.executemany("""
                INSERT INTO scheme_eligibility (
                    scheme_id,
                    criterion_name,
                    operator,
                    criterion_value,
                    is_mandatory,
                    criterion_description,
                    source_url,
                    verified_at,
                    is_verified
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, prepared_rules)

            connection.commit()

            flash(
                f"{row_count} eligibility condition(s) saved successfully.",
                "success"
            )

            return redirect(url_for("manage_eligibility"))

        schemes = connection.execute("""
            SELECT id, scheme_name
            FROM schemes
            WHERE is_active = 1
            ORDER BY scheme_name
        """).fetchall()

        criteria = connection.execute("""
            SELECT
                ec.id,
                ec.criterion_name,
                ec.operator,
                ec.criterion_value,
                ec.is_mandatory,
                ec.criterion_description,
                ec.source_url,
                ec.verified_at,
                ec.is_verified,
                s.scheme_name
            FROM scheme_eligibility ec
            JOIN schemes s ON ec.scheme_id = s.id
            ORDER BY s.scheme_name, ec.id DESC
        """).fetchall()

        return render_template(
            "manage_eligibility.html",
            schemes=schemes,
            criteria=criteria
        )

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



@app.route("/admin/eligibility/delete/<int:criterion_id>", methods=["POST"])
def delete_eligibility_criterion(criterion_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        connection.execute(
            "DELETE FROM scheme_eligibility WHERE id = ?",
            (criterion_id,)
        )

        connection.commit()
        flash("Eligibility criterion deleted successfully.", "success")

        return redirect(url_for("manage_eligibility"))

    finally:
        connection.close()


@app.route("/business-profile", methods=["GET", "POST"])
def business_profile():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    user_id = session["user_id"]

    if request.method == "POST":
        
        data = {
    "phone": request.form.get("phone", "").strip(),
    "state": request.form.get("state", "").strip(),
    "district": request.form.get("district", "").strip(),
    "social_category": request.form.get("social_category", "").strip(),
    "gender": request.form.get("gender", "").strip(),
    "annual_family_income": request.form.get("annual_family_income") or None,
    "business_name": request.form.get("business_name", "").strip(),
    "business_type": request.form.get("business_type", "").strip(),
    "business_stage": request.form.get("business_stage", "").strip(),
    "business_location": request.form.get("business_location", "").strip(),
    "investment_required": request.form.get("investment_required") or None,

    "applicant_age": request.form.get("applicant_age") or None,
    "education_level": request.form.get("education_level", "").strip(),
    "project_cost": request.form.get("project_cost") or None,
    "project_area": request.form.get("project_area", "").strip(),
    "previous_government_subsidy": request.form.get("previous_government_subsidy", "").strip(),
    "previous_pmegp_mudra_loan": request.form.get("previous_pmegp_mudra_loan", "").strip(),
    "family_member_received_pmegp": request.form.get("family_member_received_pmegp", "").strip()
}


        if not data["state"] or not data["district"]:
            flash("Please enter your state and district.", "error")
            return redirect(url_for("business_profile"))

        try:
            for field in ["annual_family_income", "investment_required", "applicant_age", "project_cost"]:
                if data[field] is not None:
                    data[field] = float(data[field])

            save_entrepreneur_profile(user_id, data)
            flash("Business profile saved successfully!", "success")
            return redirect(url_for("business_profile"))

        except ValueError:
            flash("Please enter valid amounts.", "error")
        except Exception:
            flash("Unable to save your profile. Please try again.", "error")

    profile = get_entrepreneur_profile(user_id)

    return render_template(
        "business_profile.html",
        profile=profile
    )



@app.route("/discover-schemes")
def discover_schemes():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    from datetime import date

    connection = get_db_connection()

    try:
        schemes = connection.execute("""
            SELECT *
            FROM schemes
            WHERE is_active = 1
            ORDER BY scheme_name ASC
        """).fetchall()

        today = date.today()
        updated_schemes = []

        for scheme in schemes:
            scheme_data = dict(scheme)

            status = scheme_data["application_status"] or "unverified"
            start_date = scheme_data["application_start_date"]
            closing_date = scheme_data["application_closing_date"]

            if status != "closed" and start_date and closing_date:
                try:
                    start = date.fromisoformat(start_date)
                    closing = date.fromisoformat(closing_date)

                    if today < start or today > closing:
                        status = "temporarily_closed"
                    else:
                        status = "active"

                except ValueError:
                    pass

            scheme_data["display_status"] = status
            updated_schemes.append(scheme_data)

    finally:
        connection.close()

    return render_template(
        "discover_schemes.html",
        schemes=updated_schemes
    )


@app.route("/admin/delete-scheme/<int:scheme_id>", methods=["POST"])
def delete_scheme(scheme_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user or user["role"] != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))

        scheme = connection.execute(
            "SELECT id, scheme_name FROM schemes WHERE id = ? AND is_active = 1",
            (scheme_id,)
        ).fetchone()

        if not scheme:
            flash("Scheme not found or already deactivated.", "error")
            return redirect(url_for("admin_schemes"))

        connection.execute(
            "UPDATE schemes SET is_active = 0 WHERE id = ?",
            (scheme_id,)
        )

        connection.commit()

        flash(
            f"{scheme['scheme_name']} has been deactivated successfully.",
            "success"
        )

        return redirect(url_for("admin_schemes"))

    finally:
        connection.close()


@app.route("/recommendations")
def recommendations_page():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    from database import generate_scheme_recommendations

    success, recommendations = generate_scheme_recommendations(
        session["user_id"]
    )

    if not success:
        flash(recommendations, "error")
        return redirect(url_for("business_profile"))

    total_count = len(recommendations)

    verified_count = sum(
        1 for item in recommendations
        if item["eligibility_status"] == "Potentially Eligible"
    )

    review_count = sum(
        1 for item in recommendations
        if item["eligibility_status"] == "Needs Verification"
    )

    return render_template(
        "recommendations.html",
        recommendations=recommendations,
        total_count=total_count,
        verified_count=verified_count,
        review_count=review_count
    )


@app.route("/eligibility")
def check_eligibility():
    if "user_id" not in session:
        flash("Please login to continue.", "error")
        return redirect(url_for("login"))

    from database import generate_scheme_recommendations

    success, recommendations = generate_scheme_recommendations(
        session["user_id"]
    )

    if not success:
        flash(recommendations, "error")
        return redirect(url_for("business_profile"))

    return render_template(
        "eligibility.html",
        recommendations=recommendations
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("login"))

SUPPORTED_LANGUAGES = {
    "en": "English",
    "ta": "Tamil",
    "hi": "Hindi",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam"
}


@app.route("/set-language", methods=["POST"])
def set_language():
    data = request.get_json(silent=True) or {}
    language = data.get("language", "en")

    if language not in SUPPORTED_LANGUAGES:
        return jsonify({
            "success": False,
            "message": "Unsupported language"
        }), 400

    session["language"] = language

    return jsonify({
        "success": True,
        "language": language
    })

@app.route("/translate-text", methods=["POST"])
def translate_text():
    data = request.get_json(silent=True) or {}
    texts = data.get("texts", [])
    language = session.get("language", "en")

    if language not in SUPPORTED_LANGUAGES:
        return jsonify({"success": False}), 400

    if not isinstance(texts, list) or len(texts) > 100:
        return jsonify({"success": False}), 400

    translated_texts = []

    for text in texts:
        if not isinstance(text, str):
            translated_texts.append("")
            continue

        if language == "en" or not text.strip():
            translated_texts.append(text)
            continue

        try:
            translated = argostranslate.translate.translate(
                text, "en", language
            )
            translated_texts.append(translated)
        except Exception:
            translated_texts.append(text)

    return jsonify({
        "success": True,
        "translations": translated_texts
    })
@app.route("/get-language")
def get_language():
    return jsonify({
        "language": session.get("language", "en")
    })

if __name__ == "__main__":
    app.run(debug=True)
