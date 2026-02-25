import os
from flask import Flask
from config import Config
from app.logger_config import setup_logging

def create_app(config_class=Config):
    """Application factory pattern"""
    # Get the root directory (parent of app directory)
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    app = Flask(
        __name__,
        template_folder=os.path.join(root_dir, 'templates'),
        static_folder=os.path.join(root_dir, 'static')
    )
    app.config.from_object(config_class)
    config_class.init_app(app)
    
    # Set secret key for sessions (required for session management)
    if not app.config.get('SECRET_KEY'):
        app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Setup logging
    setup_logging(app)
    
    # Register blueprints
    from app.routes import bp
    app.register_blueprint(bp)
    
    app.logger.info("Application initialized successfully")
    
    return app