import sqlite3
import math
import re
from datetime import date
from pathlib import Path
from collections import Counter
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "schemes_data.db"


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'entrepreneur',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS entrepreneur_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            state TEXT NOT NULL,
            district TEXT NOT NULL,
            area_type TEXT NOT NULL,
            gender TEXT NOT NULL,
            social_category TEXT NOT NULL,
            age INTEGER NOT NULL,
            education TEXT NOT NULL,
            business_sector TEXT NOT NULL,
            support_needed TEXT NOT NULL,
            business_idea TEXT NOT NULL,
            funding_required REAL NOT NULL DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
            CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scheme_code TEXT UNIQUE NOT NULL,
            scheme_name TEXT NOT NULL,
            scheme_type TEXT NOT NULL,
            gov_level TEXT NOT NULL,
            applicable_state TEXT NOT NULL,
            target_categories TEXT NOT NULL,
            target_genders TEXT NOT NULL,
            min_age INTEGER NOT NULL DEFAULT 18,
            max_amount REAL NOT NULL DEFAULT 0,
            benefit_details TEXT NOT NULL,
            description TEXT NOT NULL,
            required_documents TEXT NOT NULL,
            official_url TEXT NOT NULL,
            application_status TEXT NOT NULL DEFAULT 'Open',
            closing_date TEXT DEFAULT 'Ongoing',
            is_active INTEGER NOT NULL DEFAULT 1
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scheme_id INTEGER NOT NULL,
            reference_no TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Documents Ready',
            notes TEXT DEFAULT '',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, scheme_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE
        )
    """)


    conn.commit()
    seed_official_admin_and_schemes(conn)
    conn.close()


def seed_official_admin_and_schemes(conn):
    admin_exists = conn.execute(
        "SELECT id FROM users WHERE email = 'admin@scheme.gov.in'"
    ).fetchone()
    if not admin_exists:
        conn.execute(
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("System Administrator", "admin@scheme.gov.in", generate_password_hash("admin123"), "admin")
        )

    count = conn.execute("SELECT COUNT(*) FROM schemes").fetchone()[0]
    if count == 0:
        schemes = [
            (
                "PM_VISHWAKARMA",
                "PM Vishwakarma (Ministry of MSME)",
                "Toolkit & Skill Training",
                "Central",
                "All",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                300000,
                "1) PM Vishwakarma Certificate & ID Card; 2) Rs. 15,000 e-voucher toolkit grant; 3) Basic (5-7 days) & Advanced (15+ days) skill training with Rs. 500/day stipend; 4) Collateral-free credit up to Rs. 3 Lakh (Rs. 1L + Rs. 2L) at 5% concessional interest; 5) Quality certification, branding & ONDC/GeM onboarding.",
                "Central Sector Scheme for self-employed traditional artisans and craftspeople working with hands and tools across 18 notified trades in the unorganized sector. Only one member per family is eligible.",
                "Aadhaar Card (linked to active mobile number), Bank Passbook / Account Details, Ration Card",
                "https://pmvishwakarma.gov.in"
            ),
            (
                "PMEGP",
                "Prime Minister's Employment Generation Programme (PMEGP)",
                "Capital Subsidy",
                "Central",
                "All",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                5000000,
                "Margin Money (Capital Subsidy): 35% in Rural areas & 25% in Urban areas for Special Categories (SC, ST, OBC, Minorities, Women, Transgender, Differently Abled). General Category: 25% Rural & 15% Urban.",
                "Credit-linked subsidy program administered by KVIC under Ministry of MSME for establishing new micro-enterprises in the non-farm sector. VIII Standard pass is mandatory only for manufacturing projects above Rs. 10 Lakh and service projects above Rs. 5 Lakh.",
                "Aadhaar Card, PAN Card, Special Category / Caste Certificate, Rural Area Certificate (from BDO/VAO), Educational Certificate (if > Rs. 10L/5L), Detailed Project Report (DPR)",
                "https://kviconline.gov.in"
            ),
            (
                "TWEES",
                "Tamil Nadu Women Entrepreneur Empowerment Scheme (TWEES)",
                "Capital Subsidy",
                "State (Tamil Nadu)",
                "Tamil Nadu",
                "SC,ST,OBC,Minority,General",
                "Female,Transgender",
                18,
                1000000,
                "25% Capital Subsidy on project cost up to a maximum of Rs. 2.50 Lakh (for projects up to Rs. 10 Lakh), plus Entrepreneurship Development Programme (EDP) training.",
                "Implemented by Department of MSME, Government of Tamil Nadu for Women and Transgender entrepreneurs residing in Tamil Nadu (minimum 3 years residency). No minimum educational qualification required; upper age limit is 55 years.",
                "Aadhaar Card, Family Ration Card (3-year TN residency), Birth/Age Proof, Machinery Proforma Invoice, Detailed Project Report (DPR)",
                "https://tn.gov.in"
            ),
            (
                "AABCS",
                "Annal Ambedkar Business Champions Scheme (AABCS)",
                "Capital Subsidy",
                "State (Tamil Nadu)",
                "Tamil Nadu",
                "SC,ST",
                "Female,Male,Transgender",
                18,
                15000000,
                "35% Capital Subsidy on eligible project cost up to Rs. 1.50 Crore + 6% Interest Subvention for prompt repayment up to 10 years, plus free skill/EDP training.",
                "Flagship Government of Tamil Nadu scheme for SC/ST entrepreneurs to acquire new machinery, commercial vehicles, or set up new manufacturing, trading, and service enterprises. Upper age limit is 55 years; no minimum education required.",
                "Aadhaar Card, Permanent Community Certificate (SC/ST), Udyam Registration Certificate, Machinery Quotation, Detailed Project Report (DPR), Bank Statement",
                "https://tn.gov.in"
            ),
            (
                "UYEGP",
                "Unemployed Youth Employment Generation Programme (UYEGP)",
                "Capital Subsidy",
                "State (Tamil Nadu)",
                "Tamil Nadu",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                1500000,
                "25% Capital Subsidy on project cost up to Rs. 3.75 Lakh (for projects up to Rs. 15 Lakh across manufacturing, service, and trading), plus mandatory EDP training.",
                "Implemented by Department of MSME, Government of Tamil Nadu for unemployed youth residing in Tamil Nadu for at least 3 years. Minimum VIII Standard pass required. Upper age limit: 45 years (General) and 55 years (Special Categories).",
                "Aadhaar Card, Ration Card / Nativity Certificate, Educational Marksheet (8th Pass+), Community Certificate, Machinery Quotation, Project Report (DPR)",
                "https://tn.gov.in"
            ),
            (
                "KALAIGNAR_KAIVINAI",
                "Kalaignar Kaivinai Thittam (Government of Tamil Nadu)",
                "Toolkit & Skill Training",
                "State (Tamil Nadu)",
                "Tamil Nadu",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                35,
                300000,
                "25% Capital Subsidy up to Rs. 50,000 + up to 5% Interest Subvention on loans up to Rs. 3 Lakh + Free Skill Upgradation Training and Modern Toolkit support.",
                "Government of Tamil Nadu MSME Department scheme supporting traditional artisans and craftspeople aged 35 years and above across 25 notified traditional trades without caste restrictions.",
                "Aadhaar Card, Family Ration Card, Age Proof (35+ Years), Bank Passbook, Trade Experience Self-Declaration, Equipment Quotation",
                "https://tn.gov.in"
            ),
            (
                "TANSEED_SCST",
                "Tamil Nadu SC/ST Startup Fund (StartupTN)",
                "Grant / Seed Fund",
                "State (Tamil Nadu)",
                "Tamil Nadu",
                "SC,ST",
                "Female,Male,Transgender",
                18,
                5000000,
                "Seed Grant & Equity/CCD investment starting from Rs. 15 Lakh up to Rs. 50 Lakh per startup, plus incubation and market access.",
                "Implemented by Tamil Nadu Startup and Innovation Mission (StartupTN) for innovative startups registered in Tamil Nadu with at least 51% shareholding held by SC/ST founders.",
                "StartupTN & DPIIT Recognition Certificate, Certificate of Incorporation, SC/ST Community Certificates, Pitch Deck, Bank Account Details",
                "https://startuptn.in"
            ),
                     (
                "PM_MUDRA",
                "Pradhan Mantri MUDRA Yojana (PMMY)",
                "Collateral-Free Loan",
                "Central",
                "All",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                2000000,
                "100% Collateral-Free institutional credit: Shishu (up to Rs. 50,000), Kishore (Rs. 50,001 to Rs. 5 Lakh), Tarun (Rs. 5 Lakh to Rs. 10 Lakh), and Tarun Plus (Rs. 10 Lakh to Rs. 20 Lakh).",
                "Government of India flagship micro-credit scheme for non-corporate, non-farm small/micro enterprises in manufacturing, trading, services, and allied agriculture activities.",
                "Aadhaar Card, PAN Card, Voter ID / Driving License, Business Address Proof, Machinery / Stock Quotation, Udyam Certificate",
               "https://jansamarth.in"
            ),
            (
                "PM_SVANIDHI",
                "PM Street Vendor's AtmaNirbhar Nidhi (PM SVANidhi)",
                "Collateral-Free Loan",
                "Central",
                "All",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                50000,
                "Collateral-free working capital loan in 3 tranches (Rs. 10,000 -> Rs. 20,000 -> Rs. 50,000) + 7% interest subsidy + Rs. 1,200/year digital cashback.",
                "Ministry of Housing and Urban Affairs (MoHUA) micro-credit scheme for street vendors, hawkers, and pushcart sellers.",
                "Aadhaar Card, Voter ID Card, Certificate of Vending (CoV) or Town Vending Committee Recommendation Letter, Bank Passbook",
                "https://mohua.gov.in"
            ),
            (
                "GEM_UDYAM",
                "Udyam Registration & GeM Public Procurement Policy",
                "Market Linkage & Certification",
                "Central",
                "All",
                "SC,ST,OBC,Minority,General",
                "Female,Male,Transgender",
                18,
                0,
                "100% Free MSME Udyam Certificate + Mandatory 25% annual procurement by Central Ministries/PSUs from MSEs (4% reserved for SC/ST MSEs & 3% for Women MSEs) + EMD waiver.",
                "Official Ministry of MSME portal and Government e-Marketplace (GeM) direct buyer-seller platform enabling marginalized micro-entrepreneurs to sell directly to government buyers.",
                "Aadhaar Number (linked to mobile), PAN Card, Bank Account Number & IFSC Code",
                "https://udyamregistration.gov.in"
            )
        ]

        conn.executemany("""
            INSERT INTO schemes (
                scheme_code, scheme_name, scheme_type, gov_level, applicable_state,
                target_categories, target_genders, min_age, max_amount,
                benefit_details, description, required_documents, official_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, schemes)

    conn.commit()
