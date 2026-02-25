from flask import Blueprint, request, jsonify, render_template, current_app, session, redirect, url_for
from functools import wraps
from datetime import timedelta
import os
from werkzeug.utils import secure_filename
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from app.resume_parser import ResumeParser
from app.azure_openai_client import AzureOpenAIClient
from app.embeddings_service import EmbeddingsService
from app.user_database import UserDatabase
from app.auth import AuthHelper, PasswordValidator
from app.logger_config import get_logger, get_activity_logger, get_error_logger
from config import Config

bp = Blueprint('main', __name__)
logger = get_logger(__name__)
activity_logger = get_activity_logger()
error_logger = get_error_logger()

# Global embeddings service instance
embeddings_service = None
# Lock for thread-safe singleton initialization
_embeddings_service_lock = Lock()

# User database instance
user_db = UserDatabase()

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function

def get_embeddings_service():
    """Get or create embeddings service instance (thread-safe singleton, lazy model loading)"""
    global embeddings_service
    # Double-checked locking pattern for thread safety
    if embeddings_service is None:
        with _embeddings_service_lock:
            # Check again inside lock to prevent race condition
            if embeddings_service is None:
                # OPTIMIZED: Create service instance (model loads lazily on first use, not at startup)
                # This allows Flask server to start immediately instead of waiting 3 minutes
                # Model will load automatically when first embedding/search is requested
                logger.info("Creating EmbeddingsService instance (model will load on first use)...")
                embeddings_service = EmbeddingsService()
                logger.info("EmbeddingsService instance created (ready for lazy model loading)")
    return embeddings_service

def allowed_file(filename):
    """Check if file is allowed"""
    return ResumeParser.allowed_file(filename, Config.ALLOWED_EXTENSIONS)

