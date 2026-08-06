from flask import Flask
from flask_login import LoginManager
from .models import db, Admin
import os

login_manager = LoginManager()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def create_app():
    app = Flask(__name__,
                template_folder=os.path.join(BASE_DIR, 'templates'),
                static_folder=os.path.join(BASE_DIR, 'static'))

    app.config.from_object('config.Config')

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'admin.login'

    @login_manager.user_loader
    def load_user(user_id):
        return Admin.query.get(int(user_id))

    with app.app_context():
        db.create_all()

    from .routes.public import public_bp
    from .routes.admin import admin_bp
    from .routes.push import push_bp
    from .routes.vera import vera_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(push_bp, url_prefix='/push')
    app.register_blueprint(vera_bp, url_prefix='/vera')

    return app
