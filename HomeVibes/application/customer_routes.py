from flask import request, render_template, redirect, url_for, flash, Response
from flask import current_app as app
from application.database import execute_query
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os


# -------------------- HOME PAGE --------------------
@app.route('/')
def index():
    return render_template('index.html')


# -------------------- CUSTOMER LOGIN --------------------
@app.route('/customer/login', methods=["GET", "POST"])
def customer_login():
    if request.method == "GET":
        return render_template('customer_login.html')

    # POST request
    email = request.form.get("email")
    password = request.form.get("password")

    # Fetch customer details
    customer = execute_query(
        "SELECT customer_id, password FROM customer WHERE email_id = %s;",
        (email,),
        fetchone=True
    )

    # Validate user
    if not customer:
        flash("User not found. Please sign up first.")
        return redirect(url_for('customer_login'))

    if customer["password"] != password:
        flash("Invalid password.")
        return redirect(url_for('customer_login'))

    # Update login status
    execute_query(
        "UPDATE customer SET login_status = 1 WHERE customer_id = %s;",
        (customer["customer_id"],)
    )

    flash("Login successful.")
    return redirect(url_for('customer_dashboard', customer_id=customer["customer_id"]))


# -------------------- CUSTOMER SIGN-UP --------------------
@app.route('/customer/sign_up', methods=["GET", "POST"])
def customer_signup():
    if request.method == "GET":
        return render_template('customer_signup.html')

    # POST request
    name = request.form.get("name")
    address = request.form.get("address")
    phone_no = request.form.get("phone_no")
    city = request.form.get("city")
    pincode = request.form.get("pincode")
    email = request.form.get("email")
    password = request.form.get("password")

    # Check if email already exists
    existing = execute_query(
        "SELECT customer_id FROM customer WHERE email_id = %s;",
        (email,),
        fetchone=True
    )
    if existing:
        flash("Email already exists. Please log in instead.")
        return redirect(url_for('customer_login'))

    # Insert new customer (PostgreSQL)
    execute_query("""
        INSERT INTO customer (name, address, phone_no, city, pincode, email_id, password, login_status, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 'active');
    """, (name, address, phone_no, city, pincode, email, password))

    flash("Successfully registered.")
    flash("HomeVibes awaits you. Please log in.")
    return redirect(url_for('customer_login'))


# -------------------- CUSTOMER VIEW --------------------
@app.route('/customer/<customer_id>')
def customer(customer_id):
    # Fetch customer details
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')

    # Fetch all service requests by this customer
    requests = execute_query("""
        SELECT 
            sr.request_id,
            s.name AS service_name,
            sr.request_date,
            sr.request_status
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        WHERE sr.req_customer_id = %s
        ORDER BY sr.request_date DESC;
    """, (customer_id,), fetch=True)

    # Fetch all ratings given *by professionals* to this customer
    ratings = execute_query("""
        SELECT 
            r.rrequest_id,
            r.rprofessional_id,
            r.stars,
            r.comments
        FROM customer_rating r
        WHERE r.rcustomer_id = %s
        ORDER BY r.rrequest_id DESC;
    """, (customer_id,), fetch=True)

    return render_template(
        'customer.html',
        customer=customer,
        requests=requests,
        ratings=ratings
    )


# -------------------- CUSTOMER DASHBOARD --------------------
@app.route('/customer/dashboard/<customer_id>')
def customer_dashboard(customer_id):
    # --- Fetch customer ---
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get("login_status") != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    # --- Pending Requests (Requested) ---
    pending_requests = execute_query("""
        SELECT 
            sr.request_id,
            sr.request_status,
            sr.request_date,
            s.name AS service_name,
            s.description AS service_description
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        WHERE sr.req_customer_id = %s
          AND sr.request_status = 'Requested'
        ORDER BY sr.request_date DESC;
    """, (customer_id,), fetch=True)

    # --- Services In Progress (Accepted) ---
    requests = execute_query("""
        SELECT
            sr.request_id,
            sr.request_status,
            sr.request_date,
            s.name AS service_name,
            s.description AS service_description,
            p.professional_id,
            p.name AS professional_name,
            p.phone_no AS professional_phone
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        JOIN professional_requests pr ON sr.request_id = pr.request_id
        JOIN professional p ON pr.professional_id = p.professional_id
        WHERE sr.req_customer_id = %s
          AND sr.request_status = 'Accepted'
        ORDER BY sr.request_date DESC;
    """, (customer_id,), fetch=True)

    # --- Completed / Closed Requests ---
    completed = execute_query("""
        SELECT
            sr.request_id,
            sr.request_status,
            sr.request_date,
            s.name AS service_name,
            s.description AS service_description,
            p.professional_id,
            p.name AS professional_name,
            p.phone_no AS professional_phone
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        LEFT JOIN professional_requests pr ON sr.request_id = pr.request_id
        LEFT JOIN professional p ON pr.professional_id = p.professional_id
        WHERE sr.req_customer_id = %s
          AND sr.request_status IN ('Completed', 'Closed')
        ORDER BY sr.request_date DESC;
    """, (customer_id,), fetch=True)

    return render_template(
        'customer_dashboard.html',
        customer=customer,
        pending_requests=pending_requests,
        requests=requests,
        completed=completed
    )


