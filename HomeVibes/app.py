import os
from flask import Flask
from flask_cors import CORS
from application.config import LocalDevelopmentConfig
from application.database import create_database, create_tables

app = None

def create_app():
    app = Flask(__name__, template_folder="templates")

    if os.getenv('ENV', 'development') == 'production':
        raise Exception("Currently no production config is setup.")
    else:
        print("Starting Local Development")
        app.config.from_object(LocalDevelopmentConfig)

    # Step 1: Create DB if not exists
    create_database()

    # Step 2: Create tables if not exists
    create_tables()

    # Step 3: Enable CORS
    CORS(app)

    # Step 4: Push the app context before importing controllers
    app.app_context().push()
    print("Flask app context initialized successfully.")

    # Step 5: Import all controllers (after context is available)
    from application import customer_routes, professional_routes, admin_routes
    print("All controllers imported successfully.")

    return app


# Step 6: Initialize app and secret key
app = create_app()
app.secret_key = os.urandom(24)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
