from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from threading import Timer
import webbrowser

from database import get_db_connection, initialize_database


app = Flask(__name__)
app.secret_key = "taskflow_secret_key_change_this"


# ---------------- DATABASE HELPER ----------------

def query_db(query, values=(), fetch=False):
    connection = get_db_connection()

    if not connection:
        return None

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(query, values)

        if fetch:
            return cursor.fetchall()

        connection.commit()
        return True

    except Exception as e:
        connection.rollback()
        print("Database error:", e)
        return None

    finally:
        cursor.close()
        connection.close()


def get_one(query, values=()):
    results = query_db(query, values, fetch=True)
    return results[0] if results else None


# ---------------- LOGIN REQUIRED ----------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"]

        user = get_one(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["user_id"]
            session["full_name"] = user["full_name"]

            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("index.html", page="login")


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        full_name = request.form["full_name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if not full_name or not email or not password:
            flash("Please complete all required fields.", "danger")

        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")

        elif password != confirm_password:
            flash("Passwords do not match.", "danger")

        else:
            existing_user = get_one(
                "SELECT user_id FROM users WHERE email = %s",
                (email,)
            )

            if existing_user:
                flash("Email is already registered.", "danger")

            else:
                hashed_password = generate_password_hash(password)

                result = query_db(
                    """
                    INSERT INTO users (full_name, email, password)
                    VALUES (%s, %s, %s)
                    """,
                    (full_name, email, hashed_password)
                )

                if result:
                    flash("Registration successful! Please login.", "success")
                    return redirect(url_for("login"))

                flash("Unable to create account.", "danger")

    return render_template("index.html", page="register")


# ---------------- LOGOUT ----------------

@app.route("/logout")
@login_required
def logout():

    session.clear()
    flash("You have successfully logged out.", "success")

    return redirect(url_for("login"))


# ---------------- DASHBOARD ----------------

@app.route("/")
@login_required
def dashboard():

    user_id = session["user_id"]

    total = get_one(
        "SELECT COUNT(*) AS count FROM tasks WHERE user_id = %s",
        (user_id,)
    )

    pending = get_one(
        """SELECT COUNT(*) AS count FROM tasks
           WHERE user_id = %s AND status = 'Pending'""",
        (user_id,)
    )

    progress = get_one(
        """SELECT COUNT(*) AS count FROM tasks
           WHERE user_id = %s AND status = 'In Progress'""",
        (user_id,)
    )

    completed = get_one(
        """SELECT COUNT(*) AS count FROM tasks
           WHERE user_id = %s AND status = 'Completed'""",
        (user_id,)
    )

    tasks = query_db(
        """
        SELECT t.*, c.category_name
        FROM tasks t
        LEFT JOIN categories c
        ON t.category_id = c.category_id
        WHERE t.user_id = %s
        ORDER BY t.task_id DESC
        """,
        (user_id,),
        fetch=True
    ) or []

    categories = query_db(
        "SELECT * FROM categories WHERE user_id = %s ORDER BY category_name",
        (user_id,),
        fetch=True
    ) or []

    edit_task = None
    edit_category = None

    task_id = request.args.get("edit_task", type=int)
    category_id = request.args.get("edit_category", type=int)

    if task_id:
        edit_task = get_one(
            "SELECT * FROM tasks WHERE task_id = %s AND user_id = %s",
            (task_id, user_id)
        )

    if category_id:
        edit_category = get_one(
            "SELECT * FROM categories WHERE category_id = %s AND user_id = %s",
            (category_id, user_id)
        )

    stats = {
        "total": total["count"] if total else 0,
        "pending": pending["count"] if pending else 0,
        "progress": progress["count"] if progress else 0,
        "completed": completed["count"] if completed else 0
    }

    return render_template(
        "index.html",
        page="dashboard",
        tasks=tasks,
        categories=categories,
        stats=stats,
        edit_task=edit_task,
        edit_category=edit_category
    )


# ---------------- ADD TASK ----------------

@app.route("/task/add", methods=["POST"])
@login_required
def add_task():

    user_id = session["user_id"]

    title = request.form["task_title"].strip()
    description = request.form.get("description", "").strip()
    due_date = request.form.get("due_date") or None
    category_id = request.form.get("category_id") or None
    status = request.form.get("status", "Pending")

    if not title:
        flash("Task title is required.", "danger")
        return redirect(url_for("dashboard"))

    if status not in ["Pending", "In Progress", "Completed"]:
        flash("Invalid task status.", "danger")
        return redirect(url_for("dashboard"))

    if category_id:
        category = get_one(
            """SELECT category_id FROM categories
               WHERE category_id = %s AND user_id = %s""",
            (category_id, user_id)
        )

        if not category:
            flash("Invalid category selected.", "danger")
            return redirect(url_for("dashboard"))

    result = query_db(
        """
        INSERT INTO tasks
        (user_id, category_id, task_title, description, due_date, status)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (user_id, category_id, title, description, due_date, status)
    )

    if result:
        flash("Task added successfully!", "success")
    else:
        flash("Unable to add task.", "danger")

    return redirect(url_for("dashboard"))


# ---------------- UPDATE TASK ----------------

@app.route("/task/update/<int:task_id>", methods=["POST"])
@login_required
def update_task(task_id):

    user_id = session["user_id"]

    title = request.form["task_title"].strip()
    description = request.form.get("description", "").strip()
    due_date = request.form.get("due_date") or None
    category_id = request.form.get("category_id") or None
    status = request.form.get("status", "Pending")

    if not title or status not in ["Pending", "In Progress", "Completed"]:
        flash("Please provide valid task information.", "danger")
        return redirect(url_for("dashboard"))

    if category_id:
        category = get_one(
            """SELECT category_id FROM categories
               WHERE category_id = %s AND user_id = %s""",
            (category_id, user_id)
        )

        if not category:
            flash("Invalid category selected.", "danger")
            return redirect(url_for("dashboard"))

    result = query_db(
        """
        UPDATE tasks
        SET category_id = %s,
            task_title = %s,
            description = %s,
            due_date = %s,
            status = %s
        WHERE task_id = %s AND user_id = %s
        """,
        (category_id, title, description, due_date, status, task_id, user_id)
    )

    flash("Task updated successfully!" if result else "Unable to update task.",
          "success" if result else "danger")

    return redirect(url_for("dashboard"))


# ---------------- DELETE TASK ----------------

@app.route("/task/delete/<int:task_id>", methods=["POST"])
@login_required
def delete_task(task_id):

    result = query_db(
        "DELETE FROM tasks WHERE task_id = %s AND user_id = %s",
        (task_id, session["user_id"])
    )

    flash("Task deleted successfully!" if result else "Unable to delete task.",
          "success" if result else "danger")

    return redirect(url_for("dashboard"))


# ---------------- ADD CATEGORY ----------------

@app.route("/category/add", methods=["POST"])
@login_required
def add_category():

    name = request.form["category_name"].strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("dashboard"))

    result = query_db(
        """
        INSERT INTO categories (user_id, category_name, description)
        VALUES (%s, %s, %s)
        """,
        (session["user_id"], name, description)
    )

    flash("Category added successfully!" if result else "Unable to add category.",
          "success" if result else "danger")

    return redirect(url_for("dashboard"))


# ---------------- UPDATE CATEGORY ----------------

@app.route("/category/update/<int:category_id>", methods=["POST"])
@login_required
def update_category(category_id):

    name = request.form["category_name"].strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("dashboard"))

    result = query_db(
        """
        UPDATE categories
        SET category_name = %s, description = %s
        WHERE category_id = %s AND user_id = %s
        """,
        (name, description, category_id, session["user_id"])
    )

    flash("Category updated successfully!" if result else "Unable to update category.",
          "success" if result else "danger")

    return redirect(url_for("dashboard"))


# ---------------- DELETE CATEGORY ----------------

@app.route("/category/delete/<int:category_id>", methods=["POST"])
@login_required
def delete_category(category_id):

    result = query_db(
        "DELETE FROM categories WHERE category_id = %s AND user_id = %s",
        (category_id, session["user_id"])
    )

    flash("Category deleted successfully!" if result else "Unable to delete category.",
          "success" if result else "danger")

    return redirect(url_for("dashboard"))


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    initialize_database()

    Timer(
        1,
        lambda: webbrowser.open_new(
            "http://taskflow.localhost:5000/login"
        )
    ).start()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )