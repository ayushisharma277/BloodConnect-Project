

from flask import Flask, render_template, request, redirect, session
import sqlite3

app = Flask(__name__)
app.secret_key = "bloodconnect_secret_key"


# Database connection
def get_db_connection():
    conn = sqlite3.connect("bloodconnect.db")
    conn.row_factory = sqlite3.Row
    return conn


# Login page
@app.route("/")
def home():
    if "user_id" in session:
        return redirect("/dashboard")

    return render_template("index.html")

# Registration

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        phone = request.form["phone"].strip()
        age = request.form["age"]
        city = request.form["city"].strip()

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users
                (name, email, password, phone, age, blood_group, city)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (name, email, password, phone, age, "", city))

            conn.commit()

            user = conn.execute(
                "SELECT id, name FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            session["user_id"] = user["id"]
            session["name"] = user["name"]

            return redirect("/dashboard")
        
        except sqlite3.IntegrityError:
            return "Email Already Registered! <a href='/register'>Try Again</a>"

        finally:
            conn.close()

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()

        user = conn.execute("""
            SELECT id, name FROM users
            WHERE email = ? AND password = ?
        """, (email, password)).fetchone()

        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect("/dashboard")

        return "Invalid email or password!"

    return render_template("login.html")


# Dashboard
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/")

    conn = get_db_connection()

    donor_count = conn.execute("""
    SELECT COUNT(*) FROM donor_profiles
    WHERE availability = 'Available'
""").fetchone()[0]

    request_count = conn.execute("""
        SELECT COUNT(*) FROM blood_requests
        WHERE status = 'Pending'
    """).fetchone()[0]

    conn.close()

    return render_template(
        "dashboard.html",
        name=session["name"],
        donor_count=donor_count,
        request_count=request_count
    )


# Request Blood
@app.route("/request-blood", methods=["GET", "POST"])
def request_blood():

    if "user_id" not in session:
        return redirect("/")

    if request.method == "POST":

        patient_name = request.form["patient_name"]
        blood_group = request.form["blood_group"]
        units = request.form["units"]
        hospital = request.form["hospital"]
        city = request.form["city"]
        contact = request.form["contact"]
        required_date = request.form["required_date"]
        is_emergency = request.form["is_emergency"]

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO blood_requests
            (user_id, patient_name, blood_group, units,
             hospital, city, contact, required_date, is_emergency)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            patient_name,
            blood_group,
            units,
            hospital,
            city,
            contact,
            required_date,
            is_emergency
        ))

        conn.commit()
        conn.close()

        return redirect("/my-requests?success=1")

    return render_template("request_blood.html")

# Find Donor
@app.route("/find-donor", methods=["GET", "POST"])
def find_donor():

    if "user_id" not in session:
        return redirect("/")

    blood_group = request.args.get("blood_group", "")
    city = request.args.get("city", "")

    conn = get_db_connection()

    donors = conn.execute("""
        SELECT users.name,
               donor_profiles.blood_group,
               donor_profiles.city,
               donor_profiles.phone,
               donor_profiles.availability
        FROM donor_profiles
        JOIN users
        ON donor_profiles.user_id = users.id
        WHERE donor_profiles.availability = 'Available'
        AND (? = '' OR donor_profiles.blood_group = ?)
        AND (? = '' OR donor_profiles.city LIKE ?)
    """, (
        blood_group,
        blood_group,
        city,
        "%" + city + "%"
    )).fetchall()

    conn.close()

    return render_template(
        "find_donor.html",
        donors=donors,
        blood_group=blood_group,
        city=city
    )