# -------------------- BOOK SERVICE --------------------
@app.route('/customer/bookservice/<customer_id>', methods=['GET', 'POST'])
def book_service(customer_id):
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')
    if customer.get("login_status") != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    if request.method == 'GET':
        service_type = request.args.get('type')
        services = execute_query("""
            SELECT DISTINCT s.*
            FROM service s
            JOIN professional p ON s.service_id = p.service_id
            WHERE s.type = %s
              AND p.city = %s
              AND p.status = 'active';
        """, (service_type, customer.get("city")), fetch=True) or []

        return render_template('book_service.html', customer=customer, services=services, service_type=service_type)

    # POST -> create service_request and professional_requests
    service_id = request.form.get('service_id')
    date = request.form.get('request_date')

    # Insert service request and return request_id (Postgres RETURNING)
    inserted = execute_query("""
        INSERT INTO service_requests (req_service_id, req_customer_id, request_date, request_status)
        VALUES (%s, %s, %s, 'Requested')
        RETURNING request_id;
    """, (service_id, customer_id, date), fetchone=True)

    if inserted and inserted.get("request_id"):
        request_id = inserted["request_id"]

        # find professionals for that service in same city
        professionals = execute_query("""
            SELECT p.professional_id
            FROM professional p
            JOIN service s ON s.service_id = p.service_id
            WHERE s.service_id = %s
              AND p.city = %s
              AND p.status = 'active';
        """, (service_id, customer.get("city")), fetch=True) or []

        for prof in professionals:
            execute_query("""
                INSERT INTO professional_requests (request_id, professional_id)
                VALUES (%s, %s);
            """, (request_id, prof.get("professional_id")))

    flash("Service booked successfully")
    return redirect(url_for('customer_dashboard', customer_id=customer_id))


# -------------------- SERVICE REQUEST DETAILS --------------------
@app.route('/service_request/<request_id>')
def service_request(request_id):
    # Fetch service request details with joins
    service_req = execute_query("""
        SELECT 
            sr.request_id,
            sr.request_date,
            sr.request_status,
            s.service_id,
            s.name AS service_name,
            s.base_price,
            s.time_required,
            c.customer_id,
            c.name AS customer_name,
            c.city AS customer_city,
            c.rating AS customer_rating,
            p.professional_id,
            p.name AS professional_name,
            p.experience AS professional_experience,
            p.rating AS professional_rating
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        JOIN customer c ON sr.req_customer_id = c.customer_id
        LEFT JOIN professional_requests pr ON sr.request_id = pr.request_id
        LEFT JOIN professional p ON pr.professional_id = p.professional_id
        WHERE sr.request_id = %s
        LIMIT 1;
    """, (request_id,), fetchone=True)

    if not service_req:
        return render_template('dne.html', field='Service Request')

    return render_template('service_request.html', service_req=service_req)


# -------------------- CANCEL REQUEST --------------------
@app.route('/customer/cancelrequest/<customer_id>')
def cancel_service(customer_id):
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')
    if customer.get("login_status") != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    request_id = request.args.get('request_id')
    if not request_id:
        flash("Invalid request id.")
        return redirect(url_for('customer_dashboard', customer_id=customer_id))

    # delete linked professional_requests and then the service_request
    execute_query("DELETE FROM professional_requests WHERE request_id = %s;", (request_id,))
    execute_query("DELETE FROM service_requests WHERE request_id = %s;", (request_id,))

    flash("Service cancelled successfully")
    return redirect(url_for('customer_dashboard', customer_id=customer_id))


# -------------------- EDIT REQUEST --------------------
@app.route('/customer/editrequest/<customer_id>', methods=['GET', 'POST'])
def edit_request(customer_id):
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')
    if customer.get("login_status") != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    request_id = request.form.get('request_id')
    date = request.form.get('request_date')
    if not request_id or not date:
        flash("Invalid input.")
        return redirect(url_for('customer_dashboard', customer_id=customer_id))

    execute_query(
        "UPDATE service_requests SET request_date = %s WHERE request_id = %s;",
        (date, request_id)
    )

    flash("Request updated successfully")
    return redirect(url_for('customer_dashboard', customer_id=customer_id))


