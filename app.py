from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from mysql.connector import Error
from functools import wraps
import os
import random
import secrets
from datetime import date, timedelta
import calendar


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.environ.get("SECRET_KEY", secrets.token_hex(32)))
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SECURE"] = False  # Set True in production when using HTTPS
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.permanent_session_lifetime = timedelta(days=7)

    app.config["DB_HOST"] = os.environ.get("DB_HOST", "localhost")
    app.config["DB_USER"] = os.environ.get("DB_USER", "root")
    app.config["DB_PASSWORD"] = os.environ.get("DB_PASSWORD", "")
    app.config["DB_NAME"] = os.environ.get("DB_NAME", "banking_db")

    def get_db_connection():
        return mysql.connector.connect(
            host=app.config["DB_HOST"],
            user=app.config["DB_USER"],
            password=app.config["DB_PASSWORD"],
            database=app.config["DB_NAME"],
        )

    def init_db():
        try:
            conn = mysql.connector.connect(
                host=app.config["DB_HOST"],
                user=app.config["DB_USER"],
                password=app.config["DB_PASSWORD"],
            )
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {app.config['DB_NAME']}")
            cursor.close()
            conn.close()

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    name VARCHAR(255),
                    email VARCHAR(255) UNIQUE,
                    phone VARCHAR(50),
                    role VARCHAR(20) DEFAULT 'user',
                    email_notifications BOOLEAN DEFAULT TRUE,
                    sms_notifications BOOLEAN DEFAULT FALSE,
                    theme VARCHAR(20) DEFAULT 'light',
                    language VARCHAR(10) DEFAULT 'en',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) UNIQUE,
                    phone VARCHAR(50),
                    address VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    customer_id INT NOT NULL,
                    account_number VARCHAR(50) UNIQUE NOT NULL,
                    account_type VARCHAR(50) NOT NULL,
                    balance DECIMAL(15, 2) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    account_id INT NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    transaction_type ENUM('DEPOSIT', 'WITHDRAWAL') NOT NULL,
                    description VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS payments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    account_id INT NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    beneficiary VARCHAR(255) NOT NULL,
                    reason VARCHAR(255),
                    status ENUM('PENDING', 'COMPLETED', 'FAILED') DEFAULT 'PENDING',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
                )
                """
            )

            # Add missing columns to users table if they don't exist
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS name VARCHAR(255)")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(255) UNIQUE")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(50)")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) DEFAULT 'user'")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS email_notifications BOOLEAN DEFAULT TRUE")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS sms_notifications BOOLEAN DEFAULT FALSE")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS theme VARCHAR(20) DEFAULT 'light'")
                cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS language VARCHAR(10) DEFAULT 'en'")
            except Error as e:
                print(f"Warning: Could not alter users table: {e}")

            cursor.execute("SELECT COUNT(*) FROM users")
            (user_count,) = cursor.fetchone()
            if user_count == 0:
                cursor.execute(
                    "INSERT INTO users (username, password_hash, name, email, phone, role) VALUES (%s, %s, %s, %s, %s, %s)",
                    ("admin", generate_password_hash("admin123", method="pbkdf2:sha256", salt_length=16), "Administrator", "admin@banking.com", "+1234567890", "admin"),
                )

            conn.commit()
            cursor.close()
            conn.close()
        except Error as e:
            print(f"Error initializing database: {e}")

    def login_required(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped_view

    def generate_csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        return session["csrf_token"]

    def validate_csrf_token(csrf_token):
        expected = session.get("csrf_token")
        return bool(csrf_token and expected and secrets.compare_digest(csrf_token, expected))

    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = request.form.get("csrf_token")
            if not validate_csrf_token(token):
                flash("Security validation failed. Please try again.", "danger")
                if request.endpoint == "login":
                    return redirect(url_for("login"))
                return redirect(request.referrer or url_for("dashboard"))

    app.jinja_env.globals["csrf_token"] = generate_csrf_token

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username")
            password = request.form.get("password")
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(
                    "SELECT id, username, password_hash, role FROM users WHERE username = %s",
                    (username,),
                )
                user = cursor.fetchone()
                cursor.close()
                conn.close()
            except Error as e:
                flash("Database error. Please try again.", "danger")
                print(e)
                return render_template("login.html")

            if user and check_password_hash(user["password_hash"], password):
                session.permanent = True
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user.get("role", "user")
                return redirect(url_for("dashboard"))
            else:
                flash("Invalid username or password", "danger")

        return render_template("login.html")

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password")
            confirm_password = request.form.get("confirm_password")

            # Validation des champs requis
            if not name:
                flash("Full name is required", "danger")
                return render_template("signup.html")

            if not email:
                flash("Email is required", "danger")
                return render_template("signup.html")

            if not phone:
                flash("Phone number is required", "danger")
                return render_template("signup.html")

            if not password:
                flash("Password is required", "danger")
                return render_template("signup.html")

            # Validation du format email
            import re
            email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
            if not re.match(email_pattern, email):
                flash("Please enter a valid email address", "danger")
                return render_template("signup.html")

            # Validation du mot de passe
            if len(password) < 8:
                flash("Password must be at least 8 characters long", "danger")
                return render_template("signup.html")

            if not re.search(r'[A-Z]', password):
                flash("Password must contain at least one uppercase letter", "danger")
                return render_template("signup.html")

            if not re.search(r'[a-z]', password):
                flash("Password must contain at least one lowercase letter", "danger")
                return render_template("signup.html")

            if not re.search(r'\d', password):
                flash("Password must contain at least one number", "danger")
                return render_template("signup.html")

            if password != confirm_password:
                flash("Passwords do not match", "danger")
                return render_template("signup.html")

            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)

                # Vérifier si l'email existe déjà
                cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
                if cursor.fetchone():
                    flash("Email is already registered", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("signup.html")

                # Vérifier si le téléphone existe déjà
                cursor.execute("SELECT id FROM users WHERE phone = %s", (phone,))
                if cursor.fetchone():
                    flash("Phone number is already registered", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("signup.html")

                # Générer un username unique basé sur l'email
                username_base = email.split('@')[0]
                username = username_base
                counter = 1
                while True:
                    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
                    if not cursor.fetchone():
                        break
                    username = f"{username_base}{counter}"
                    counter += 1

                # Hasher le mot de passe
                password_hash = generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)

                # Insérer le nouvel utilisateur
                cursor.execute(
                    "INSERT INTO users (username, password_hash, name, email, phone) VALUES (%s, %s, %s, %s, %s)",
                    (username, password_hash, name, email, phone)
                )

                conn.commit()
                cursor.close()
                conn.close()

                flash("Account created successfully! You can now log in.", "success")
                return redirect(url_for("login"))

            except Error as e:
                flash("Database error. Please try again.", "danger")
                print(e)
                return render_template("signup.html")

        return render_template("signup.html")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    def _last_n_month_keys(n=6):
        """Return list of 'YYYY-MM' strings for the last n calendar months (oldest first)."""
        keys = []
        y, m = date.today().year, date.today().month
        for _ in range(n):
            keys.insert(0, f"{y}-{m:02d}")
            if m == 1:
                y, m = y - 1, 12
            else:
                m -= 1
        return keys

    @app.route("/")
    @login_required
    def dashboard():
        customers_count = accounts_count = transactions_count = 0
        income_total = expense_total = total_balance = 0.0
        recent_transactions = []
        chart_labels = []
        chart_income = []
        chart_expense = []
        donut_labels = []
        donut_values = []
        donut_colors = []

        categories = [
            "Shopping",
            "Transfer",
            "Bills",
            "Salary",
            "Food",
            "Entertainment",
            "Health",
            "Travel",
        ]
        statuses_pool = ["Completed", "Pending", "Declined"]

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("SELECT COUNT(*) AS c FROM customers")
            customers_count = cursor.fetchone()["c"]
            cursor.execute("SELECT COUNT(*) AS c FROM accounts")
            accounts_count = cursor.fetchone()["c"]
            cursor.execute("SELECT COUNT(*) AS c FROM transactions")
            transactions_count = cursor.fetchone()["c"]

            cursor.execute(
                "SELECT COALESCE(SUM(balance), 0) AS t FROM accounts"
            )
            total_balance = float(cursor.fetchone()["t"] or 0)

            cursor.execute(
                "SELECT COALESCE(SUM(amount), 0) AS t FROM transactions WHERE transaction_type = 'DEPOSIT'"
            )
            income_total = float(cursor.fetchone()["t"] or 0)

            cursor.execute(
                "SELECT COALESCE(SUM(amount), 0) AS t FROM transactions WHERE transaction_type = 'WITHDRAWAL'"
            )
            expense_total = float(cursor.fetchone()["t"] or 0)

            cursor.execute(
                """
                SELECT DATE_FORMAT(created_at, '%Y-%m') AS ym,
                    SUM(CASE WHEN transaction_type = 'DEPOSIT' THEN amount ELSE 0 END) AS inc,
                    SUM(CASE WHEN transaction_type = 'WITHDRAWAL' THEN amount ELSE 0 END) AS exp
                FROM transactions
                WHERE created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
                GROUP BY ym ORDER BY ym
                """
            )
            monthly_rows = cursor.fetchall()
            month_map = {r["ym"]: r for r in monthly_rows}

            month_keys = _last_n_month_keys(6)
            chart_labels = []
            chart_income = []
            chart_expense = []
            for ym in month_keys:
                y, mo = int(ym[:4]), int(ym[5:7])
                chart_labels.append(f"{calendar.month_abbr[mo]} {y}")
                row = month_map.get(ym)
                if row:
                    chart_income.append(float(row["inc"] or 0))
                    chart_expense.append(float(row["exp"] or 0))
                else:
                    chart_income.append(0.0)
                    chart_expense.append(0.0)

            cursor.execute(
                """
                SELECT account_type, COALESCE(SUM(balance), 0) AS total
                FROM accounts
                GROUP BY account_type
                """
            )
            acc_rows = cursor.fetchall()
            palette = ["#6366f1", "#10b981", "#3b82f6", "#f59e0b", "#ec4899"]
            for i, r in enumerate(acc_rows):
                donut_labels.append(r["account_type"] or "Other")
                donut_values.append(float(r["total"] or 0))
                donut_colors.append(palette[i % len(palette)])

            if not donut_labels:
                donut_labels = ["No accounts"]
                donut_values = [1.0]
                donut_colors = ["#e2e8f0"]

            cursor.execute(
                """
                SELECT t.*, a.account_number, c.name AS customer_name
                FROM transactions t
                JOIN accounts a ON t.account_id = a.id
                JOIN customers c ON a.customer_id = c.id
                ORDER BY t.created_at DESC
                LIMIT 12
                """
            )
            recent_transactions = cursor.fetchall()

            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            month_keys = _last_n_month_keys(6)
            chart_labels = [
                f"{calendar.month_abbr[int(k[5:7])]} {int(k[:4])}" for k in month_keys
            ]
            chart_income = [0.0] * 6
            chart_expense = [0.0] * 6
            if not donut_labels:
                donut_labels = ["—"]
                donut_values = [1.0]
                donut_colors = ["#e2e8f0"]

        for tx in recent_transactions:
            if not tx.get("category"):
                tx["category"] = random.choice(categories)
            if not tx.get("status"):
                tx["status"] = random.choice(statuses_pool)

        recent_transactions_count = len(recent_transactions)
        recent_activity = recent_transactions[:5]

        return render_template(
            "dashboard.html",
            customers_count=customers_count,
            accounts_count=accounts_count,
            transactions_count=transactions_count,
            income_total=income_total,
            expense_total=expense_total,
            total_balance=total_balance,
            recent_transactions=recent_transactions,
            recent_transactions_count=recent_transactions_count,
            recent_activity=recent_activity,
            chart_labels=chart_labels,
            chart_income=chart_income,
            chart_expense=chart_expense,
            donut_labels=donut_labels,
            donut_values=donut_values,
            donut_colors=donut_colors,
        )

    @app.route("/payments", methods=["GET", "POST"])
    @login_required
    def payments():
        user_id = session.get("user_id")
        
        if request.method == "POST":
            account_id = request.form.get("account_id")
            amount = request.form.get("amount")
            beneficiary = request.form.get("beneficiary", "").strip()
            reason = request.form.get("reason", "").strip()
            
            # Validation
            try:
                amount = float(amount)
                if amount <= 0:
                    flash("Amount must be greater than 0", "danger")
                    return redirect(url_for("payments"))
            except ValueError:
                flash("Invalid amount", "danger")
                return redirect(url_for("payments"))
            
            if not beneficiary:
                flash("Beneficiary is required", "danger")
                return redirect(url_for("payments"))
            
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                
                # Check if account belongs to user (assuming user can access accounts they created or are associated with)
                # For simplicity, we'll allow payments from any account for now
                cursor.execute("SELECT balance FROM accounts WHERE id = %s", (account_id,))
                account = cursor.fetchone()
                
                if not account:
                    flash("Invalid account", "danger")
                    cursor.close()
                    conn.close()
                    return redirect(url_for("payments"))
                
                if account["balance"] < amount:
                    flash("Insufficient balance", "danger")
                    cursor.close()
                    conn.close()
                    return redirect(url_for("payments"))
                
                # Create payment
                cursor.execute(
                    "INSERT INTO payments (user_id, account_id, amount, beneficiary, reason) VALUES (%s, %s, %s, %s, %s)",
                    (user_id, account_id, amount, beneficiary, reason)
                )
                
                # Deduct from account balance
                cursor.execute(
                    "UPDATE accounts SET balance = balance - %s WHERE id = %s",
                    (amount, account_id)
                )
                
                # Record transaction
                cursor.execute(
                    "INSERT INTO transactions (account_id, amount, transaction_type, description) VALUES (%s, %s, 'WITHDRAWAL', %s)",
                    (account_id, amount, f"Payment to {beneficiary}")
                )
                
                conn.commit()
                flash("Payment initiated successfully", "success")
                
                cursor.close()
                conn.close()
                
            except Error as e:
                flash("Database error. Please try again.", "danger")
                print(e)
            
            return redirect(url_for("payments"))
        
        # GET request - load payments and accounts
        payments_list = []
        accounts = []
        search_query = request.args.get("search", "").strip()
        date_filter = request.args.get("date", "").strip()
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            # Get user's accounts
            cursor.execute("SELECT id, account_number, balance FROM accounts")
            accounts = cursor.fetchall()
            
            # Build query for payments
            query = """
                SELECT p.*, a.account_number, DATE_FORMAT(p.created_at, '%Y-%m-%d %H:%i') as formatted_date
                FROM payments p
                JOIN accounts a ON p.account_id = a.id
                WHERE p.user_id = %s
            """
            params = [user_id]
            
            if search_query:
                query += " AND (p.beneficiary LIKE %s OR p.reason LIKE %s)"
                params.extend([f"%{search_query}%", f"%{search_query}%"])
            
            if date_filter:
                query += " AND DATE(p.created_at) = %s"
                params.append(date_filter)
            
            query += " ORDER BY p.created_at DESC"
            
            cursor.execute(query, params)
            payments_list = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
        except Error as e:
            flash("Database error. Please try again.", "danger")
            print(e)
        
        return render_template("payments.html", 
                             payments=payments_list, 
                             accounts=accounts,
                             search_query=search_query,
                             date_filter=date_filter)

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        user_id = session.get("user_id")
        
        if request.method == "POST":
            action = request.form.get("action")
            
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                
                if action == "update_profile":
                    name = request.form.get("name", "").strip()
                    email = request.form.get("email", "").strip()
                    phone = request.form.get("phone", "").strip()
                    
                    # Validate email format
                    import re
                    if email and not re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', email):
                        flash("Invalid email format", "danger")
                        return redirect(url_for("settings"))
                    
                    # Check if email is already taken by another user
                    if email:
                        cursor.execute("SELECT id FROM users WHERE email = %s AND id != %s", (email, user_id))
                        if cursor.fetchone():
                            flash("Email is already in use", "danger")
                            return redirect(url_for("settings"))
                    
                    cursor.execute(
                        "UPDATE users SET name = %s, email = %s, phone = %s WHERE id = %s",
                        (name, email, phone, user_id)
                    )
                    conn.commit()
                    flash("Profile updated successfully", "success")
                    
                elif action == "change_password":
                    current_password = request.form.get("current_password")
                    new_password = request.form.get("new_password")
                    confirm_password = request.form.get("confirm_password")
                    
                    # Get current user password hash
                    cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
                    user = cursor.fetchone()
                    
                    if not check_password_hash(user["password_hash"], current_password):
                        flash("Current password is incorrect", "danger")
                        return redirect(url_for("settings"))
                    
                    if new_password != confirm_password:
                        flash("New passwords do not match", "danger")
                        return redirect(url_for("settings"))
                    
                    if len(new_password) < 6:
                        flash("New password must be at least 6 characters long", "danger")
                        return redirect(url_for("settings"))
                    
                    new_password_hash = generate_password_hash(new_password, method="pbkdf2:sha256", salt_length=16)
                    cursor.execute(
                        "UPDATE users SET password_hash = %s WHERE id = %s",
                        (new_password_hash, user_id)
                    )
                    conn.commit()
                    flash("Password changed successfully", "success")
                    
                elif action == "update_preferences":
                    email_notifications = request.form.get("email_notifications") == "on"
                    sms_notifications = request.form.get("sms_notifications") == "on"
                    theme = request.form.get("theme", "light")
                    language = request.form.get("language", "en")
                    
                    cursor.execute(
                        "UPDATE users SET email_notifications = %s, sms_notifications = %s, theme = %s, language = %s WHERE id = %s",
                        (email_notifications, sms_notifications, theme, language, user_id)
                    )
                    conn.commit()
                    flash("Preferences updated successfully", "success")
                
                cursor.close()
                conn.close()
                
            except Error as e:
                flash("Database error. Please try again.", "danger")
                print(e)
            
            return redirect(url_for("settings"))
        
        # GET request - load user data
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT name, email, phone, email_notifications, sms_notifications, theme, language FROM users WHERE id = %s",
                (user_id,)
            )
            user_data = cursor.fetchone()
            cursor.close()
            conn.close()
        except Error as e:
            flash("Database error. Please try again.", "danger")
            print(e)
            user_data = {}
        
        return render_template("settings.html", 
                             username=session.get("username"), 
                             user_data=user_data)

    @app.route("/customers")
    @login_required
    def list_customers():
        search_query = request.args.get("search", "").strip()
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            query = """
                SELECT
                    c.*,
                    (SELECT COUNT(*) FROM accounts a WHERE a.customer_id = c.id) AS accounts_count
                FROM customers c
            """
            params = []
            if search_query:
                query += " WHERE c.name LIKE %s OR c.email LIKE %s"
                params.extend([f"%{search_query}%", f"%{search_query}%"])
            query += " ORDER BY c.created_at DESC"
            cursor.execute(query, params)
            customers = cursor.fetchall()
            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            customers = []
        for customer in customers:
            accounts_count = customer.get("accounts_count") or 0
            customer["status"] = "Actif" if int(accounts_count) > 0 else "Inactif"
        return render_template("customers.html", customers=customers, search_query=search_query)

    @app.route("/customers/<int:customer_id>")
    @login_required
    def customer_detail(customer_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT c.* FROM customers c WHERE c.id = %s",
                (customer_id,),
            )
            customer = cursor.fetchone()
            if customer:
                cursor.execute(
                    """
                    SELECT
                        a.*
                    FROM accounts a
                    WHERE a.customer_id = %s
                    ORDER BY a.created_at DESC
                    """,
                    (customer_id,),
                )
                accounts = cursor.fetchall()
            else:
                accounts = []
            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            customer = None
            accounts = []

        if not customer:
            flash("Customer not found", "danger")
            return redirect(url_for("list_customers"))

        accounts_count = len(accounts)
        customer["accounts_count"] = accounts_count
        customer["status"] = "Actif" if accounts_count > 0 else "Inactif"
        return render_template(
            "customer_detail.html",
            customer=customer,
            accounts=accounts,
            accounts_count=accounts_count,
        )

    @app.route("/customers/add", methods=["GET", "POST"])
    @login_required
    def add_customer():
        customer = {
            "name": "",
            "email": "",
            "phone": "",
            "address": "",
        }
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()

            customer.update({"name": name, "email": email, "phone": phone, "address": address})

            import re
            email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
            phone_pattern = r'^[0-9+\-\s]{7,20}$'

            if not name:
                flash("Name is required", "danger")
                return render_template("customer_form.html", customer=customer)

            if not email or not re.match(email_pattern, email):
                flash("A valid email address is required", "danger")
                return render_template("customer_form.html", customer=customer)

            if not phone or not re.match(phone_pattern, phone):
                flash("A valid phone number is required", "danger")
                return render_template("customer_form.html", customer=customer)

            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT id FROM customers WHERE email = %s", (email,))
                if cursor.fetchone():
                    flash("This email is already used", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("customer_form.html", customer=customer)

                cursor.execute("SELECT id FROM customers WHERE phone = %s", (phone,))
                if cursor.fetchone():
                    flash("This phone number is already used", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("customer_form.html", customer=customer)

                cursor.execute(
                    "INSERT INTO customers (name, email, phone, address) VALUES (%s, %s, %s, %s)",
                    (name, email, phone, address),
                )
                conn.commit()
                cursor.close()
                conn.close()
                flash("Customer added successfully", "success")
                return redirect(url_for("list_customers"))
            except Error as e:
                print(e)
                flash("Error adding customer", "danger")
        return render_template("customer_form.html", customer=customer)

    @app.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_customer(customer_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM customers WHERE id = %s", (customer_id,))
            customer = cursor.fetchone()
            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            customer = None

        if not customer:
            flash("Customer not found", "danger")
            return redirect(url_for("list_customers"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()

            import re
            email_pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
            phone_pattern = r'^[0-9+\-\s]{7,20}$'

            if not name:
                flash("Name is required", "danger")
                return render_template("customer_form.html", customer=customer)

            if not email or not re.match(email_pattern, email):
                flash("A valid email address is required", "danger")
                return render_template("customer_form.html", customer=customer)

            if not phone or not re.match(phone_pattern, phone):
                flash("A valid phone number is required", "danger")
                return render_template("customer_form.html", customer=customer)

            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(
                    "SELECT id FROM customers WHERE email = %s AND id != %s",
                    (email, customer_id),
                )
                if cursor.fetchone():
                    flash("This email is already used", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("customer_form.html", customer=customer)

                cursor.execute(
                    "SELECT id FROM customers WHERE phone = %s AND id != %s",
                    (phone, customer_id),
                )
                if cursor.fetchone():
                    flash("This phone number is already used", "danger")
                    cursor.close()
                    conn.close()
                    return render_template("customer_form.html", customer=customer)

                cursor.execute(
                    "UPDATE customers SET name = %s, email = %s, phone = %s, address = %s WHERE id = %s",
                    (name, email, phone, address, customer_id),
                )
                conn.commit()
                cursor.close()
                conn.close()
                flash("Customer updated successfully", "success")
                return redirect(url_for("list_customers"))
            except Error as e:
                print(e)
                flash("Error updating customer", "danger")

        return render_template("customer_form.html", customer=customer, editing=True)

    @app.route("/customers/<int:customer_id>/delete", methods=["POST"])
    @login_required
    def delete_customer(customer_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if not cursor.fetchone():
                flash("Customer not found", "danger")
                cursor.close()
                conn.close()
                return redirect(url_for("list_customers"))
            cursor.execute("DELETE FROM customers WHERE id = %s", (customer_id,))
            conn.commit()
            cursor.close()
            conn.close()
            flash("Customer deleted successfully", "success")
        except Error as e:
            print(e)
            flash("Error deleting customer", "danger")
        return redirect(url_for("list_customers"))

    @app.route("/accounts")
    @login_required
    def list_accounts():
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT a.*, c.name AS customer_name
                FROM accounts a
                JOIN customers c ON a.customer_id = c.id
                ORDER BY a.created_at DESC
                """
            )
            accounts = cursor.fetchall()
            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            accounts = []
        total_accounts = len(accounts)
        savings_accounts = 0
        for account in accounts:
            acc_type = (account.get("account_type") or "").lower()
            if "epargne" in acc_type or "savings" in acc_type:
                account["type_label"] = "Epargne"
                savings_accounts += 1
            else:
                account["type_label"] = "Courant"
            bal = float(account.get("balance") or 0)
            account["status"] = "Actif" if bal > 0 else "Inactif"
        current_accounts = total_accounts - savings_accounts
        return render_template(
            "accounts.html",
            accounts=accounts,
            total_accounts=total_accounts,
            savings_accounts=savings_accounts,
            current_accounts=current_accounts,
        )

    @app.route("/accounts/<int:account_id>/freeze")
    @login_required
    def freeze_account(account_id):
        flash("Geler le compte: action simulee.", "warning")
        return redirect(url_for("account_detail", account_id=account_id))

    @app.route("/accounts/<int:account_id>/modify")
    @login_required
    def modify_account(account_id):
        flash("Modifier le compte: action simulee.", "warning")
        return redirect(url_for("account_detail", account_id=account_id))

    @app.route("/accounts/add", methods=["GET", "POST"])
    @login_required
    def add_account():
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id, name FROM customers ORDER BY name")
            customers = cursor.fetchall()
        except Error as e:
            print(e)
            customers = []

        if request.method == "POST":
            customer_id = request.form.get("customer_id")
            account_number = request.form.get("account_number")
            account_type = request.form.get("account_type")
            initial_deposit = request.form.get("initial_deposit") or 0
            try:
                initial_deposit = float(initial_deposit)
            except ValueError:
                initial_deposit = 0

            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO accounts (customer_id, account_number, account_type, balance)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (customer_id, account_number, account_type, initial_deposit),
                )
                account_id = cursor.lastrowid
                if initial_deposit > 0:
                    cursor.execute(
                        """
                        INSERT INTO transactions (account_id, amount, transaction_type, description)
                        VALUES (%s, %s, 'DEPOSIT', %s)
                        """,
                        (account_id, initial_deposit, "Initial deposit"),
                    )
                conn.commit()
                cursor.close()
                conn.close()
                flash("Account created successfully", "success")
                return redirect(url_for("list_accounts"))
            except Error as e:
                print(e)
                flash("Error creating account", "danger")

        return render_template("account_form.html", customers=customers)

    @app.route("/accounts/<int:account_id>", methods=["GET", "POST"])
    @login_required
    def account_detail(account_id):
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            if request.method == "POST":
                action = request.form.get("action")
                amount = float(request.form.get("amount") or 0)
                description = request.form.get("description") or ""
                cursor.execute("SELECT balance FROM accounts WHERE id = %s", (account_id,))
                row = cursor.fetchone()
                if not row:
                    flash("Account not found", "danger")
                else:
                    balance = row["balance"]
                    if action == "deposit":
                        new_balance = balance + amount
                        tx_type = "DEPOSIT"
                    else:
                        if amount > balance:
                            flash("Insufficient funds", "danger")
                            return redirect(url_for("account_detail", account_id=account_id))
                        new_balance = balance - amount
                        tx_type = "WITHDRAWAL"

                    cursor2 = conn.cursor()
                    cursor2.execute(
                        "UPDATE accounts SET balance = %s WHERE id = %s",
                        (new_balance, account_id),
                    )
                    cursor2.execute(
                        """
                        INSERT INTO transactions (account_id, amount, transaction_type, description)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (account_id, amount, tx_type, description),
                    )
                    conn.commit()
                    cursor2.close()
                    flash("Transaction completed", "success")

            cursor.execute(
                """
                SELECT a.*, c.name AS customer_name
                FROM accounts a
                JOIN customers c ON a.customer_id = c.id
                WHERE a.id = %s
                """,
                (account_id,),
            )
            account = cursor.fetchone()

            cursor.execute(
                """
                SELECT * FROM transactions
                WHERE account_id = %s
                ORDER BY created_at DESC
                """,
                (account_id,),
            )
            transactions = cursor.fetchall()

            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            flash("Error loading account", "danger")
            account = None
            transactions = []

        if not account:
            return redirect(url_for("list_accounts"))

        return render_template(
            "account_detail.html", account=account, transactions=transactions
        )

    @app.route("/transactions")
    @login_required
    def all_transactions():
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT t.*, a.account_number, c.name AS customer_name
                FROM transactions t
                JOIN accounts a ON t.account_id = a.id
                JOIN customers c ON a.customer_id = c.id
                ORDER BY t.created_at DESC
                LIMIT 200
                """
            )
            transactions = cursor.fetchall()
            cursor.close()
            conn.close()
        except Error as e:
            print(e)
            transactions = []

        categories = [
            "Shopping",
            "Transfer",
            "Bills",
            "Salary",
            "Food",
            "Entertainment",
            "Health",
            "Travel",
        ]
        statuses = ["Completed", "Pending", "Declined"]

        total_income = 0.0
        total_expense = 0.0
        total_volume = 0.0
        completed_count = 0

        for tx in transactions:
            if "category" not in tx or not tx.get("category"):
                tx["category"] = random.choice(categories)
            if "status" not in tx or not tx.get("status"):
                tx["status"] = random.choice(statuses)

            amount = float(tx.get("amount") or 0)
            total_volume += amount
            if tx.get("transaction_type") == "DEPOSIT":
                total_income += amount
            else:
                total_expense += amount
            if tx.get("status") == "Completed":
                completed_count += 1

        stats = {
            "total_income": total_income,
            "total_expense": total_expense,
            "total_volume": total_volume,
            "completed_count": completed_count,
            "card_1_last4": random.randint(1000, 9999),
            "card_2_last4": random.randint(1000, 9999),
            "card_3_last4": random.randint(1000, 9999),
            "card_4_last4": random.randint(1000, 9999),
        }

        return render_template(
            "transactions.html",
            transactions=transactions,
            total_amount=total_volume,
            stats=stats,
        )

    init_db()
    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)

