import sqlite3
import json
import os
from threading import Lock
from typing import List, Dict, Optional
from app.logger_config import get_logger, get_error_logger

logger = get_logger(__name__)
error_logger = get_error_logger()

class ResumeDatabase:
    """Database for storing resume data and embeddings"""
    
    def __init__(self, db_path: str = 'resumes.db'):
        self.db_path = db_path
        self.write_lock = Lock()  # Lock for thread-safe writes
        self.init_database()
    
    def get_connection(self):
        """Get database connection with optimizations for performance"""
        conn = sqlite3.connect(
            self.db_path, 
            check_same_thread=False,
            timeout=20.0  # Increase timeout for concurrent access
        )
        # Optimize SQLite for better performance
        conn.execute('PRAGMA journal_mode=WAL')  # Write-Ahead Logging for better concurrency
        conn.execute('PRAGMA synchronous=NORMAL')  # Balance between safety and speed
        conn.execute('PRAGMA cache_size=-64000')  # 64MB cache (negative = KB)
        conn.execute('PRAGMA temp_store=MEMORY')  # Store temp tables in memory
        conn.execute('PRAGMA mmap_size=268435456')  # 256MB memory-mapped I/O
        return conn
    
    def init_database(self):
        """Initialize database tables"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Table for resume data
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS resumes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    summary TEXT,
                    structured_data TEXT,
                    embedding TEXT,
                    searchable_text TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(session_id, filename)
                )
            ''')
            
            # Index for faster searches
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_session_id ON resumes(session_id)
            ''')
            
            conn.commit()
            conn.close()
            logger.info(f"Database initialized: {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            error_logger.exception(f"Database initialization error: {str(e)}")
            raise
    
    def add_resume(self, session_id: str, filename: str, summary: str, 
                   structured_data: Optional[Dict] = None, 
                   embedding: Optional[List[float]] = None,
                   searchable_text: str = None):
        """Add or update resume in database (thread-safe)"""
        with self.write_lock:  # Ensure thread-safe writes
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                
                structured_data_json = json.dumps(structured_data) if structured_data else None
                embedding_json = json.dumps(embedding) if embedding else None
                
                cursor.execute('''
                    INSERT OR REPLACE INTO resumes 
                    (session_id, filename, summary, structured_data, embedding, searchable_text)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (session_id, filename, summary, structured_data_json, embedding_json, searchable_text))
                
                conn.commit()
                conn.close()
                logger.info(f"Resume saved to database: {filename} | Session: {session_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to save resume to database: {str(e)}")
                error_logger.exception(f"Database save error: {str(e)}")
                return False
    
    def get_resumes_by_session(self, session_id: str) -> List[Dict]:
        """Get all resumes for a session"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT filename, summary, structured_data, embedding, searchable_text
                FROM resumes
                WHERE session_id = ?
                ORDER BY created_at DESC
            ''', (session_id,))
            
            results = []
            for row in cursor.fetchall():
                filename, summary, structured_data_json, embedding_json, searchable_text = row
                
                structured_data = json.loads(structured_data_json) if structured_data_json else None
                embedding = json.loads(embedding_json) if embedding_json else None
                
                results.append({
                    'filename': filename,
                    'summary': summary,
                    'structured_data': structured_data,
                    'embedding': embedding,
                    'searchable_text': searchable_text
                })
            
            conn.close()
            logger.info(f"Retrieved {len(results)} resumes from database for session: {session_id}")
            return results
        except Exception as e:
            logger.error(f"Failed to retrieve resumes: {str(e)}")
            error_logger.exception(f"Database retrieval error: {str(e)}")
            return []
    
    def get_all_resumes(self) -> List[Dict]:
        """Get all resumes from all sessions"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT session_id, filename, summary, structured_data, embedding, searchable_text
                FROM resumes
                ORDER BY created_at DESC
            ''')
            
            results = []
            for row in cursor.fetchall():
                session_id, filename, summary, structured_data_json, embedding_json, searchable_text = row
                
                structured_data = json.loads(structured_data_json) if structured_data_json else None
                embedding = json.loads(embedding_json) if embedding_json else None
                
                results.append({
                    'session_id': session_id,
                    'filename': filename,
                    'summary': summary,
                    'structured_data': structured_data,
                    'embedding': embedding,
                    'searchable_text': searchable_text
                })
            
            conn.close()
            logger.info(f"Retrieved {len(results)} resumes from database")
            return results
        except Exception as e:
            logger.error(f"Failed to retrieve all resumes: {str(e)}")
            error_logger.exception(f"Database retrieval error: {str(e)}")
            return []
    
    def delete_session(self, session_id: str):
        """Delete all resumes for a session (thread-safe)"""
        with self.write_lock:  # Ensure thread-safe writes
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                
                cursor.execute('DELETE FROM resumes WHERE session_id = ?', (session_id,))
                deleted_count = cursor.rowcount
                
                conn.commit()
                conn.close()
                logger.info(f"Deleted {deleted_count} resumes for session: {session_id}")
                return deleted_count
            except Exception as e:
                logger.error(f"Failed to delete session: {str(e)}")
                error_logger.exception(f"Database deletion error: {str(e)}")
                return 0
    
    def get_resume_count(self, session_id: Optional[str] = None) -> int:
        """Get count of resumes"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            if session_id:
                cursor.execute('SELECT COUNT(*) FROM resumes WHERE session_id = ?', (session_id,))
            else:
                cursor.execute('SELECT COUNT(*) FROM resumes')
            
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"Failed to get resume count: {str(e)}")
            return 0