# ---------- COMPLETE REQUEST ----------
@app.route('/customer/completerequest/<customer_id>', methods=['GET', 'POST'])
def complete_request(customer_id):
    # fetch customer
    customer = execute_query("SELECT * FROM customer WHERE customer_id = %s;", (customer_id,), fetchone=True)
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    # read form
    request_id = request.form.get('rrequest_id')
    professional_id = request.form.get('professional_id')
    stars = request.form.get('rating')
    comments = request.form.get('comments')

    # validate minimal inputs
    if not (request_id and professional_id and stars):
        flash("Invalid input.")
        return redirect(url_for('customer_dashboard', customer_id=customer_id))

    # mark service request as Completed
    execute_query("UPDATE service_requests SET request_status = 'Completed' WHERE request_id = %s;",
                  (request_id,))

    # insert new professional_rating
    execute_query("""
        INSERT INTO professional_rating (rprofessional_id, rcustomer_id, rrequest_id, stars, comments)
        VALUES (%s, %s, %s, %s, %s);
    """, (professional_id, customer_id, request_id, int(stars), comments))

    # recompute professional avg rating and update professional table
    avg_row = execute_query("SELECT AVG(stars) AS avg_stars FROM professional_rating WHERE rprofessional_id = %s;",
                            (professional_id,), fetchone=True)
    avg_rating = avg_row.get('avg_stars') if avg_row and avg_row.get('avg_stars') is not None else 0
    execute_query("UPDATE professional SET rating = %s WHERE professional_id = %s;", (avg_rating, professional_id))

    flash("Request completed successfully")
    return redirect(url_for('customer_dashboard', customer_id=customer_id))


# ---------- CUSTOMER SEARCH ----------
@app.route('/customer/search/<customer_id>')
def customer_search(customer_id):
    customer = execute_query("SELECT * FROM customer WHERE customer_id = %s;", (customer_id,), fetchone=True)
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    # no query params -> render blank search page
    if not request.args:
        return render_template('customer_searchpage.html', customer=customer)

    filter_type = request.args.get('filter')
    raw_search = request.args.get('search') or ''
    search = f"%{raw_search}%"
    services = []

    if filter_type == 'name':
        services = execute_query("SELECT * FROM service WHERE name ILIKE %s;", (search,), fetch=True) or []
    elif filter_type == 'city':
        services = execute_query("""
            SELECT DISTINCT s.*
            FROM service s
            JOIN professional p ON s.service_id = p.service_id
            WHERE p.city ILIKE %s;
        """, (search,), fetch=True) or []
    elif filter_type == 'pincode':
        services = execute_query("""
            SELECT DISTINCT s.*
            FROM service s
            JOIN professional p ON s.service_id = p.service_id
            WHERE CAST(p.pincode AS TEXT) ILIKE %s;
        """, (search,), fetch=True) or []

    return render_template('customer_searchpage.html', customer=customer, services=services)


# ---------- CUSTOMER PROFILE ----------
@app.route('/customer/profile/<customer_id>')
def customer_profile(customer_id):
    # --- Fetch customer info ---
    customer = execute_query(
        "SELECT * FROM customer WHERE customer_id = %s;",
        (customer_id,),
        fetchone=True
    )
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    # --- Fetch Service History ---
    service_history = execute_query("""
        SELECT 
            sr.request_id,
            s.name AS service_name,
            sr.request_date,
            sr.request_status
        FROM service_requests sr
        JOIN service s ON sr.req_service_id = s.service_id
        WHERE sr.req_customer_id = %s
        ORDER BY sr.request_date DESC;
    """, (customer_id,), fetch=True)

    # --- Fetch Feedback from Professionals ---
    feedback = execute_query("""
        SELECT 
            r.rrequest_id AS request_id,
            r.rprofessional_id AS professional_id,
            r.stars,
            r.comments
        FROM professional_rating r
        WHERE r.rcustomer_id = %s
        ORDER BY r.rrequest_id DESC;
    """, (customer_id,), fetch=True)

    return render_template(
        'customer_profilepage.html',
        customer=customer,
        service_history=service_history,
        feedback=feedback
    )


