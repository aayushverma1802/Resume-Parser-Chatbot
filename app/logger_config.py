import logging
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime

def setup_logging(app):
    """
    Configure logging for the application
    
    Args:
        app: Flask application instance
    """
    # Create logs directory if it doesn't exist
    logs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(logs_dir, exist_ok=True)
    
    # Set logging level
    log_level = logging.INFO
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    simple_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Remove existing handlers
    root_logger.handlers.clear()
    
    # Console handler (for development)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(simple_formatter)
    root_logger.addHandler(console_handler)
    
    # Main application log file (rotating)
    app_log_file = os.path.join(logs_dir, 'app.log')
    app_file_handler = RotatingFileHandler(
        app_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    app_file_handler.setLevel(log_level)
    app_file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(app_file_handler)
    
    # Activity log file (all user actions and operations)
    activity_log_file = os.path.join(logs_dir, 'activity.log')
    activity_file_handler = RotatingFileHandler(
        activity_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    activity_file_handler.setLevel(logging.INFO)
    activity_file_handler.setFormatter(detailed_formatter)
    activity_file_handler.addFilter(lambda record: record.levelno >= logging.INFO)
    
    # Create activity logger
    activity_logger = logging.getLogger('activity')
    activity_logger.setLevel(logging.INFO)
    activity_logger.addHandler(activity_file_handler)
    activity_logger.propagate = False
    
    # Error log file (only errors and critical issues)
    error_log_file = os.path.join(logs_dir, 'errors.log')
    error_file_handler = RotatingFileHandler(
        error_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding='utf-8'
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(detailed_formatter)
    
    # Create error logger
    error_logger = logging.getLogger('errors')
    error_logger.setLevel(logging.ERROR)
    error_logger.addHandler(error_file_handler)
    error_logger.propagate = False
    
    # API log file (Azure OpenAI API calls)
    api_log_file = os.path.join(logs_dir, 'api.log')
    api_file_handler = RotatingFileHandler(
        api_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    api_file_handler.setLevel(logging.INFO)
    api_file_handler.setFormatter(detailed_formatter)
    
    # Create API logger
    api_logger = logging.getLogger('api')
    api_logger.setLevel(logging.INFO)
    api_logger.addHandler(api_file_handler)
    api_logger.propagate = False
    
    app.logger.info("=" * 80)
    app.logger.info(f"Application started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    app.logger.info(f"Logs directory: {logs_dir}")
    app.logger.info("=" * 80)
    
    return root_logger

def get_logger(name):
    """
    Get a logger instance for a specific module
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)

def get_activity_logger():
    """Get the activity logger for user actions"""
    return logging.getLogger('activity')

def get_error_logger():
    """Get the error logger for errors"""
    return logging.getLogger('errors')

def get_api_logger():
    """Get the API logger for API calls"""
    return logging.getLogger('api')