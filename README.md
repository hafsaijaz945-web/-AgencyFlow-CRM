# Digital Agency CRM

A beginner-friendly CRM for a digital marketing agency, built with Flask, SQLAlchemy, and Bootstrap.

## Features
- Dashboard summary cards
- Client create, search, and delete
- Lead create, status update, and delete
- Project create, status update, and delete
- Payment recording and payment history
- SQLite for local development; PostgreSQL supported through `DATABASE_URL`

## Run locally (Windows / VS Code)

1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Open Terminal > New Terminal.
4. Create a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

5. Install packages:

   ```powershell
   pip install -r requirements.txt
   ```

6. Start the app:

   ```powershell
   python app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

The local database file `crm.db` is created automatically on first run.

## Deployment notes

The app can run on a Python web host that supports Gunicorn. For a persistent hosted database, create a PostgreSQL database (for example, a free-tier hosted PostgreSQL provider) and set `DATABASE_URL` in the web service's environment variables. Also set a strong `SECRET_KEY`.

Do not commit real passwords, API keys, or production secrets to GitHub.

## Important first version limitations
This is a learning/portfolio starter project. It does not yet include user login, role permissions, invoice PDFs, email notifications, or automated backups. Add authentication before using it with real customer information.