# ---------- UPDATE CUSTOMER PROFILE ----------
@app.route('/customer/updateprofile/<customer_id>', methods=['GET', 'POST'])
def customer_updateprofile(customer_id):
    customer = execute_query("SELECT * FROM customer WHERE customer_id = %s;", (customer_id,), fetchone=True)
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    if request.method == 'GET':
        return render_template('customer_updateprofile.html', customer=customer)
    else:
        name = request.form.get("name")
        address = request.form.get("address")
        phone_no = request.form.get("phone_no")
        city = request.form.get("city")
        pincode = request.form.get("pincode")

        execute_query("""
            UPDATE customer
            SET name = %s, address = %s, phone_no = %s, city = %s, pincode = %s
            WHERE customer_id = %s;
        """, (name, address, phone_no, city, pincode, customer_id))

        flash("Profile updated successfully")
        return redirect(url_for('customer_profile', customer_id=customer_id))


# ---------- CUSTOMER SUMMARY ----------
@app.route('/customer/summary/<customer_id>')
def customer_summary(customer_id):
    customer = execute_query("SELECT * FROM customer WHERE customer_id = %s;", (customer_id,), fetchone=True)
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    # --- Ratings pie chart (from customer_rating table) ---
    ratings_rows = execute_query("SELECT stars FROM customer_rating WHERE rcustomer_id = %s;", (customer_id,), fetch=True) or []
    if ratings_rows:
        rated = {'5 stars': 0, '4 stars': 0, '3 stars': 0, '2 stars': 0, '1 stars': 0}
        for row in ratings_rows:
            stars = row.get('stars')
            if stars == 5:
                rated['5 stars'] += 1
            elif stars == 4:
                rated['4 stars'] += 1
            elif stars == 3:
                rated['3 stars'] += 1
            elif stars == 2:
                rated['2 stars'] += 1
            elif stars == 1:
                rated['1 stars'] += 1

        ratings_count = list(rated.values())
        colors = ['#00A3AD', '#3DAF94', '#F6A625', '#6D6E71', '#EF5D28']
        fig, ax = plt.subplots()
        ax.pie(ratings_count, colors=colors, startangle=90, autopct=None)
        ax.axis('equal')
        centre_circle = plt.Circle((0, 0), 0.70, fc='white')
        fig.gca().add_artist(centre_circle)
        # customer rating field may be None
        overall = customer.get('rating') or 0.0
        plt.text(0, 0, f'Overall Rating\n{overall:.1f}/5', ha='center', va='center', fontsize=12)
        legend_labels = ['5 stars - Very Good', '4 stars - Good', '3 stars - Average', '2 stars - Fair', '1 star - Poor']
        handles = [plt.Line2D([0], [0], marker='o', color='w', label=label, markersize=10, markerfacecolor=color)
                   for label, color in zip(legend_labels, colors)]
        plt.legend(handles=handles, loc='upper left', bbox_to_anchor=(0.8, 0.3))
        plt.title('Your Rating Distribution')
        chart_path = os.path.join('static', 'images', 'customer_rating.png')
        plt.savefig(chart_path, bbox_inches='tight')
        plt.close()

    # --- Service request status distribution ---
    req_rows = execute_query("SELECT request_status FROM service_requests WHERE req_customer_id = %s;", (customer_id,), fetch=True) or []
    request_data = {'Requested': 0, 'Assigned': 0, 'Completed': 0, 'Closed': 0}
    for row in req_rows:
        status = row.get('request_status')
        if status == 'Requested':
            request_data['Requested'] += 1
        elif status == 'Accepted':
            request_data['Assigned'] += 1
        elif status == 'Completed':
            request_data['Completed'] += 1
        elif status == 'Closed':
            request_data['Closed'] += 1

    labels = list(request_data.keys())
    values = list(request_data.values())
    fig, ax = plt.subplots()
    bars = ax.bar(labels, values, color=['#F44336', '#FFC107', '#4CAF50', '#2196F3'])
    ax.set_title('Service Request Status Distribution')
    ax.set_xlabel('Request Status')
    ax.set_ylabel('Number of Requests')
    ax.set_ylim(0, max(values) + 1 if values else 1)
    for bar in bars:
        yval = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, yval, yval, ha='center', va='bottom')
    chart_path = os.path.join('static', 'images', 'customer_servicerequest.png')
    plt.savefig(chart_path, bbox_inches='tight')
    plt.close()

    return render_template('customer_summarypage.html', customer=customer)


# ---------- CUSTOMER LOGOUT ----------
@app.route('/customer/logout/<customer_id>')
def customer_logout(customer_id):
    customer = execute_query("SELECT * FROM customer WHERE customer_id = %s;", (customer_id,), fetchone=True)
    if not customer:
        return render_template('dne.html', field='Customer')

    if customer.get('login_status') != 1:
        flash("You need to login first.")
        return redirect(url_for('customer_login'))

    execute_query("UPDATE customer SET login_status = 0 WHERE customer_id = %s;", (customer_id,))

    flash("Successfully logged out.")
    flash("Thank you for browsing.")
    return redirect(url_for('customer_login'))
