# Marginalized Scheme Matcher

A web-based platform designed to help marginalized and underserved entrepreneurs discover relevant government support schemes, understand their potential eligibility, and organize their application journey.

<p align="center">
  <a href="https://marginalized-scheme-matcher.onrender.com">
    <strong>🌐 Open the Live Application</strong>
  </a>
</p>

## Live Demo

**Application URL:** https://marginalized-scheme-matcher.onrender.com

The application is deployed on Render. The free hosting instance may take a short time to wake up after a period of inactivity.

## Project Overview

Finding suitable government schemes can be difficult when information is spread across different portals and eligibility conditions are not easy to understand. Marginalized Scheme Matcher brings scheme discovery, profile-based matching, application guidance, and progress tracking together in one web application.

Entrepreneurs can create an account, enter their personal and business details, explore available schemes, review matching results, and keep track of schemes they plan to apply for. An administrator can manage the scheme catalogue.

## Key Features

- **User registration and login:** Create an entrepreneur account and securely verify passwords.
- **Entrepreneur profile:** Save details such as state, district, rural or urban area, gender, social category, age, education, business sector, support required, business idea, and funding requirement.
- **Government scheme directory:** Browse the scheme catalogue and view scheme details, benefits, eligibility-related information, required documents, application status, and official links.
- **Eligibility-based scheme matching:** Compare profile information with scheme conditions such as state, age, funding limit, support category, social category, and gender.
- **Match relevance score:** Calculate a text-similarity score to help order schemes that pass the application's eligibility checks.
- **Near-miss suggestions:** Highlight schemes where the matching logic identifies one unmet condition.
- **Application guidance:** View scheme-specific application guidance and required-document information.
- **Application progress tracker:** Save and update application status, reference number, and notes.
- **Project report / DPR support:** Generate a scheme-oriented project report with an estimated financial breakdown based on the profile and scheme benefit information.
- **Administrator dashboard:** Add schemes and enable or disable scheme listings.

## Application Modules

| Module | Description |
|---|---|
| Authentication | Entrepreneur registration, login, logout, and role-based access |
| Entrepreneur Profile | Collects and stores user and business information |
| Scheme Directory | Displays government scheme information and official links |
| Eligibility Matching | Applies profile and scheme-condition checks |
| Recommendation Engine | Calculates relevance scores and sorts matching schemes |
| Near-Miss Advisor | Shows schemes with one unmet matching condition |
| Application Guidance | Displays scheme-specific guidance and document requirements |
| Application Tracker | Records application progress, reference numbers, and notes |
| Project Report Generator | Produces a project report with an estimated financial breakdown |
| Admin Management | Allows administrators to add and manage scheme listings |

## Technology Stack

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript, Jinja2 templates
- **Database:** SQLite
- **Password security:** Werkzeug password hashing utilities
- **Text matching:** Python-based cosine similarity using word-frequency vectors
- **Production server:** Gunicorn
- **Hosting:** Render

## How the Matching Works

The application uses a combination of rule-based eligibility checks and text-based relevance scoring.

1. The entrepreneur completes their profile.
2. The application compares the profile with each active scheme.
3. It checks configured conditions, including applicable state, minimum age, funding limit, requested support type, social category, and gender.
4. Schemes that pass the implemented checks are scored for text relevance using cosine similarity between profile-related text and scheme information.
5. Matching schemes are ordered by score. Schemes with one unmet condition may appear as near-miss suggestions.

**Important:** The displayed match score is an application-generated relevance indicator. It is not an official government eligibility decision, approval, or guarantee of receiving financial assistance. Users should confirm current rules and application availability with the relevant official authority.

## Project Structure

```text
Marginalized_Scheme_Matcher/
├── app.py
├── database.py
├── schemes_data.db
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── main.js
└── templates/
    ├── admin_add_scheme.html
    ├── admin_dashboard.html
    ├── applications.html
    ├── apply_guide.html
    ├── base.html
    ├── browse_schemes.html
    ├── dashboard.html
    ├── index.html
    ├── login.html
    ├── profile.html
    ├── project_report.html
    ├── recommendations.html
    └── register.html
```

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/Sakthi010920/AI-Driven-Scheme-Matching.git
cd AI-Driven-Scheme-Matching/Marginalized_Scheme_Matcher
```

### 2. Create a virtual environment

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install Flask gunicorn
```

### 4. Start the application

```bash
python app.py
```

Open the following address in your browser:

```text
http://127.0.0.1:5000
```

The application initializes its SQLite database when the Flask application starts.

## Deployment

This project is deployed using Render.

The current deployment uses the following settings:

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Root Directory | `Marginalized_Scheme_Matcher` |
| Build Command | `pip install flask gunicorn` |
| Start Command | `gunicorn app:app` |

**Live application:** https://marginalized-scheme-matcher.onrender.com

## Database

SQLite is used to store application data. The database includes tables for:

- User accounts and roles
- Entrepreneur profiles
- Government scheme information
- User application records

The application initializes the required tables and seeds the initial administrator and scheme catalogue when needed.

## Important Notes

- Scheme information, eligibility conditions, benefits, deadlines, and application status can change. Always verify the latest details through the relevant official government portal before applying.
- A recommendation from this application does not constitute an official eligibility certificate or government approval.
- The current deployment uses SQLite. On hosting environments with an ephemeral filesystem, database changes may not survive a restart or redeployment. Persistent storage or a managed database should be configured before relying on the hosted application for long-term user records.
- Before production use, configure a strong secret key through environment variables, disable Flask debug mode, and review administrator access and database handling.
- Do not commit real user records, passwords, secrets, or private information to a public repository.

## Future Improvements

- Migrate to a managed persistent database for production use.
- Move sensitive configuration to environment variables.
- Add stronger automated tests for eligibility and application workflows.
- Improve scheme-data verification and update monitoring.
- Add accessibility and multilingual support enhancements.

## Repository

**GitHub:** https://github.com/Sakthi010920/AI-Driven-Scheme-Matching

## Disclaimer

This project is developed for educational and informational purposes. It is intended to help entrepreneurs explore potentially relevant government schemes. Final eligibility, approval, benefits, and application decisions rest with the respective government departments, financial institutions, and scheme authorities.
