from app import create_app
from config import Config
import logging
import os

# Create app first
app = create_app(Config)

if __name__ == '__main__':
    logger = logging.getLogger(__name__)
    
    # OPTIMIZED: Lazy loading - services initialize on first use, not at startup
    # This allows Flask server to start immediately instead of waiting 3 minutes
    logger.info("=" * 80)
    logger.info("Starting Flask application with lazy-loaded services...")
    logger.info("Services will initialize on first use (faster startup)")
    logger.info("=" * 80)
    
    with app.app_context():
        # Only initialize lightweight databases at startup
        # Heavy ML models (MiniLM) will load lazily on first use via get_embeddings_service()
        try:
            logger.info("Initializing user database...")
            from app.user_database import UserDatabase
            user_db = UserDatabase()
            logger.info("✓ User database initialized!")
        except Exception as e:
            logger.error(f"✗ Failed to initialize user database: {str(e)}")
        
        try:
            logger.info("Initializing resume database...")
            from app.database import ResumeDatabase
            resume_db = ResumeDatabase()
            logger.info("✓ Resume database initialized!")
        except Exception as e:
            logger.error(f"✗ Failed to initialize resume database: {str(e)}")
    
    logger.info("=" * 80)
    logger.info("APPLICATION READY - Flask server starting immediately!")
    logger.info("MiniLM model will load automatically on first search/upload request")
    logger.info("=" * 80)
    
    logger.info("Starting Flask development server")
    app.run(debug=True, host='0.0.0.0', port=8000, use_reloader=True)