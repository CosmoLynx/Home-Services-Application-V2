from flask import request, render_template, redirect, url_for, flash, Response
from flask import current_app as app
from application.database import execute_query
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import os

# -------------------- PROFESSIONAL LOGIN --------------------
@app.route('/professional/login', methods=["GET", "POST"])
def professional_login():
    if request.method == "GET":
        return render_template('professional_login.html')

    email = request.form.get("email")
    password = request.form.get("password")

    professional = execute_query(
        "SELECT professional_id, password FROM professional WHERE email_id = %s;",
        (email,), fetchone=True
    )
    if not professional:
        flash("User not found")
        return redirect(url_for('professional_login'))

    if professional["password"] != password:
        flash("Invalid password")
        return redirect(url_for('professional_login'))

    execute_query(
        "UPDATE professional SET login_status = 1 WHERE professional_id = %s;",
        (professional["professional_id"],)
    )
    return redirect(url_for('professional_dashboard', professional_id=professional["professional_id"]))


# -------------------- PROFESSIONAL SIGNUP --------------------
@app.route('/professional/sign_up', methods=["GET", "POST"])
def professional_signup():
    if request.method == "GET":
        service_type = request.args.get('type')
        if not service_type:
            flash("Please select service type for continuing signing up.")
            return render_template('professional_signup.html')

        services = execute_query("SELECT * FROM service WHERE type = %s;", (service_type,), fetch=True)
        if not services:
            flash("Thank you for your interest! Currently, that service isn't available.")
            return render_template('professional_signup.html')

        return render_template('professional_signup.html', services=services)

    name = request.form.get("name")
    address = request.form.get("address")
    phone_no = request.form.get("phone_no")
    city = request.form.get("city")
    pincode = request.form.get("pincode")
    email = request.form.get("email")
    password = request.form.get("password")
    service_id = request.form.get("service_id")
    experience = request.form.get("experience")
    file = request.files["resume"].read()

    existing = execute_query("SELECT 1 FROM professional WHERE email_id = %s;", (email,), fetchone=True)
    if existing:
        flash("Email already exists")
        return redirect(url_for('professional_signup'))

    execute_query("""
        INSERT INTO professional (name, address, phone_no, city, pincode, email_id, password, service_id, experience, resume, status, login_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'under-verification', 0);
    """, (name, address, phone_no, city, pincode, email, password, service_id, experience, file))

    flash("Successfully registered! HomeVibes awaits you. Login now!")
    return redirect(url_for('professional_login'))


# -------------------- PROFESSIONAL PROFILE --------------------
@app.route('/professional/<professional_id>')
def professional(professional_id):
    # Fetch professional details (including service name)
    professional = execute_query("""
        SELECT 
            p.professional_id,
            p.name,
            p.email_id,
            p.phone_no,
            p.address,
            p.city,
            p.pincode,
            p.experience,
            p.resume,
            p.rating,
            p.status,
            s.service_id,
            s.name AS service_name
        FROM professional p
        LEFT JOIN service s ON p.service_id = s.service_id
        WHERE p.professional_id = %s;
    """, (professional_id,), fetchone=True)

    if not professional:
        return render_template('dne.html', field='Professional')

    # Fetch service history (requests handled by this professional)
    requests = execute_query("""
        SELECT 
            sr.request_id,
            s.name AS service_name,
            sr.request_date,
            sr.request_status
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        JOIN professional_requests pr ON sr.request_id = pr.request_id
        WHERE pr.professional_id = %s
        ORDER BY sr.request_date DESC;
    """, (professional_id,), fetch=True)

    # Fetch all feedback (ratings) given by customers to this professional
    ratings = execute_query("""
        SELECT 
            r.rrequest_id,
            r.rcustomer_id,
            r.stars,
            r.comments
        FROM professional_rating r
        WHERE r.rprofessional_id = %s
        ORDER BY r.rrequest_id DESC;
    """, (professional_id,), fetch=True)

    return render_template(
        'professional.html',
        professional=professional,
        requests=requests,
        ratings=ratings
    )


# -------------------- PROFESSIONAL DASHBOARD --------------------
@app.route('/professional/dashboard/<professional_id>')
def professional_dashboard(professional_id):
    # --- Fetch Professional ---
    professional = execute_query(
        "SELECT * FROM professional WHERE professional_id = %s;",
        (professional_id,),
        fetchone=True
    )
    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    # --- Fetch all requests assigned to this professional ---
    all_requests = execute_query("""
        SELECT
            sr.request_id,
            s.name AS service_name,
            c.name AS customer_name,
            c.phone_no AS customer_phone_no,
            c.address AS customer_address,
            sr.request_date,
            sr.request_status,
            c.customer_id
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        JOIN customer c ON sr.req_customer_id = c.customer_id
        JOIN professional_requests pr ON sr.request_id = pr.request_id
        WHERE pr.professional_id = %s
        ORDER BY sr.request_date DESC;
    """, (professional_id,), fetch=True)

    # --- Categorize Requests ---
    pending_requests = [r for r in all_requests if r["request_status"] == "Requested"]
    accepted_requests = [r for r in all_requests if r["request_status"] == "Accepted"]
    completed_requests = [r for r in all_requests if r["request_status"] in ("Completed", "Closed")]

    return render_template(
        'professional_dashboard.html',
        professional=professional,
        pending_requests=pending_requests,
        requests=accepted_requests,
        completed=completed_requests
    )


