from app import create_app
from app.models import db, Admin, SiteConfig
from werkzeug.security import generate_password_hash
from config import Config
import os

app = create_app()

def init_db():
    with app.app_context():
        db.create_all()

        # Create admin user if not exists
        if not Admin.query.filter_by(username=Config.ADMIN_USERNAME).first():
            admin = Admin(
                username=Config.ADMIN_USERNAME,
                password_hash=generate_password_hash(Config.ADMIN_PASSWORD)
            )
            db.session.add(admin)
            db.session.commit()
            print(f"Admin user '{Config.ADMIN_USERNAME}' created.")

        # Default site config
        defaults = {
            'site_mode': 'countdown',
            'target_date': '',
            'access_code': 'CHAPTER-TWO',
        }
        for key, value in defaults.items():
            if not SiteConfig.get(key):
                SiteConfig.set(key, value)

        print("Database initialised.")

if __name__ == '__main__':
    init_db()
    app.run(debug=False, host='127.0.0.1', port=8084)
