from flask import request, render_template, redirect, url_for, flash, Response
from flask import current_app as app
from application.database import execute_query
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import os

# -------------------- ADMIN LOGIN --------------------
@app.route('/admin/login', methods=["GET", "POST"])
def admin_login():
    if request.method == "GET":
        return render_template('admin_login.html')

    email = request.form.get("email")
    password = request.form.get("password")

    admin = execute_query(
        "SELECT admin_id, password FROM admin WHERE email_id = %s;",
        (email,), fetchone=True
    )

    if not admin:
        flash("Access denied. You are not an admin.")
        return redirect(url_for('admin_login'))

    if admin["password"] != password:
        flash("Access denied. Invalid password.")
        return redirect(url_for('admin_login'))

    execute_query(
        "UPDATE admin SET login_status = 1 WHERE admin_id = %s;",
        (admin["admin_id"],)
    )
    return redirect(url_for('admin_dashboard', admin_id=admin["admin_id"]))


# -------------------- VIEW SERVICE --------------------
@app.route('/service/<service_id>')
def service(service_id):
    service_row = execute_query(
        "SELECT service_id, name, description, base_price, time_required, type FROM service WHERE service_id = %s;",
        (service_id,), fetchone=True
    )
    professionals = execute_query("""
    SELECT *
    FROM professional
    WHERE service_id = %s;
    """, (service_id,), fetch=True)
    print(professionals)
    if not service_row:
        return render_template('dne.html', field='Service',)

    return render_template('service.html', service=service_row, professionals=professionals)


# -------------------- ADMIN DASHBOARD --------------------
@app.route('/admin/dashboard/<admin_id>')
def admin_dashboard(admin_id):
    admin = execute_query(
        "SELECT admin_id, email_id, name, login_status FROM admin WHERE admin_id = %s;",
        (admin_id,), fetchone=True
    )

    if not admin:
        return render_template('dne.html', field='Admin')

    if admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    services = execute_query("SELECT * FROM service ORDER BY service_id;", fetch=True)
    professionals = execute_query("""
    SELECT p.*, s.name AS service_name
    FROM professional p
    JOIN service s ON p.service_id = s.service_id
    ORDER BY p.professional_id;
""", fetch=True)
    customers = execute_query("SELECT * FROM customer ORDER BY customer_id;", fetch=True)

    return render_template(
        'admin_dashboard.html',
        admin=admin,
        services=services,
        professionals=professionals,
        customers=customers
    )