# -------------------- ACCEPT REQUEST --------------------
@app.route('/professional/acceptrequest/<professional_id>')
def accept_request(professional_id):
    professional = execute_query("SELECT * FROM professional WHERE professional_id = %s;", (professional_id,), fetchone=True)
    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    request_id = request.args.get('request_id')

    execute_query("UPDATE service_requests SET request_status = 'Accepted' WHERE request_id = %s;", (request_id,))
    execute_query("""
        DELETE FROM professional_requests
        WHERE request_id = %s AND professional_id != %s;
    """, (request_id, professional_id))

    flash("Request Accepted.")
    return redirect(request.referrer)


# -------------------- REJECT REQUEST --------------------
@app.route('/professional/rejectrequest/<professional_id>')
def reject_request(professional_id):
    professional = execute_query("SELECT * FROM professional WHERE professional_id = %s;", (professional_id,), fetchone=True)
    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    request_id = request.args.get('request_id')

    execute_query("""
        DELETE FROM professional_requests
        WHERE professional_id = %s AND request_id = %s;
    """, (professional_id, request_id))

    flash("Request Rejected.")
    return redirect(request.referrer)


# -------------------- CLOSE REQUEST --------------------
@app.route('/professional/closerequest/<professional_id>', methods=['POST'])
def close_request(professional_id):
    professional = execute_query("SELECT * FROM professional WHERE professional_id = %s;", (professional_id,), fetchone=True)
    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    request_id = request.form.get('request_id')
    customer_id = request.form.get('customer_id')
    stars = int(request.form.get('rating'))
    comments = request.form.get('comments')

    execute_query("UPDATE service_requests SET request_status = 'Closed' WHERE request_id = %s;", (request_id,))
    execute_query("""
        INSERT INTO customer_rating (rprofessional_id, rcustomer_id, rrequest_id, stars, comments)
        VALUES (%s, %s, %s, %s, %s);
    """, (professional_id, customer_id, request_id, stars, comments))

    ratings = execute_query("SELECT stars FROM customer_rating WHERE rcustomer_id = %s;", (customer_id,), fetch=True)
    avg_rating = sum(r["stars"] for r in ratings) / len(ratings) if ratings else 0

    execute_query("UPDATE customer SET rating = %s WHERE customer_id = %s;", (avg_rating, customer_id))

    flash("Request Closed.")
    return redirect(url_for('professional_dashboard', professional_id=professional_id))


# -------------------- PROFESSIONAL PROFILE PAGE --------------------
@app.route('/professional/profile/<professional_id>')
def professional_profile(professional_id):
    # --- Fetch professional info with service name ---
    professional = execute_query("""
        SELECT 
            p.*, 
            s.name AS service_name
        FROM professional p
        JOIN service s ON p.service_id = s.service_id
        WHERE p.professional_id = %s;
    """, (professional_id,), fetchone=True)

    if not professional:
        return render_template('dne.html', field='Professional')

    if professional.get("login_status") != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    # --- Fetch service history ---
    service_history = execute_query("""
        SELECT 
            sr.request_id,
            s.name AS service_name,
            sr.request_date,
            sr.request_status
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        JOIN professional_requests pr ON sr.request_id = pr.request_id
        WHERE pr.professional_id = %s
        ORDER BY sr.request_date DESC;
    """, (professional_id,), fetch=True)

    # --- Fetch feedback from customers ---
    feedback = execute_query("""
        SELECT 
            r.rrequest_id AS request_id,
            r.rcustomer_id AS customer_id,
            r.stars,
            r.comments
        FROM professional_rating r
        WHERE r.rprofessional_id = %s
        ORDER BY r.rrequest_id DESC;
    """, (professional_id,), fetch=True)

    return render_template(
        'professional_profilepage.html',
        professional=professional,
        service_history=service_history,
        feedback=feedback
    )


# -------------------- PROFESSIONAL RESUME --------------------
@app.route('/professional/resume/<professional_id>')
def professional_resume(professional_id):
    professional = execute_query(
        "SELECT resume, login_status FROM professional WHERE professional_id = %s;",
        (professional_id,), fetchone=True
    )

    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    if not professional["resume"]:
        flash("No resume found.")
        return redirect(url_for('professional_profile', professional_id=professional_id))

    return Response(professional["resume"], mimetype='application/pdf')


