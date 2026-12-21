
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "schemecconnect.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables():
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'entrepreneur'
                CHECK(role IN ('entrepreneur', 'admin')),
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS entrepreneur_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            phone TEXT,
            state TEXT NOT NULL,
            district TEXT NOT NULL,
            social_category TEXT,
            gender TEXT,
            annual_family_income REAL,
            business_name TEXT,
            business_type TEXT,
            business_stage TEXT,
            business_location TEXT,
            investment_required REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scheme_name TEXT NOT NULL,
            scheme_code TEXT UNIQUE,
            government_level TEXT NOT NULL
                CHECK(government_level IN ('central', 'state')),
            state TEXT,
            description TEXT NOT NULL,
            benefits TEXT,
            target_beneficiaries TEXT,
            required_documents TEXT,
            official_url TEXT,
            eligibility_source TEXT,
            last_verified_at DATE,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scheme_eligibility (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scheme_id INTEGER NOT NULL,
            criterion_name TEXT NOT NULL,
            operator TEXT NOT NULL,
            criterion_value TEXT NOT NULL,
            is_mandatory INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (scheme_id) REFERENCES schemes(id)
                ON DELETE CASCADE
        )
    """)
    eligibility_columns = [
        ("criterion_description", "TEXT"),
        ("source_url", "TEXT"),
        ("verified_at", "DATE"),
        ("is_verified", "INTEGER NOT NULL DEFAULT 0")
    ]

    existing_columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(scheme_eligibility)"
        ).fetchall()
    ]

    for column_name, column_type in eligibility_columns:
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE scheme_eligibility ADD COLUMN {column_name} {column_type}"
            )
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scheme_id INTEGER NOT NULL,
            match_score REAL NOT NULL,
            eligibility_status TEXT NOT NULL,
            explanation TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE,
            FOREIGN KEY (scheme_id) REFERENCES schemes(id)
                ON DELETE CASCADE,
            UNIQUE(user_id, scheme_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scheme_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scheme_id INTEGER NOT NULL,
            application_reference TEXT UNIQUE,
            application_status TEXT NOT NULL DEFAULT 'not_started',
            application_date TIMESTAMP,
            remarks TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE,
            FOREIGN KEY (scheme_id) REFERENCES schemes(id)
                ON DELETE CASCADE
        )
    """)
    existing_columns = {
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(schemes)"
        ).fetchall()
    }

    if "application_start_date" not in existing_columns:
        cursor.execute("""
            ALTER TABLE schemes
            ADD COLUMN application_start_date DATE
        """)

    if "application_closing_date" not in existing_columns:
        cursor.execute("""
            ALTER TABLE schemes
            ADD COLUMN application_closing_date DATE
        """)

        existing_columns = {
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(schemes)"
        ).fetchall()
    }

    if "application_start_date" not in existing_columns:
        cursor.execute("""
            ALTER TABLE schemes
            ADD COLUMN application_start_date DATE
        """)

    if "application_closing_date" not in existing_columns:
        cursor.execute("""
            ALTER TABLE schemes
            ADD COLUMN application_closing_date DATE
        """)

    connection.commit()
    connection.close()


def create_user(full_name, email, password, role="entrepreneur"):
    connection = get_db_connection()

    try:
        password_hash = generate_password_hash(password)

        cursor = connection.execute("""
            INSERT INTO users (full_name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        """, (full_name, email, password_hash, role))

        connection.commit()
        return cursor.lastrowid

    except sqlite3.IntegrityError:
        return None

    finally:
        connection.close()


def get_user_by_email(email):
    connection = get_db_connection()

    user = connection.execute("""
        SELECT * FROM users WHERE email = ?
    """, (email,)).fetchone()

    connection.close()
    return user


def verify_password(user, password):
    if user is None:
        return False

    return check_password_hash(user["password_hash"], password)





