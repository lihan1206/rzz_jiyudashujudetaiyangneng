from flask import Flask
import os


def create_app():
    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'templates'),
        static_folder=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static')
    )
    app.secret_key = 'solar_health_platform_2024_xk9p'

    from .auth import auth_bp
    from .device import device_bp
    from .data_upload import upload_bp
    from .assessment import assessment_bp
    from .diagnosis import diagnosis_bp
    from .report import report_bp
    from .api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(device_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(assessment_bp)
    app.register_blueprint(diagnosis_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(api_bp)

    return app