# -------------------- ADD SERVICE --------------------
@app.route('/admin/addservice/<admin_id>', methods=["POST"])
def add_service(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    name = request.form.get('name')
    description = request.form.get('description')
    base_price = request.form.get('base_price')
    time_required = request.form.get('time_required')
    type_ = request.form.get('type')

    execute_query("""
        INSERT INTO service (name, description, base_price, time_required, type)
        VALUES (%s, %s, %s, %s, %s);
    """, (name, description, base_price, time_required, type_))

    flash("Service added successfully.")
    return redirect(url_for('admin_dashboard', admin_id=admin_id))


# -------------------- UPDATE SERVICE --------------------
@app.route('/admin/updateservice/<admin_id>', methods=['GET', 'POST'])
def update_service(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    service_id = request.args.get('service_id')

    if request.method == 'GET':
        service_row = execute_query("SELECT * FROM service WHERE service_id = %s;", (service_id,), fetchone=True)
        return render_template('update_service.html', service=service_row, admin=admin)

    name = request.form.get('name')
    description = request.form.get('description')
    base_price = request.form.get('base_price')
    time_required = request.form.get('time_required')
    type_ = request.form.get('type')

    execute_query("""
        UPDATE service SET name=%s, description=%s, base_price=%s, time_required=%s, type=%s
        WHERE service_id = %s;
    """, (name, description, base_price, time_required, type_, service_id))

    flash("Service updated successfully.")
    return redirect(url_for('admin_dashboard', admin_id=admin_id))


# -------------------- DELETE SERVICE --------------------
@app.route('/admin/deleteservice/<admin_id>')
def delete_service(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    service_id = request.args.get('service_id')

    execute_query("""
        DELETE FROM professional_rating WHERE rprofessional_id IN (
            SELECT professional_id FROM professional WHERE service_id = %s
        );
    """, (service_id,))

    execute_query("""
        DELETE FROM customer_rating WHERE rprofessional_id IN (
            SELECT professional_id FROM professional WHERE service_id = %s
        );
    """, (service_id,))

    execute_query("""
        DELETE FROM professional_requests WHERE professional_id IN (
            SELECT professional_id FROM professional WHERE service_id = %s
        );
    """, (service_id,))

    execute_query("DELETE FROM professional WHERE service_id = %s;", (service_id,))
    execute_query("DELETE FROM service_requests WHERE req_service_id = %s;", (service_id,))
    execute_query("DELETE FROM service WHERE service_id = %s;", (service_id,))

    flash("Service deleted successfully.")
    return redirect(request.referrer)


# -------------------- DELETE PROFESSIONAL --------------------
@app.route('/admin/deleteprofessional/<admin_id>')
def delete_professional(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    professional_id = request.args.get('professional_id')

    execute_query("DELETE FROM professional_rating WHERE rprofessional_id = %s;", (professional_id,))
    execute_query("DELETE FROM customer_rating WHERE rprofessional_id = %s;", (professional_id,))
    execute_query("DELETE FROM professional_requests WHERE professional_id = %s;", (professional_id,))
    execute_query("DELETE FROM professional WHERE professional_id = %s;", (professional_id,))

    flash("Professional deleted successfully.")
    return redirect(request.referrer)


# -------------------- DELETE CUSTOMER --------------------
@app.route('/admin/deletecustomer/<admin_id>')
def delete_customer(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    customer_id = request.args.get('customer_id')

    execute_query("DELETE FROM customer_rating WHERE rcustomer_id = %s;", (customer_id,))
    execute_query("DELETE FROM professional_rating WHERE rcustomer_id = %s;", (customer_id,))

    execute_query("""
        DELETE FROM professional_requests WHERE request_id IN (
            SELECT request_id FROM service_requests WHERE req_customer_id = %s
        );
    """, (customer_id,))

    execute_query("DELETE FROM service_requests WHERE req_customer_id = %s;", (customer_id,))
    execute_query("DELETE FROM customer WHERE customer_id = %s;", (customer_id,))

    flash("Customer deleted successfully.")
    return redirect(request.referrer)


# -------------------- VIEW PROFESSIONAL RESUME --------------------
@app.route('/admin/professional/resume/<admin_id>')
def verify_resume(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    professional_id = request.args.get('professional_id')
    professional = execute_query("SELECT resume FROM professional WHERE professional_id = %s;", (professional_id,), fetchone=True)

    if not professional or not professional["resume"]:
        flash('No resume found')
        return redirect(url_for('admin_dashboard', admin_id=admin_id))

    return Response(professional["resume"], mimetype='application/pdf')


# -------------------- CHANGE PROFESSIONAL STATUS --------------------
@app.route('/admin/professional/status/<admin_id>')
def active_professional(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    professional_id = request.args.get('professional_id')
    status = request.args.get('status')

    execute_query("UPDATE professional SET status = %s WHERE professional_id = %s;", (status, professional_id))
    return redirect(request.referrer)


# -------------------- CHANGE CUSTOMER STATUS --------------------
@app.route('/admin/customer/status/<admin_id>')
def active_customer(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    customer_id = request.args.get('customer_id')
    status = request.args.get('status')

    execute_query("UPDATE customer SET status = %s WHERE customer_id = %s;", (status, customer_id))
    return redirect(request.referrer)


# -------------------- ADMIN SEARCH --------------------
@app.route('/admin/search/<admin_id>')
def admin_search(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    if not request.args:
        return render_template('admin_searchpage.html', admin=admin)

    term = request.args.get('term')
    filter_ = request.args.get('filter')
    search = f"%{request.args.get('search', '')}%"

    if not term or not filter_:
        flash("Please select valid search options.")
        return redirect(url_for('admin_search', admin_id=admin_id))

    fields = []
    if term == 'Services':
        if filter_ == 'name':
            fields = execute_query("SELECT * FROM service WHERE name ILIKE %s;", (search,), fetch=True)
        elif filter_ == 'city':
            fields = execute_query("""
                SELECT DISTINCT s.* FROM service s
                JOIN professional p ON p.service_id = s.service_id
                WHERE p.city ILIKE %s;
            """, (search,), fetch=True)
        elif filter_ == 'pincode':
            fields = execute_query("""
                SELECT DISTINCT s.* FROM service s
                JOIN professional p ON p.service_id = s.service_id
                WHERE CAST(p.pincode AS TEXT) ILIKE %s;
            """, (search,), fetch=True)

    elif term == 'Professionals':
        if filter_ == 'name':
            fields = execute_query("""
                SELECT 
                    p.professional_id,
                    p.name,
                    p.email_id,
                    p.phone_no,
                    p.city,
                    p.pincode,
                    p.experience,
                    p.rating,
                    p.status,
                    s.name AS service_name,
                    s.type AS service_type
                FROM professional p
                JOIN service s ON s.service_id = p.service_id
                WHERE s.name ILIKE %s;
            """, (search,), fetch=True)
            print(fields)
        elif filter_ == 'city':
            fields = execute_query("SELECT * FROM professional WHERE city ILIKE %s;", (search,), fetch=True)
        elif filter_ == 'pincode':
            fields = execute_query("SELECT * FROM professional WHERE CAST(pincode AS TEXT) ILIKE %s;", (search,), fetch=True)

    return render_template('admin_searchpage.html', fields=fields, admin=admin, term=term)


# -------------------- ADMIN SUMMARY --------------------
@app.route('/admin/summary/<admin_id>')
def admin_summary(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    rows = execute_query("SELECT stars, COUNT(*) FROM customer_rating GROUP BY stars;", fetch=True)
    rated = {'5 stars': 0, '4 stars': 0, '3 stars': 0, '2 stars': 0, '1 stars': 0}
    for r in rows:
        key = f"{int(r['stars'])} stars"
        if key in rated:
            rated[key] = r['count']

    ratings_count = list(rated.values())
    colors = ['#00A3AD', '#3DAF94', '#F6A625', '#6D6E71', '#EF5D28']
    fig, ax = plt.subplots()
    ax.pie(ratings_count, colors=colors, startangle=90)
    ax.axis('equal')

    centre_circle = plt.Circle((0, 0), 0.70, fc='white')
    fig.gca().add_artist(centre_circle)

    avg_row = execute_query("SELECT AVG(rating) AS avg_rating FROM customer;", fetchone=True)
    avg_rating = avg_row["avg_rating"] if avg_row and avg_row["avg_rating"] else 0

    plt.text(0, 0, f'Overall Platform Rating\n{avg_rating:.1f}/5', ha='center', va='center', fontsize=12)
    chart_path = os.path.join('static', 'images', 'platform_rating.png')
    plt.savefig(chart_path, bbox_inches='tight')
    plt.close()

    req_rows = execute_query("SELECT request_status, COUNT(*) FROM service_requests GROUP BY request_status;", fetch=True)
    request_data = {'Requested': 0, 'Assigned': 0, 'Completed': 0, 'Closed': 0}
    for r in req_rows:
        status = r['request_status']
        count = r['count']
        if status in request_data:
            request_data[status] = count

    labels = list(request_data.keys())
    values = list(request_data.values())
    fig, ax = plt.subplots()
    bars = ax.bar(labels, values)
    ax.set_title('Overall Service Request Status')
    ax.set_xlabel('Request Status')
    ax.set_ylabel('Number of Requests')
    ax.set_ylim(0, max(values) + 1 if values else 1)
    for bar in bars:
        yval = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, yval, yval, ha='center', va='bottom')
    chart_path = os.path.join('static', 'images', 'platform_servicerequest.png')
    plt.savefig(chart_path, bbox_inches='tight')
    plt.close()

    return render_template('admin_summarypage.html', admin=admin)


# -------------------- ADMIN LOGOUT --------------------
@app.route('/admin/logout/<admin_id>')
def admin_logout(admin_id):
    admin = execute_query("SELECT * FROM admin WHERE admin_id = %s;", (admin_id,), fetchone=True)
    if not admin or admin["login_status"] != 1:
        flash("You need to login first.")
        return redirect(url_for('admin_login'))

    execute_query("UPDATE admin SET login_status = 0 WHERE admin_id = %s;", (admin_id,))
    flash('Successfully logged out.')
    return redirect(url_for('admin_login'))