# Donor Requests
@app.route("/donor-requests")
def donor_requests():

    if "user_id" not in session:
        return redirect("/")

    conn = get_db_connection()

    donor = conn.execute("""
        SELECT blood_group, availability
        FROM donor_profiles
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    if not donor or donor["availability"] != "Available":
        conn.close()
        return "Please create an available donor profile first. <a href='/donate-blood'>Become a Donor</a>"

    requests_list = conn.execute("""
        SELECT br.*
        FROM blood_requests br
        LEFT JOIN request_responses rr
        ON br.id = rr.request_id
        AND rr.donor_user_id = ?
        WHERE br.status = 'Pending'
        AND br.user_id != ?
        AND br.blood_group = ?
        AND rr.id IS NULL
        ORDER BY br.created_at DESC
    """, (
        session["user_id"],
        session["user_id"],
        donor["blood_group"]
    )).fetchall()

    conn.close()

    return render_template(
        "donor_requests.html",
        requests=requests_list
    )


# Accept or Reject Blood Request
@app.route("/respond-request/<int:request_id>", methods=["POST"])
def respond_request(request_id):

    if "user_id" not in session:
        return redirect("/")

    response = request.form.get("response")

    if response not in ["Accepted", "Rejected"]:
        return redirect("/donor-requests")

    conn = get_db_connection()

    donor = conn.execute("""
        SELECT blood_group, availability
        FROM donor_profiles
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    blood_request = conn.execute("""
        SELECT * FROM blood_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    if (not donor or donor["availability"] != "Available"
        or not blood_request
        or blood_request["user_id"] == session["user_id"]
        or blood_request["blood_group"] != donor["blood_group"]
        or blood_request["status"] != "Pending"):

        conn.close()
        return redirect("/donor-requests")

    try:
        if response == "Accepted":

            cursor = conn.execute("""
                UPDATE blood_requests
                SET status = 'Accepted'
                WHERE id = ? AND status = 'Pending'
            """, (request_id,))

            if cursor.rowcount == 0:
                conn.close()
                return redirect("/donor-requests")

        conn.execute("""
            INSERT INTO request_responses
            (request_id, donor_user_id, response)
            VALUES (?, ?, ?)
        """, (request_id, session["user_id"], response))

        conn.commit()

    except sqlite3.IntegrityError:
        conn.rollback()

    finally:
        conn.close()

    return redirect("/donor-requests")


# Become a Donor
@app.route("/donate-blood", methods=["GET", "POST"])
def donate_blood():
    if "user_id" not in session:
        return redirect("/")

    conn = get_db_connection()

    if request.method == "POST":
        blood_group = request.form["blood_group"]
        city = request.form["city"].strip()
        phone = request.form["phone"].strip()
        age = request.form["age"]
        availability = request.form["availability"]

        conn.execute("""
            INSERT INTO donor_profiles
            (user_id, blood_group, city, phone, age, availability)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                blood_group = excluded.blood_group,
                city = excluded.city,
                phone = excluded.phone,
                age = excluded.age,
                availability = excluded.availability
        """, (
            session["user_id"], blood_group, city,
            phone, age, availability
        ))

        conn.commit()
        conn.close()
        return redirect("/my-donor-profile")

    donor = conn.execute("""
        SELECT * FROM donor_profiles WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    conn.close()

    return render_template("donate_blood.html", donor=donor)

# My Donor Profile
@app.route("/my-donor-profile")
def my_donor_profile():

    if "user_id" not in session:
        return redirect("/")

    conn = get_db_connection()

    donor = conn.execute("""
        SELECT * FROM donor_profiles
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    conn.close()

    return render_template(
        "my_donor_profile.html",
        donor=donor,
        name=session["name"]
    )

# My Blood Requests
@app.route("/my-requests")
def my_requests():

    if "user_id" not in session:
        return redirect("/")

    conn = get_db_connection()

    requests = conn.execute("""
        SELECT
            br.*,
            (
                SELECT u.name
                FROM request_responses rr
                JOIN users u ON rr.donor_user_id = u.id
                WHERE rr.request_id = br.id
                AND rr.response = 'Accepted'
                LIMIT 1
            ) AS donor_name,

            (
                SELECT dp.phone
                FROM request_responses rr
                JOIN donor_profiles dp ON rr.donor_user_id = dp.user_id
                WHERE rr.request_id = br.id
                AND rr.response = 'Accepted'
                LIMIT 1
            ) AS donor_phone,

            (
                SELECT COUNT(*)
                FROM request_responses rr
                WHERE rr.request_id = br.id
                AND rr.response = 'Rejected'
            ) AS rejected_count

        FROM blood_requests br
        WHERE br.user_id = ?
        ORDER BY br.created_at DESC
    """, (session["user_id"],)).fetchall()
    
    conn.close()

    success = request.args.get("success") == "1"

    return render_template(
        "my_requests.html",
        requests=requests,
        success=success
    )


# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)