def calculate_scheme_match(profile, scheme):
    from urllib.parse import urlparse

    connection = get_db_connection()

    try:
        criteria = connection.execute("""
            SELECT *
            FROM scheme_eligibility
            WHERE scheme_id = ?
            ORDER BY id
        """, (scheme["id"],)).fetchall()
    finally:
        connection.close()

    if not criteria:
        return 0, "Needs Verification", (
            "No official eligibility conditions have been configured."
        )

    profile_fields = set(profile.keys())

    verified_criteria = []
    unverified_count = 0

    for item in criteria:
        source_url = (item["source_url"] or "").strip()
        parsed_url = urlparse(source_url)
        hostname = (parsed_url.hostname or "").lower()

        official_domain = (
            hostname == "gov.in"
            or hostname.endswith(".gov.in")
            or hostname == "nic.in"
            or hostname.endswith(".nic.in")
        )

        valid_source = (
            parsed_url.scheme == "https"
            and official_domain
        )

        if (
            item["is_verified"] == 1
            and item["verified_at"]
            and valid_source
        ):
            verified_criteria.append(item)
        else:
            unverified_count += 1

    if not verified_criteria:
        return 0, "Needs Verification", (
            "Eligibility conditions require verification against official sources."
        )

    matched_count = 0
    evaluated_count = 0
    mandatory_count = 0
    failed_mandatory = False
    missing_information = False

    reasons = []

    for item in verified_criteria:
        name = item["criterion_name"]
        operator = item["operator"]
        expected = str(item["criterion_value"]).strip()
        mandatory = item["is_mandatory"] == 1

        description = item["criterion_description"] or name

        if mandatory:
            mandatory_count += 1

        if name not in profile_fields:
            missing_information = True
            reasons.append(
                f"{description}: Profile field unavailable."
            )
            continue

        actual = profile[name]

        if actual is None or str(actual).strip() == "":
            missing_information = True
            reasons.append(
                f"{description}: Information required."
            )
            continue

        actual_text = str(actual).strip()
        matched = False
        valid_check = True

        if operator in ("=", "equals"):
            matched = actual_text.lower() == expected.lower()

        elif operator in ("!=", "not_equals"):
            matched = actual_text.lower() != expected.lower()

        elif operator in (">", ">=", "<", "<="):
            try:
                actual_number = float(actual_text.replace(",", ""))
                expected_number = float(expected.replace(",", ""))

                if operator == ">":
                    matched = actual_number > expected_number
                elif operator == ">=":
                    matched = actual_number >= expected_number
                elif operator == "<":
                    matched = actual_number < expected_number
                elif operator == "<=":
                    matched = actual_number <= expected_number

            except (ValueError, TypeError):
                valid_check = False
                missing_information = True

        else:
            valid_check = False
            missing_information = True

        if not valid_check:
            reasons.append(
                f"{description}: Condition could not be evaluated."
            )
            continue

        evaluated_count += 1

        if matched:
            matched_count += 1
            reasons.append(
                f"{description}: Requirement matched."
            )
        else:
            reasons.append(
                f"{description}: Requirement not matched."
            )

            if mandatory:
                failed_mandatory = True

    match_score = (
        round((matched_count / evaluated_count) * 100)
        if evaluated_count else 0
    )

    if unverified_count > 0:
        status = "Needs Verification"
        reasons.append(
            f"{unverified_count} condition(s) require official verification."
        )

    elif missing_information:
        status = "Needs Verification"
        reasons.append(
            "Complete or correct the missing profile information."
        )

    elif failed_mandatory:
        status = "Not Eligible"

    elif mandatory_count == 0:
        status = "Needs Verification"
        reasons.append(
            "No verified mandatory conditions are configured."
        )

    else:
        status = "Potentially Eligible"
        reasons.append(
            "Configured conditions matched. Final eligibility must be confirmed by the government department."
        )

    return match_score, status, "; ".join(reasons)






