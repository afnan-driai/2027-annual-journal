2027 Annual Journal

A full-stack annual journaling web application that lets users track their year, customize cozy themes, manage accounts, and submit feedback stored in a local SQLite database with automatic Gmail SMTP email notifications.

Architecture & Features

Authentication & Profiles: Handles user sign-up, login, session management, and persistent theme preferences stored in SQLite.

Dual Feedback System: Saves every user submission to a local SQLite feedback table for admin review (GET /api/admin/feedback) and simultaneously forwards notifications via Python's built-in smtplib over SSL.

Configuration & Security (app.py, .gitignore): Loads sensitive credentials (such as SMTP_PASSWORD) from a local .env file via a custom load_dotenv_file helper, keeping secrets and .db files out of version control.

Frontend & Support Integration: Built with HTML5, CSS3, JavaScript, and Chart.js visualizations, including a configurable Ko-fi support button wired through the backend.

Tech Stack

Language: Python 3

Database & Email: SQLite, smtplib

Web Framework: Flask, HTML5, CSS3, JavaScript, Chart.js

How to Run Locally
pip install flask
