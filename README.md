2027 Annual Journal
A cozy, full-stack annual journaling web application built with Python (Flask), SQLite, and Chart.js.

Key Features
Personalized workspace and cozy theming with persistent user theme preferences saved to SQLite.
User authentication, session management, and profile settings.
Hybrid feedback system: saves submissions to SQLite (GET /api/admin/feedback) and sends email notifications via smtplib over SSL.
Dynamic Ko-fi support button wired through the backend (enterJournal()).
Security-first configuration using a .env loader and .gitignore to keep secrets and database files out of version control.

Tech Stack
Backend: Python, Flask, SQLite, smtplib
Frontend: HTML5, CSS3, JavaScript, Chart.js

Configuration: .env environment variables, .gitignore

Local Setup
Clone the repository: git clone [https://github.com/afnan-driai/2027-annual-journal.git](https://github.com/afnan-driai/2027-annual-journal.git) and cd 2027-annual-journal
Install dependencies: pip install flask
create a .env file with SMTP_PASSWORD to enable email forwarding
Run the app: python app.py
Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.
Project Structure
app.py — Flask backend, routes, SQLite setup & SMTP helper
static/ — CSS, JavaScript, and assets
templates/ — HTML templates
.gitignore — Excludes .env, *.db, and __pycache__/
README.md
Roadmap
Add live deployment link
Add UI screenshots to the README
Export annual journal entries as PDF

License
MIT