def generate_scheme_recommendations(user_id):
    connection = get_db_connection()

    try:
        profile = connection.execute("""
            SELECT *
            FROM entrepreneur_profiles
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        if not profile:
            return False, "Please complete your entrepreneur profile."

        schemes = connection.execute("""
            SELECT *
            FROM schemes
            WHERE is_active = 1
        """).fetchall()

        results = []

        for scheme in schemes:

            score, status, explanation = calculate_scheme_match(
                profile, scheme
            )

            criteria = connection.execute("""
                SELECT
                    id,
                    criterion_name,
                    operator,
                    criterion_value,
                    is_mandatory,
                    criterion_description,
                    source_url,
                    verified_at,
                    is_verified
                FROM scheme_eligibility
                WHERE scheme_id = ?
                ORDER BY id
            """, (scheme["id"],)).fetchall()

            connection.execute("""
                INSERT INTO recommendations (
                    user_id,
                    scheme_id,
                    match_score,
                    eligibility_status,
                    explanation
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(user_id, scheme_id)
                DO UPDATE SET
                    match_score = excluded.match_score,
                    eligibility_status = excluded.eligibility_status,
                    explanation = excluded.explanation,
                    created_at = CURRENT_TIMESTAMP
            """, (
                user_id,
                scheme["id"],
                score,
                status,
                explanation
            ))

            results.append({
                "scheme_id": scheme["id"],
                "scheme_name": scheme["scheme_name"],
                "official_url": scheme["source_url"],
                "match_score": score,
                "eligibility_status": status,
                "explanation": explanation,
                "criteria": criteria
            })

        connection.commit()

        results.sort(
            key=lambda item: item["match_score"],
            reverse=True
        )

        return True, results

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    

def get_entrepreneur_profile(user_id):
    connection = get_db_connection()

    try:
        profile = connection.execute("""
            SELECT * FROM entrepreneur_profiles
            WHERE user_id = ?
        """, (user_id,)).fetchone()

        return profile

    finally:
        connection.close()




def save_entrepreneur_profile(user_id, data):
    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO entrepreneur_profiles (
                user_id, phone, state, district,
                social_category, gender, annual_family_income,
                business_name, business_type, business_stage,
                business_location, investment_required,
                applicant_age, education_level, project_cost,
                project_area, previous_government_subsidy,
                previous_pmegp_mudra_loan,
                family_member_received_pmegp
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(user_id)
            DO UPDATE SET
                phone = excluded.phone,
                state = excluded.state,
                district = excluded.district,
                social_category = excluded.social_category,
                gender = excluded.gender,
                annual_family_income = excluded.annual_family_income,
                business_name = excluded.business_name,
                business_type = excluded.business_type,
                business_stage = excluded.business_stage,
                business_location = excluded.business_location,
                investment_required = excluded.investment_required,
                applicant_age = excluded.applicant_age,
                education_level = excluded.education_level,
                project_cost = excluded.project_cost,
                project_area = excluded.project_area,
                previous_government_subsidy = excluded.previous_government_subsidy,
                previous_pmegp_mudra_loan = excluded.previous_pmegp_mudra_loan,
                family_member_received_pmegp = excluded.family_member_received_pmegp,
                updated_at = CURRENT_TIMESTAMP
        """, (
            user_id,
            data.get("phone"),
            data.get("state"),
            data.get("district"),
            data.get("social_category"),
            data.get("gender"),
            data.get("annual_family_income"),
            data.get("business_name"),
            data.get("business_type"),
            data.get("business_stage"),
            data.get("business_location"),
            data.get("investment_required"),
            data.get("applicant_age"),
            data.get("education_level"),
            data.get("project_cost"),
            data.get("project_area"),
            data.get("previous_government_subsidy"),
            data.get("previous_pmegp_mudra_loan"),
            data.get("family_member_received_pmegp")
        ))

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



def update_scheme_status(
    scheme_id,
    status,
    source_url,
    verified_at,
    application_deadline=None,
    verification_notes=None
):
    allowed_statuses = {
    "active",
    "closed",
    "temporarily_closed",
    
}

    if status not in allowed_statuses:
        raise ValueError("Invalid scheme application status.")

    if not source_url:
        raise ValueError("Official evidence URL is required.")

    if  not verified_at:
        raise ValueError("Verification date is required.")

    connection = get_db_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE schemes
            SET application_status = ?,
                status_source_url = ?,
                status_verified_at = ?,
                application_deadline = ?,
                verification_notes = ?
            WHERE id = ?
            """,
            (
                status,
                source_url,
                verified_at,
                application_deadline,
                verification_notes,
                scheme_id
            )
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()