def process_single_file(file, file_index, total_files, azure_client, embeddings_svc, session_id, upload_folder):
    """
    Process a single resume file (worker function for parallel processing)
    
    Args:
        file: FileStorage object from Flask
        file_index: Index of file in batch (1-based)
        total_files: Total number of files in batch
        azure_client: AzureOpenAIClient instance
        embeddings_svc: EmbeddingsService instance (shared across threads)
        session_id: Session ID for embeddings
        upload_folder: Path to upload folder
        
    Returns:
        Dictionary with processing result
    """
    result = {
        'filename': file.filename,
        'success': False,
        'error': None,
        'summary': None,
        'structured_data': None,
        'text_length': 0
    }
    
    try:
        if file.filename == '':
            logger.debug(f"File {file_index}: Empty filename, skipping")
            return result
        
        # Validate file type
        if not allowed_file(file.filename):
            error_msg = 'File type not allowed. Please upload PDF, DOCX, DOC, TXT, or PPTX files.'
            logger.warning(f"File rejected: {file.filename} - Invalid file type")
            activity_logger.warning(f"File rejected: {file.filename} | Reason: Invalid file type")
            result['error'] = error_msg
            return result
        
        # Save file
        filename = secure_filename(file.filename)
        file_path = os.path.join(upload_folder, filename)
        logger.debug(f"[File {file_index}/{total_files}] Saving file to: {file_path}")
        
        # Read file content and save
        file_content = file.read()
        file_size = len(file_content)
        file.seek(0)  # Reset for potential retry
        
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        logger.info(f"[File {file_index}/{total_files}] Processing: {filename} ({file_size} bytes)")
        activity_logger.info(f"Processing file: {filename} | Size: {file_size} bytes | File {file_index}/{total_files}")
        
        # Parse resume
        logger.info(f"[File {file_index}/{total_files}] Parsing resume: {filename}")
        parsed_data = ResumeParser.parse_resume(file_path, filename)
        
        if not parsed_data['success']:
            logger.error(f"[File {file_index}/{total_files}] Failed to parse resume: {filename} - {parsed_data['error']}")
            activity_logger.warning(f"Parse failed: {filename} | Error: {parsed_data['error']}")
            result['error'] = parsed_data['error']
            # Clean up file
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.debug(f"Cleaned up file: {file_path}")
            return result
        
        text_length = len(parsed_data['text'])
        logger.info(f"[File {file_index}/{total_files}] Resume parsed successfully: {filename} | Text length: {text_length} characters")
        activity_logger.info(f"Parse successful: {filename} | Text extracted: {text_length} characters")
        
        # Generate summary using Azure OpenAI
        logger.info(f"[File {file_index}/{total_files}] Generating summary for: {filename}")
        activity_logger.info(f"AI summarization started: {filename}")
        summary_data = azure_client.summarize_resume(parsed_data['text'])
        
        # Check if it's an error string or structured data
        if isinstance(summary_data, str) and summary_data.startswith("Error"):
            logger.error(f"[File {file_index}/{total_files}] AI summarization failed for {filename}: {summary_data}")
            activity_logger.error(f"AI summarization failed: {filename} | Error: {summary_data}")
            result['error'] = summary_data
            # Clean up file
            if os.path.exists(file_path):
                os.remove(file_path)
            return result
        
        # Handle structured data (dict) or fallback to string
        summary_text = ''
        structured_data = None
        
        if isinstance(summary_data, dict):
            logger.info(f"[File {file_index}/{total_files}] Structured data extracted successfully for: {filename}")
            activity_logger.info(f"AI summarization completed: {filename} | Structured data extracted")
            summary_text = summary_data.get('summary', '')
            structured_data = summary_data
        else:
            # Fallback for string responses
            logger.info(f"[File {file_index}/{total_files}] Summary generated successfully for: {filename}")
            activity_logger.info(f"AI summarization completed: {filename} | Summary length: {len(str(summary_data))} characters")
            summary_text = str(summary_data)
        
        # Add embedding for semantic search and save to database
        try:
            logger.info(f"[File {file_index}/{total_files}] Adding embedding for: {filename} | Session: {session_id}")
            # Thread-safe embedding addition (SQLite handles concurrent writes with lock)
            success = embeddings_svc.add_resume_embedding(
                filename=filename,
                summary=summary_text,
                structured_data=structured_data,
                session_id=session_id
            )
            if success:
                logger.info(f"[File {file_index}/{total_files}] Embedding added successfully for: {filename}")
            else:
                logger.warning(f"[File {file_index}/{total_files}] Embedding not added for: {filename}")
        except Exception as e:
            logger.warning(f"[File {file_index}/{total_files}] Failed to add embedding for {filename}: {str(e)}")
            # Don't fail the whole request if embedding fails
        
        result['success'] = True
        result['summary'] = summary_text
        result['structured_data'] = structured_data
        result['text_length'] = text_length
        
        # Clean up file after processing
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.debug(f"[File {file_index}/{total_files}] Cleaned up processed file: {file_path}")
        
        logger.info(f"[File {file_index}/{total_files}] Successfully processed: {filename}")
        return result
        
    except Exception as e:
        error_msg = f'Processing error: {str(e)}'
        logger.exception(f"[File {file_index}/{total_files}] Exception while processing {file.filename}: {str(e)}")
        error_logger.exception(f"Processing exception: {file.filename} | Error: {str(e)}")
        activity_logger.error(f"Processing exception: {file.filename} | Error: {str(e)}")
        result['error'] = error_msg
        
        # Clean up file on error
        file_path = os.path.join(upload_folder, secure_filename(file.filename))
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.debug(f"[File {file_index}/{total_files}] Cleaned up file after error: {file_path}")
            except Exception as cleanup_error:
                logger.error(f"[File {file_index}/{total_files}] Failed to cleanup file {file_path}: {str(cleanup_error)}")
        
        return result

@bp.route('/')
@login_required
def index():
    """Render main page"""
    logger.info(f"Home page accessed by user: {session.get('email')}")
    activity_logger.info(f"User accessed home page | Email: {session.get('email')}")
    return render_template('index.html')

@bp.route('/auth/login', methods=['GET'])
def login():
    """Render login page"""
    if 'user_id' in session:
        return redirect(url_for('main.index'))
    return render_template('login.html')