# -------------------- UPDATE PROFESSIONAL PROFILE --------------------
@app.route('/professional/updateprofile/<professional_id>', methods=['GET', 'POST'])
def professional_updateprofile(professional_id):
    professional = execute_query("SELECT * FROM professional WHERE professional_id = %s;", (professional_id,), fetchone=True)
    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    if request.method == "GET":
        return render_template('professional_updateprofile.html', professional=professional)

    name = request.form.get("name")
    address = request.form.get("address")
    phone_no = request.form.get("phone_no")
    city = request.form.get("city")
    pincode = request.form.get("pincode")
    experience = request.form.get("experience")

    execute_query("""
        UPDATE professional
        SET name = %s, address = %s, phone_no = %s, city = %s, pincode = %s, experience = %s
        WHERE professional_id = %s;
    """, (name, address, phone_no, city, pincode, experience, professional_id))

    flash("Profile Updated.")
    return redirect(url_for('professional_profile', professional_id=professional_id))


# -------------------- PROFESSIONAL SEARCH --------------------
@app.route('/professional/search/<int:professional_id>')
def professional_search(professional_id):
    # Fetch professional info
    professional = execute_query(
        "SELECT * FROM professional WHERE professional_id = %s;",
        (professional_id,),
        fetchone=True
    )

    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    # When no search input is given
    if not request.args:
        return render_template('professional_searchpage.html', professional=professional)

    filter_type = request.args.get('filter')
    search_value = request.args.get('search', '')
    search = f"%{search_value}%"

    # Base SQL — we will add WHERE filters depending on the filter type
    base_query = """
        SELECT 
            sr.request_id,
            s.name AS service_name,
            c.customer_id,
            c.name AS customer_name,
            c.phone_no AS customer_phone_no,
            c.address AS customer_address,
            c.city AS customer_city,
            c.pincode AS customer_pincode,
            sr.request_date,
            sr.request_status
        FROM professional_requests pr
        JOIN service_requests sr ON sr.request_id = pr.request_id
        JOIN service s ON s.service_id = sr.req_service_id
        JOIN customer c ON c.customer_id = sr.req_customer_id
        WHERE pr.professional_id = %s
    """

    params = [professional_id]

    if filter_type == "date":
        base_query += " AND CAST(sr.request_date AS TEXT) ILIKE %s"
        params.append(search)
    elif filter_type == "city":
        base_query += " AND c.city ILIKE %s"
        params.append(search)
    elif filter_type == "pincode":
        base_query += " AND CAST(c.pincode AS TEXT) ILIKE %s"
        params.append(search)

    base_query += " ORDER BY sr.request_date DESC;"

    requests = execute_query(base_query, tuple(params), fetch=True)

    return render_template(
        'professional_searchpage.html',
        professional=professional,
        requests=requests
    )


# -------------------- PROFESSIONAL SUMMARY --------------------
@app.route('/professional/summary/<professional_id>')
def professional_summary(professional_id):
    professional = execute_query(
        "SELECT * FROM professional WHERE professional_id = %s;",
        (professional_id,), fetchone=True
    )

    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    rows = execute_query(
        "SELECT stars, COUNT(*) FROM professional_rating WHERE rprofessional_id = %s GROUP BY stars;",
        (professional_id,), fetch=True
    )

    rated = {'5 stars': 0, '4 stars': 0, '3 stars': 0, '2 stars': 0, '1 stars': 0}
    for r in rows:
        key = f"{int(r['stars'])} stars"
        if key in rated:
            rated[key] = r["count"]

    ratings_count = list(rated.values())
    colors = ['#00A3AD', '#3DAF94', '#F6A625', '#6D6E71', '#EF5D28']
    fig, ax = plt.subplots()
    ax.pie(ratings_count, colors=colors, startangle=90)
    ax.axis('equal')
    plt.text(0, 0, f'Overall Rating\n{professional["rating"]:.1f}/5', ha='center', va='center', fontsize=12)
    plt.savefig(os.path.join('static', 'images', 'professional_rating.png'))
    plt.close()

    statuses = execute_query("""
        SELECT sr.request_status, COUNT(*) FROM professional_requests pr
        JOIN service_requests sr ON sr.request_id = pr.request_id
        WHERE pr.professional_id = %s
        GROUP BY sr.request_status;
    """, (professional_id,), fetch=True)

    request_data = {'Assigned': 0, 'Completed': 0, 'Closed': 0}
    for r in statuses:
        if r["request_status"] == 'Accepted':
            request_data['Assigned'] = r["count"]
        elif r["request_status"] == 'Completed':
            request_data['Completed'] = r["count"]
        elif r["request_status"] == 'Closed':
            request_data['Closed'] = r["count"]

    labels = list(request_data.keys())
    values = list(request_data.values())
    plt.bar(labels, values)
    plt.title('Service Request Status Distribution')
    plt.savefig(os.path.join('static', 'images', 'professional_servicerequest.png'))
    plt.close()

    return render_template('professional_summarypage.html', professional=professional)


# -------------------- PROFESSIONAL LOGOUT --------------------
@app.route('/professional/logout/<professional_id>')
def professional_logout(professional_id):
    professional = execute_query(
        "SELECT * FROM professional WHERE professional_id = %s;",
        (professional_id,), fetchone=True
    )

    if not professional:
        return render_template('dne.html', field='Professional')

    if professional["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('professional_login'))

    execute_query("UPDATE professional SET login_status = 0 WHERE professional_id = %s;", (professional_id,))
    flash("Successfully logged out.")
    return redirect(url_for('professional_login'))