def create_user(full_name, email, password):
    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'entrepreneur')",
            (full_name, email, generate_password_hash(password))
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_user_by_email(email):
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return user


def verify_password(user, password):
    return user is not None and check_password_hash(user["password_hash"], password)


def save_profile(user_id, data):
    conn = get_db_connection()
    conn.execute("""
        INSERT INTO entrepreneur_profiles (
            user_id, state, district, area_type, gender, social_category,
            age, education, business_sector, support_needed, business_idea, funding_required
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            state=excluded.state,
            district=excluded.district,
            area_type=excluded.area_type,
            gender=excluded.gender,
            social_category=excluded.social_category,
            age=excluded.age,
            education=excluded.education,
            business_sector=excluded.business_sector,
            support_needed=excluded.support_needed,
            business_idea=excluded.business_idea,
            funding_required=excluded.funding_required,
            updated_at=CURRENT_TIMESTAMP
    """, (
        user_id, data["state"], data["district"], data["area_type"],
        data["gender"], data["social_category"], data["age"],
        data["education"], data["business_sector"], data["support_needed"],
        data["business_idea"], data["funding_required"]
    ))
    conn.commit()
    conn.close()


def get_profile(user_id):
    conn = get_db_connection()
    profile = conn.execute(
        "SELECT * FROM entrepreneur_profiles WHERE user_id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return profile


def get_all_schemes(active_only=True):
    conn = get_db_connection()
    if active_only:
        rows = conn.execute("SELECT * FROM schemes WHERE is_active = 1 ORDER BY id DESC").fetchall()
    else:
        rows = conn.execute("SELECT * FROM schemes ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def add_new_scheme(data):
    conn = get_db_connection()
    try:
        conn.execute("""
            INSERT INTO schemes (
                scheme_code, scheme_name, scheme_type, gov_level, applicable_state,
                target_categories, target_genders, min_age, max_amount,
                benefit_details, description, required_documents, official_url,
                application_status, closing_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["scheme_code"], data["scheme_name"], data["scheme_type"],
            data["gov_level"], data["applicable_state"], data["target_categories"],
            data["target_genders"], data["min_age"], data["max_amount"],
            data["benefit_details"], data["description"], data["required_documents"],
            data["official_url"], data.get("application_status", "Open"),
            data.get("closing_date", "Ongoing")
        ))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()



def toggle_scheme_status(scheme_id):
    conn = get_db_connection()
    row = conn.execute("SELECT application_status FROM schemes WHERE id = ?", (scheme_id,)).fetchone()
    if row:
        new_status = "Closed" if row["application_status"] == "Open" else "Open"
        conn.execute("UPDATE schemes SET application_status = ? WHERE id = ?", (new_status, scheme_id))
        conn.commit()
    conn.close()




def _cosine_similarity(text1, text2):
    words1 = re.findall(r"\w+", text1.lower())
    words2 = re.findall(r"\w+", text2.lower())
    vec1, vec2 = Counter(words1), Counter(words2)
    common = set(vec1.keys()) & set(vec2.keys())
    numerator = sum(vec1[w] * vec2[w] for w in common)
    denom = math.sqrt(sum(v**2 for v in vec1.values())) * math.sqrt(sum(v**2 for v in vec2.values()))
    return (numerator / denom) if denom else 0.0


def match_schemes_for_user(user_id):
    profile = get_profile(user_id)
    if not profile:
        return None, [], [], []

    schemes = get_all_schemes(active_only=True)
    user_query = f"{profile['business_sector']} {profile['support_needed']} {profile['business_idea']} {profile['area_type']} {profile['social_category']} {profile['gender']}"

    open_matches = []
    closed_matches = []
    near_misses = []
    today_str = date.today().isoformat()

    for s in schemes:
        failed_reasons = []

        # Check all statutory conditions and record exact failure reasons
        if s["applicable_state"] != "All" and s["applicable_state"].lower() != profile["state"].lower():
            failed_reasons.append(f"State restriction: Applicable only in {s['applicable_state']}.")
        if profile["age"] < s["min_age"]:
            failed_reasons.append(f"Age requirement: Minimum age is {s['min_age']} years (you are {profile['age']}).")
        if s["max_amount"] > 0 and profile["funding_required"] > s["max_amount"]:
            failed_reasons.append(f"Funding limit exceeded: Max limit is Rs. {int(s['max_amount']):,} (reduce requested amount by Rs. {int(profile['funding_required'] - s['max_amount']):,} to qualify).")
        if profile["support_needed"] != "All Schemes" and profile["support_needed"] != s["scheme_type"]:
            failed_reasons.append(f"Support category filter: This scheme provides '{s['scheme_type']}' (change filter to 'All Schemes' to include it).")

        allowed_cats = [c.strip() for c in s["target_categories"].split(",")]
        allowed_genders = [g.strip() for g in s["target_genders"].split(",")]

        if profile["social_category"] not in allowed_cats:
            failed_reasons.append(f"Social category restriction: Reserved exclusively for {', '.join(allowed_cats)}.")
        if profile["gender"] not in allowed_genders:
            failed_reasons.append(f"Gender restriction: Reserved exclusively for {', '.join(allowed_genders)}.")

        # If missed by ONLY 1 adjustable condition (Funding, Age, or Support Filter), add to Near-Miss Advisor
        if len(failed_reasons) == 1:
            near_misses.append({
                "scheme": dict(s),
                "gap_reason": failed_reasons[0]
            })
            continue
        elif len(failed_reasons) > 1:
            continue

        # 100% Eligible -> Compute AI Semantic Relevance Score
        scheme_text = f"{s['scheme_name']} {s['scheme_type']} {s['description']} {s['benefit_details']}"
        nlp_score = _cosine_similarity(user_query, scheme_text)
        final_score = min(99, round(78 + (nlp_score * 55)))

        r1 = f"Category & Location Fit: Eligible as a {profile['social_category']} ({profile['gender']}) entrepreneur in {profile['state']}."
        r2 = f"Scheme Type: Provides {s['scheme_type']} support tailored to your goal."
        reasons = [r1, r2]

        if profile["area_type"] == "Rural" and "rural" in s["benefit_details"].lower():
            reasons.append("Priority Benefit: Qualifies for enhanced rural entrepreneur benefits.")

        status = s["application_status"]
        if s["closing_date"] and s["closing_date"] != "Ongoing" and s["closing_date"] < today_str:
            status = "Closed"

        item = {
            "scheme": dict(s),
            "live_status": status,
            "match_score": final_score,
            "reasons": reasons,
            "documents": [d.strip() for d in s["required_documents"].split(",")]
        }

        if status == "Open":
            open_matches.append(item)
        else:
            closed_matches.append(item)

    open_matches.sort(key=lambda x: x["match_score"], reverse=True)
    closed_matches.sort(key=lambda x: x["match_score"], reverse=True)
    return dict(profile), open_matches, closed_matches, near_misses

def save_user_application(user_id, scheme_id, status="Documents Ready", reference_no="", notes=""):
    conn = get_db_connection()
    conn.execute("""
        INSERT INTO user_applications (user_id, scheme_id, status, reference_no, notes)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, scheme_id) DO UPDATE SET
            status=excluded.status,
            reference_no=excluded.reference_no,
            notes=excluded.notes,
            updated_at=CURRENT_TIMESTAMP
    """, (user_id, scheme_id, status, reference_no, notes))
    conn.commit()
    conn.close()

def get_user_applications(user_id):
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT ua.*, s.scheme_name, s.scheme_code, s.scheme_type, s.official_url, s.gov_level
        FROM user_applications ua
        JOIN schemes s ON ua.scheme_id = s.id
        WHERE ua.user_id = ?
        ORDER BY ua.updated_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_user_application(user_id, app_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM user_applications WHERE id = ? AND user_id = ?", (app_id, user_id))
    conn.commit()
    conn.close()

def get_all_submitted_applications():
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT ua.*, u.full_name, u.email, ep.district, ep.state, ep.social_category,
               ep.business_sector, ep.funding_required,
               s.scheme_name, s.scheme_code, s.scheme_type, s.gov_level
        FROM user_applications ua
        JOIN users u ON ua.user_id = u.id
        LEFT JOIN entrepreneur_profiles ep ON ua.user_id = ep.user_id
        JOIN schemes s ON ua.scheme_id = s.id
        ORDER BY ua.updated_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def officer_update_application(app_id, status, officer_notes):
    conn = get_db_connection()
    conn.execute("""
        UPDATE user_applications
        SET status = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (status, officer_notes, app_id))
    conn.commit()
    conn.close()
