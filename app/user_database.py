import sqlite3
import os
from threading import Lock
from typing import Optional, Dict
from datetime import datetime
from app.logger_config import get_logger, get_error_logger

logger = get_logger(__name__)
error_logger = get_error_logger()

class UserDatabase:
    """Database for storing user accounts with hashed passwords"""
    
    def __init__(self, db_path: str = 'users.db'):
        self.db_path = db_path
        self.write_lock = Lock()  # Lock for thread-safe writes
        self.init_database()
    
    def get_connection(self):
        """Get database connection with optimizations for performance"""
        conn = sqlite3.connect(
            self.db_path, 
            check_same_thread=False,
            timeout=30.0  # Increased timeout for better handling of concurrent access
        )
        # Optimize SQLite for better performance and concurrency
        conn.execute('PRAGMA journal_mode=WAL')  # Write-Ahead Logging for better concurrency
        conn.execute('PRAGMA synchronous=NORMAL')  # Balance between safety and speed
        conn.execute('PRAGMA cache_size=-64000')  # 64MB cache
        conn.execute('PRAGMA temp_store=MEMORY')  # Store temp tables in memory
        conn.execute('PRAGMA mmap_size=268435456')  # 256MB memory-mapped I/O
        conn.execute('PRAGMA busy_timeout=30000')  # 30 second busy timeout
        return conn
    
    def init_database(self):
        """Initialize database tables"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Table for user accounts
            # password_hash format: pbkdf2:sha256:iterations$salt$hash
            # The salt is embedded in the hash string for security
            # Email is the primary identifier (must be @innovasolutions.com)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP,
                    is_active INTEGER DEFAULT 1
                )
            ''')
            
            # Index for faster lookups
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_email ON users(email)
            ''')
            
            # Migrate existing schema: remove username column if it exists
            try:
                cursor.execute('PRAGMA table_info(users)')
                columns = [col[1] for col in cursor.fetchall()]
                
                if 'username' in columns:
                    logger.info("Migrating database schema: removing username column...")
                    
                    # SQLite doesn't support DROP COLUMN directly, so we need to recreate the table
                    # Step 1: Create new table with correct schema
                    cursor.execute('''
                        CREATE TABLE IF NOT EXISTS users_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            email TEXT NOT NULL UNIQUE,
                            password_hash TEXT NOT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            last_login TIMESTAMP,
                            is_active INTEGER DEFAULT 1
                        )
                    ''')
                    
                    # Step 2: Copy existing data (only if email exists and is not null)
                    cursor.execute('''
                        INSERT INTO users_new (id, email, password_hash, created_at, last_login, is_active)
                        SELECT id, email, password_hash, created_at, last_login, is_active
                        FROM users
                        WHERE email IS NOT NULL AND email != ''
                    ''')
                    
                    # Step 3: Drop old table
                    cursor.execute('DROP TABLE IF EXISTS users')
                    
                    # Step 4: Rename new table
                    cursor.execute('ALTER TABLE users_new RENAME TO users')
                    
                    # Step 5: Recreate index
                    cursor.execute('''
                        CREATE INDEX IF NOT EXISTS idx_email ON users(email)
                    ''')
                    
                    logger.info("Database schema migration completed successfully")
                    
            except Exception as e:
                logger.error(f"Migration error: {str(e)}")
                error_logger.exception(f"Database migration error: {str(e)}")
                # If migration fails, try to continue with existing schema
                pass
            
            conn.commit()
            conn.close()
            logger.info(f"User database initialized: {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize user database: {str(e)}")
            error_logger.exception(f"User database initialization error: {str(e)}")
            raise
    
    def create_user(self, email: str, password_hash: str) -> bool:
        """Create a new user account (thread-safe)"""
        with self.write_lock:
            conn = None
            try:
                email_normalized = email.lower().strip()
                conn = self.get_connection()
                cursor = conn.cursor()
                
                # Check if email already exists first
                cursor.execute('SELECT id FROM users WHERE email = ?', (email_normalized,))
                if cursor.fetchone():
                    logger.warning(f"Email already exists in database: {email}")
                    return False
                
                cursor.execute('''
                    INSERT INTO users (email, password_hash)
                    VALUES (?, ?)
                ''', (email_normalized, password_hash))
                
                conn.commit()
                logger.info(f"User account created successfully: {email}")
                return True
            except sqlite3.IntegrityError as e:
                error_msg = str(e).lower()
                logger.error(f"IntegrityError creating user {email}: {str(e)}")
                error_logger.exception(f"IntegrityError details: {str(e)}")
                # Check again if email exists
                try:
                    if conn:
                        cursor.execute('SELECT id FROM users WHERE email = ?', (email_normalized,))
                        if cursor.fetchone():
                            logger.warning(f"Email exists (confirmed after IntegrityError): {email}")
                            return False
                except:
                    pass
                return False
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e).lower():
                    logger.error(f"Database locked error for email: {email}")
                    error_logger.exception(f"Database locked error: {str(e)}")
                    # Retry once after a short delay
                    import time
                    time.sleep(0.1)
                    try:
                        if conn:
                            conn.close()
                        conn = self.get_connection()
                        cursor = conn.cursor()
                        cursor.execute('''
                            INSERT INTO users (email, password_hash)
                            VALUES (?, ?)
                        ''', (email.lower().strip(), password_hash))
                        conn.commit()
                        logger.info(f"User account created on retry: {email}")
                        return True
                    except Exception as retry_error:
                        logger.error(f"Failed to create user on retry: {str(retry_error)}")
                        error_logger.exception(f"User creation retry error: {str(retry_error)}")
                        return False
                else:
                    logger.error(f"Database operational error: {str(e)}")
                    error_logger.exception(f"User creation error: {str(e)}")
                    return False
            except Exception as e:
                logger.error(f"Failed to create user: {str(e)}")
                error_logger.exception(f"User creation error: {str(e)}")
                return False
            finally:
                if conn:
                    try:
                        conn.close()
                    except:
                        pass
    
    
    def get_user_by_email(self, email: str) -> Optional[Dict]:
        """Get user by email"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, email, password_hash, created_at, last_login, is_active
                FROM users
                WHERE email = ? AND is_active = 1
            ''', (email.lower().strip(),))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'email': row[1],
                    'password_hash': row[2],
                    'created_at': row[3],
                    'last_login': row[4],
                    'is_active': bool(row[5])
                }
            return None
        except Exception as e:
            logger.error(f"Failed to get user by email: {str(e)}")
            return None
    
    def update_last_login(self, email: str):
        """Update last login timestamp (thread-safe)"""
        with self.write_lock:
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE users
                    SET last_login = CURRENT_TIMESTAMP
                    WHERE email = ?
                ''', (email.lower().strip(),))
                
                conn.commit()
                conn.close()
                logger.debug(f"Updated last login for user: {email}")
            except Exception as e:
                logger.warning(f"Failed to update last login: {str(e)}")