@bp.route('/auth/login', methods=['POST'])
def login_post():
    """Handle login form submission"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        remember = data.get('remember', False)

        if not email or not password:
            return jsonify({
                'success': False,
                'message': 'Email and password are required'
            }), 400

        logger.info(f"Login attempt for email: {email}")
        activity_logger.info(f"Login attempt | Email: {email}")

        # Validate email format
        email_valid, email_error = AuthHelper.validate_email(email)
        if not email_valid:
            return jsonify({
                'success': False,
                'message': email_error or 'Invalid email format'
            }), 400

        # Get user from database
        user = user_db.get_user_by_email(email)

        if not user:
            logger.warning(f"Login failed: User not found - {email}")
            activity_logger.warning(f"Login failed: User not found | Email: {email}")
            return jsonify({
                'success': False,
                'message': 'Invalid email or password'
            }), 401

        # Verify password (extracts salt from hash automatically)
        # Hash format: pbkdf2:sha256:150000$<salt>$<hash>
        # The salt is embedded in the hash, so we don't need to store it separately
        logger.debug(f"Verifying password with salted hash for user: {email}")
        if not AuthHelper.verify_password(user['password_hash'], password):
            logger.warning(f"Login failed: Invalid password - {email}")
            activity_logger.warning(f"Login failed: Invalid password | Email: {email}")
            return jsonify({
                'success': False,
                'message': 'Invalid email or password'
            }), 401
        
        logger.debug(f"Password verified successfully using salt from hash for user: {email}")

        # Login successful - set session
        session['user_id'] = user['id']
        session['email'] = user['email']
        if remember:
            session.permanent = True
            current_app.permanent_session_lifetime = timedelta(days=30)

        # Update last login
        user_db.update_last_login(email)

        logger.info(f"Login successful: {email}")
        activity_logger.info(f"Login successful | Email: {email}")

        return jsonify({
            'success': True,
            'message': 'Login successful',
            'redirect': url_for('main.index')
        })

    except Exception as e:
        logger.exception(f"Error in login: {str(e)}")
        error_logger.exception(f"Login error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during login'
        }), 500

@bp.route('/auth/register', methods=['GET'])
def register():
    """Render register page"""
    if 'user_id' in session:
        return redirect(url_for('main.index'))
    return render_template('register.html')

@bp.route('/auth/register', methods=['POST'])
def register_post():
    """Handle registration form submission"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'message': 'Invalid request data'
            }), 400
        
        email = data.get('email', '').strip()
        password = data.get('password', '').strip() if data.get('password') else ''
        confirm_password = data.get('confirmPassword', '').strip() if data.get('confirmPassword') else ''

        logger.info(f"Registration attempt for email: {email} | Password length: {len(password)} | Confirm password length: {len(confirm_password)}")
        activity_logger.info(f"Registration attempt | Email: {email}")

        # Validate email (mandatory, must be @innovasolutions.com)
        email_valid, email_error = AuthHelper.validate_email(email)
        if not email_valid:
            return jsonify({
                'success': False,
                'message': email_error or 'Email is required and must be from @innovasolutions.com domain',
                'field': 'email'
            }), 400

        # Validate password
        password_valid, password_error = PasswordValidator.validate_password(password)
        if not password_valid:
            return jsonify({
                'success': False,
                'message': password_error,
                'field': 'password'
            }), 400

        # Check password match - simple and direct
        if not password or len(password.strip()) == 0:
            logger.warning(f"Empty password field during registration for email: {email}")
            return jsonify({
                'success': False,
                'message': 'Password is required',
                'field': 'password'
            }), 400
        
        if not confirm_password or len(confirm_password.strip()) == 0:
            logger.warning(f"Empty confirm password field during registration for email: {email}")
            return jsonify({
                'success': False,
                'message': 'Please confirm your password',
                'field': 'confirmPassword'
            }), 400
        
        # Compare trimmed passwords - exact match required
        password_trimmed = password.strip()
        confirm_password_trimmed = confirm_password.strip()
        
        if password_trimmed != confirm_password_trimmed:
            logger.warning(f"Password mismatch for email: {email} | Lengths: {len(password_trimmed)} vs {len(confirm_password_trimmed)}")
            return jsonify({
                'success': False,
                'message': 'Passwords do not match',
                'field': 'confirmPassword'
            }), 400

        # Check if email already exists (before hashing to save time)
        existing_user = user_db.get_user_by_email(email)
        if existing_user:
            logger.info(f"Registration blocked: Email already exists - {email}")
            return jsonify({
                'success': False,
                'message': 'Email already registered. Please use a different email or try logging in.',
                'field': 'email'
            }), 400

        # Hash password with explicit salting (32-byte salt + PBKDF2-SHA256 with 150k iterations)
        logger.info(f"Hashing password with salt for user: {email}")
        password_hash = AuthHelper.hash_password(password)
        
        # Verify hash contains salt (format: method$salt$hash)
        if '$' not in password_hash or password_hash.count('$') < 2:
            logger.error(f"Password hash generation failed - salt not included for user: {email}")
            return jsonify({
                'success': False,
                'message': 'Password hashing failed. Please try again.'
            }), 500
        
        logger.info(f"Password hashed successfully with salt for user: {email}")

        # Double-check email doesn't exist (race condition protection)
        existing_user = user_db.get_user_by_email(email)
        if existing_user:
            logger.warning(f"Registration failed: Email already exists - {email}")
            return jsonify({
                'success': False,
                'message': 'Email already registered. Please use a different email or try logging in.',
                'field': 'email'
            }), 400

        # Create user
        success = user_db.create_user(email, password_hash)

        if success:
            logger.info(f"User registered successfully: {email}")
            activity_logger.info(f"User registered | Email: {email}")
            return jsonify({
                'success': True,
                'message': 'Account created successfully'
            })
        else:
            # If create_user failed, check if email exists now (might have been created by another request)
            existing_user = user_db.get_user_by_email(email)
            if existing_user:
                logger.warning(f"Registration failed: Email was created by another request - {email}")
                return jsonify({
                    'success': False,
                    'message': 'Email already registered. Please use a different email or try logging in.',
                    'field': 'email'
                }), 400
            else:
                logger.error(f"Registration failed: Unknown error creating user - {email}")
                return jsonify({
                    'success': False,
                    'message': 'Failed to create account. Please try again.',
                    'field': 'email'
                }), 500

    except Exception as e:
        logger.exception(f"Error in registration: {str(e)}")
        error_logger.exception(f"Registration error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred during registration'
        }), 500

