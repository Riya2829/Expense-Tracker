from flask import Flask, render_template, request, redirect, session, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "your_secret_key"  # Replace with a strong secret key

# Define base directory dynamically
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Update paths for PythonAnywhere compatibility
USER_DB = os.path.join(BASE_DIR, "Expense1", "users.db")

# Initialize user database
def init_user_db():
    with sqlite3.connect(USER_DB) as conn:
        cursor = conn.cursor()
        # Create users table
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        # Create user_sessions table
        cursor.execute('''CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            logout_time TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')

# Initialize the database on startup
# init_user_db()

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        with sqlite3.connect(USER_DB) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, password FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()

            if user and check_password_hash(user[1], password):
                session["user_id"] = user[0]
                session["username"] = username

                # Log the login time
                cursor.execute("INSERT INTO user_sessions (user_id, login_time) VALUES (?, ?)", (user[0], datetime.now()))
                conn.commit()

                # Create a personal database for the user if not exists
                user_db_salaried = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_salaried.db")
                user_db_non_salaried = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")

                if not os.path.exists(user_db_salaried):
                    with sqlite3.connect(user_db_salaried) as user_conn:
                        user_cursor = user_conn.cursor()
                        user_cursor.execute('''CREATE TABLE IF NOT EXISTS expenses (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            date TEXT NOT NULL,
                            category TEXT NOT NULL,
                            amount REAL NOT NULL,
                            description TEXT
                        )''')
                if not os.path.exists(user_db_non_salaried):
                    with sqlite3.connect(user_db_non_salaried) as user_conn:
                        user_cursor = user_conn.cursor()
                        user_cursor.execute('''CREATE TABLE IF NOT EXISTS expenses (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            date TEXT NOT NULL,
                            category TEXT NOT NULL,
                            amount REAL NOT NULL,
                            description TEXT
                        )''')
                return redirect(url_for("dashboard"))
            else:
                return render_template("login.html", error="Invalid credentials")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])
        email = request.form.get("email")

        with sqlite3.connect(USER_DB) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO users (username, password, email) VALUES (?, ?, ?)", (username, password, email))
                conn.commit()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                return render_template("register.html", error="Username already exists")
    return render_template("register.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    return render_template("index.html", username=username)

@app.route("/logout")
def logout():
    if "user_id" in session:
        with sqlite3.connect(USER_DB) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE user_sessions SET logout_time = ? WHERE user_id = ? AND logout_time IS NULL",
                           (datetime.now(), session["user_id"]))
            conn.commit()
        session.clear()
    return redirect(url_for("login"))

@app.route("/salaried_mode")
def salaried():
    if "user_id" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    user_db_salaried = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_salaried.db")

    print("Salaried Mode accessed")  # Debug log
    return render_template("salary.html", user_db=user_db_salaried)

@app.route("/non_salaried_mode")
def non_salaried():
    if "user_id" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    user_db_non_salaried = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")

    print("Non-Salaried Mode accessed")  # Debug log
    return render_template("non_salary.html", user_db=user_db_non_salaried)




@app.route("/api/salary/expenses", methods=["GET"])
def fetch_salary_expenses():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_salaried.db")

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, date, category, amount, description FROM expenses")
            expenses = [
                {"id": row[0], "date": row[1], "category": row[2], "amount": row[3], "description": row[4]}
                for row in cursor.fetchall()
            ]
        return {"expenses": expenses}
    except Exception as e:
        return {"error": str(e)}, 500

@app.route("/api/salary/expenses", methods=["POST"])
def add_salary_expense():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_salaried.db")
    data = request.get_json()

    if not data.get("amount") or not data.get("category"):
        return {"error": "Amount and category are required."}, 400

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO expenses (date, category, amount, description) VALUES (?, ?, ?, ?)",
                (datetime.now().strftime("%Y-%m-%d"), data["category"], data["amount"], data.get("description")),
            )
            conn.commit()
        return {"message": "Expense added successfully!"}, 201
    except Exception as e:
        return {"error": str(e)}, 500

@app.route("/api/salary/expenses", methods=["DELETE"])
def delete_salary_expense():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_salaried.db")
    expense_id = request.args.get("id")

    if not expense_id:
        return {"error": "Expense ID is required."}, 400

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            # Attempt to delete the expense with the given ID
            cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            if cursor.rowcount == 0:
                return {"error": "Expense not found or already deleted."}, 404
            conn.commit()
        return {"message": "Expense deleted successfully!"}, 200
    except Exception as e:
        print(f"Error deleting salaried expense: {e}")
        return {"error": str(e)}, 500

@app.route("/api/salary/expenses/total", methods=["GET"])
def fetch_salary_total_amount():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = f"Expense1/user_data/{username}_salaried.db"

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT SUM(amount) FROM expenses")
            total = cursor.fetchone()[0] or 0
        return {"total": total}
    except Exception as e:
        return {"error": str(e)}, 500


@app.route("/api/non_salary/expenses", methods=["GET"])
def fetch_non_salary_expenses():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, date, category, amount, description FROM expenses")
            expenses = [
                {"id": row[0], "date": row[1], "category": row[2], "amount": row[3], "description": row[4]}
                for row in cursor.fetchall()
            ]
        return {"expenses": expenses}
    except Exception as e:
        return {"error": str(e)}, 500

@app.route("/api/non_salary/expenses", methods=["POST"])
def add_non_salary_expense():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")
    data = request.get_json()

    if not data.get("amount") or not data.get("category"):
        return {"error": "Amount and category are required."}, 400

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO expenses (date, category, amount, description) VALUES (?, ?, ?, ?)",
                (datetime.now().strftime("%Y-%m-%d"), data["category"], data["amount"], data.get("description")),
            )
            conn.commit()
        return {"message": "Expense added successfully!"}, 201
    except Exception as e:
        return {"error": str(e)}, 500

@app.route("/api/non_salary/expenses", methods=["DELETE"])
def delete_expense():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")
    expense_id = request.args.get("id")

    if not expense_id:
        return {"error": "Expense ID is required."}, 400

    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            if cursor.rowcount == 0:
                return {"error": "Expense not found or already deleted."}, 404
            conn.commit()
        return {"message": "Expense deleted successfully!"}, 200
    except Exception as e:
        print(f"Error deleting expense: {e}")
        return {"error": str(e)}, 500

@app.route("/api/non_salary/expenses/total", methods=["GET"])
def fetch_total_amount():
    if "user_id" not in session:
        return {"error": "Unauthorized"}, 401

    username = session["username"]
    user_db = os.path.join(BASE_DIR, "Expense1", "user_data", f"{username}_non_salaried.db")



    try:
        with sqlite3.connect(user_db) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT SUM(amount) FROM expenses")
            total = cursor.fetchone()[0] or 0
        return {"total": total}
    except Exception as e:
        return {"error": str(e)}, 500


if __name__ == "__main__":
    app.run(debug=True)