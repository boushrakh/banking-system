# Banking Management System

Simple banking management system built with **Flask**, **MySQL**, **HTML**, **CSS**, and **JavaScript**.

## Features

- User authentication (default admin: `admin` / `admin123`)
- Customer management (add, list)
- Account management (add, list, view)
- Deposit and withdrawal operations
- Transaction history per account and global view

## Setup

1. Create and activate a virtual environment (optional but recommended).
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Ensure MySQL is running and accessible. Configure credentials via environment variables (optional):

   - `DB_HOST` (default: `localhost`)
   - `DB_USER` (default: `root`)
   - `DB_PASSWORD` (default: empty)
   - `DB_NAME` (default: `banking_db`)
   - `FLASK_SECRET_KEY` for session security

4. Run the application:

   ```bash
   python app.py
   ```

On first run, the app will:

- Create the database and tables if they do not exist.
- Create a default admin user (`admin` / `admin123`).