@bp.route('/auth/logout', methods=['POST'])
@login_required
def logout():
    """Handle logout"""
    email = session.get('email', 'Unknown')
    logger.info(f"User logged out: {email}")
    activity_logger.info(f"User logged out | Email: {email}")
    
    session.clear()
    return jsonify({
        'success': True,
        'redirect': url_for('main.login')
    })

@bp.route('/upload', methods=['POST'])
@login_required
def upload_files():
    """Handle multiple file uploads and process resumes"""
    try:
        # Get client IP address
        client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
        
        logger.info(f"Upload request received from IP: {client_ip}")
        activity_logger.info(f"Upload request initiated | IP: {client_ip}")
        
        # Check if files are present
        if 'files' not in request.files:
            logger.warning("Upload request with no files")
            activity_logger.warning("Upload attempt with no files provided")
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        logger.info(f"Received {len(files)} file(s) for processing")
        activity_logger.info(f"Files received: {len(files)} file(s)")
        
        # Validate number of files
        if len(files) > Config.MAX_RESUMES:
            logger.warning(f"Too many files: {len(files)} (max: {Config.MAX_RESUMES})")
            activity_logger.warning(f"Upload rejected: Too many files ({len(files)} > {Config.MAX_RESUMES})")
            return jsonify({
                'error': f'Maximum {Config.MAX_RESUMES} resumes allowed at once'
            }), 400
        
        if len(files) == 0:
            logger.warning("Upload request with empty file list")
            activity_logger.warning("Upload attempt with no files selected")
            return jsonify({'error': 'No files selected'}), 400
        
        # Initialize Azure OpenAI client
        logger.info("Initializing Azure OpenAI client")
        azure_client = AzureOpenAIClient(
            api_key=Config.AZURE_OPENAI_KEY,
            endpoint=Config.AZURE_OPENAI_ENDPOINT
        )
        
        # Get embeddings service instance (shared across all threads)
        # This loads the model ONCE, not per file
        embeddings_svc = get_embeddings_service()
        
        # Get or create session ID
        if 'session_id' not in session:
            session['session_id'] = embeddings_svc.get_session_id()
        
        session_id = session['session_id']
        upload_folder = current_app.config['UPLOAD_FOLDER']
        total_files = len(files)
        
        max_workers = Config.MAX_WORKERS
        logger.info(f"Starting parallel processing of {total_files} file(s) with {max_workers} workers")
        activity_logger.info(f"Parallel processing initiated | Files: {total_files} | Workers: {max_workers}")
        
        # Dictionary to store results by file index (to preserve order)
        results_dict = {}
        successful_count = 0
        failed_count = 0
        
        # Process files in parallel using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all files for processing
            future_to_file = {
                executor.submit(
                    process_single_file,
                    file,
                    idx,
                    total_files,
                    azure_client,
                    embeddings_svc,  # Pass shared instance
                    session_id,
                    upload_folder
                ): (idx, file.filename)
                for idx, file in enumerate(files, 1)
                if file.filename != ''  # Skip empty filenames
            }
            
            # Process results as they complete (preserve order by storing in dict)
            completed_count = 0
            for future in as_completed(future_to_file):
                completed_count += 1
                file_index, filename = future_to_file[future]
                
                try:
                    result = future.result()  # Get the result (may raise exception)
                    results_dict[file_index] = result  # Store by index to preserve order
                    
                    if result['success']:
                        successful_count += 1
                        logger.info(f"[{completed_count}/{total_files}] ✓ Completed: {filename}")
                    else:
                        failed_count += 1
                        logger.warning(f"[{completed_count}/{total_files}] ✗ Failed: {filename} - {result.get('error', 'Unknown error')}")
                        
                except Exception as e:
                    # Handle unexpected exceptions from worker thread
                    logger.exception(f"[{completed_count}/{total_files}] Exception in worker thread for {filename}: {str(e)}")
                    error_logger.exception(f"Worker thread exception: {filename} | Error: {str(e)}")
                    results_dict[file_index] = {
                        'filename': filename,
                        'success': False,
                        'error': f'Worker thread error: {str(e)}',
                        'summary': None
                    }
                    failed_count += 1
        
        # Convert results dict to ordered list (sorted by file index)
        results = [results_dict[idx] for idx in sorted(results_dict.keys())]
        
        total_processed = len(results)
        logger.info(f"Processing completed | Total: {total_processed} | Successful: {successful_count} | Failed: {failed_count}")
        activity_logger.info(f"Batch processing completed | Total: {total_processed} | Successful: {successful_count} | Failed: {failed_count} | IP: {client_ip}")
        
        return jsonify({
            'success': True,
            'results': results,
            'total_processed': total_processed,
            'successful': successful_count
        })
        
    except Exception as e:
        logger.exception(f"Server error in upload_files: {str(e)}")
        error_logger.exception(f"Server error in upload_files: {str(e)}")
        activity_logger.error(f"Server error occurred during upload processing: {str(e)}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@bp.route('/chatbot/search', methods=['POST'])
@login_required
def chatbot_search():
    """Handle chatbot semantic search queries with query rewriting"""
    try:
        data = request.get_json()
        original_query = data.get('query', '').strip()
        
        if not original_query:
            return jsonify({'error': 'Query is required'}), 400
        
        logger.info(f"Chatbot search query (original): '{original_query}'")
        activity_logger.info(f"Chatbot search | Original query: '{original_query}'")
        
        # Initialize Azure OpenAI client for query rewriting
        azure_client = AzureOpenAIClient(
            api_key=Config.AZURE_OPENAI_KEY,
            endpoint=Config.AZURE_OPENAI_ENDPOINT
        )
        
        # Rewrite/improve the query using LLM
        rewritten_query = azure_client.rewrite_query(original_query)
        
        # Use rewritten query for search (fallback to original if rewriting failed)
        search_query = rewritten_query if rewritten_query else original_query
        
        # Log if query was rewritten
        if rewritten_query.lower() != original_query.lower():
            logger.info(f"Query rewritten | Original: '{original_query}' | Rewritten: '{rewritten_query}'")
            activity_logger.info(f"Query rewritten | Original: '{original_query}' | Rewritten: '{rewritten_query}'")
        else:
            logger.debug(f"Query unchanged after rewriting: '{original_query}'")
        
        embeddings_svc = get_embeddings_service()
        
        # Get session ID if available (search all sessions if not set)
        session_id = session.get('session_id') if 'session_id' in session else None
        
        # Check resume count
        resume_count = embeddings_svc.db.get_resume_count(session_id) if session_id else embeddings_svc.db.get_resume_count()
        
        if resume_count == 0:
            logger.warning(f"Chatbot search attempted but no resumes found (session_id: {session_id})")
            return jsonify({
                'success': False,
                'error': 'no_resumes',
                'message': 'No resumes have been processed yet. Please upload and process resumes first.',
                'count': 0,
                'results': []
            })
        
        logger.info(f"Searching through {resume_count} resumes (session_id: {session_id}) | Query: '{search_query}'")
        results = embeddings_svc.search(search_query, top_k=5, session_id=session_id)
        
        # Format results for frontend
        formatted_results = []
        for resume_data, similarity_score in results:
            formatted_results.append({
                'filename': resume_data['filename'],
                'summary': resume_data['summary'],
                'structured_data': resume_data['structured_data'],
                'similarity': round(similarity_score * 100, 2)  # Convert to percentage
            })
        
        logger.info(f"Chatbot search completed | Original: '{original_query}' | Search: '{search_query}' | Results: {len(formatted_results)}")
        activity_logger.info(f"Chatbot search completed | Original: '{original_query}' | Search: '{search_query}' | Results found: {len(formatted_results)}")
        
        return jsonify({
            'success': True,
            'original_query': original_query,
            'rewritten_query': rewritten_query,
            'query': search_query,  # Keep for backward compatibility
            'results': formatted_results,
            'count': len(formatted_results)
        })
        
    except Exception as e:
        logger.exception(f"Error in chatbot_search: {str(e)}")
        error_logger.exception(f"Error in chatbot_search: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'search_error',
            'message': f'Search error: {str(e)}',
            'count': 0,
            'results': []
        }), 500

@bp.route('/chatbot/status', methods=['GET'])
@login_required
def chatbot_status():
    """Get chatbot/embeddings status"""
    try:
        embeddings_svc = get_embeddings_service()
        session_id = session.get('session_id') if 'session_id' in session else None
        
        # Get count from database
        resume_count = embeddings_svc.db.get_resume_count(session_id) if session_id else embeddings_svc.db.get_resume_count()
        
        return jsonify({
            'success': True,
            'resume_count': resume_count,
            'ready': resume_count > 0,
            'session_id': session_id
        })
    except Exception as e:
        logger.exception(f"Error in chatbot_status: {str(e)}")
        return jsonify({
            'success': False,
            'resume_count': 0,
            'ready': False,
            'error': str(e)
        }), 500

@bp.route('/auth/status', methods=['GET'])
def auth_status():
    """Get authentication status"""
    if 'user_id' in session:
        return jsonify({
            'logged_in': True,
            'email': session.get('email'),
            'user_id': session.get('user_id')
        })
    return jsonify({
        'logged_in': False
    })

@bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    logger.debug("Health check requested")
    return jsonify({'status': 'healthy', 'service': 'resume-parser'}), 200