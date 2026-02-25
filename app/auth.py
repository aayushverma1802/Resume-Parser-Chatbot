import re
import secrets
import hashlib
from werkzeug.security import generate_password_hash, check_password_hash
from typing import Tuple, Optional
from app.logger_config import get_logger, get_error_logger

logger = get_logger(__name__)
error_logger = get_error_logger()

class PasswordValidator:
    """Password strength validator"""
    
    @staticmethod
    def validate_password(password: str) -> Tuple[bool, str]:
        """
        Validate password strength
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not password:
            return False, "Password is required"
        
        if len(password) < 8:
            return False, "Password must be at least 8 characters long"
        
        if len(password) > 128:
            return False, "Password must be less than 128 characters"
        
        # Check for at least one uppercase letter
        if not re.search(r'[A-Z]', password):
            return False, "Password must contain at least one uppercase letter"
        
        # Check for at least one lowercase letter
        if not re.search(r'[a-z]', password):
            return False, "Password must contain at least one lowercase letter"
        
        # Check for at least one digit
        if not re.search(r'\d', password):
            return False, "Password must contain at least one number"
        
        # Check for at least one special character
        if not re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
            return False, "Password must contain at least one special character (!@#$%^&*...)"
        
        # Check for common weak passwords
        weak_passwords = ['password', 'password123', '12345678', 'qwerty123', 'admin123']
        if password.lower() in weak_passwords:
            return False, "Password is too common. Please choose a stronger password"
        
        return True, ""
    
    @staticmethod
    def get_password_strength(password: str) -> str:
        """
        Get password strength indicator
        
        Returns:
            'weak', 'medium', 'strong', or 'very_strong'
        """
        score = 0
        
        if len(password) >= 8:
            score += 1
        if len(password) >= 12:
            score += 1
        if re.search(r'[A-Z]', password) and re.search(r'[a-z]', password):
            score += 1
        if re.search(r'\d', password):
            score += 1
        if re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
            score += 1
        if len(password) >= 16:
            score += 1
        
        if score <= 2:
            return 'weak'
        elif score <= 4:
            return 'medium'
        elif score <= 5:
            return 'strong'
        else:
            return 'very_strong'

class AuthHelper:
    """Authentication helper functions with explicit salting and hashing"""
    
    # PBKDF2 configuration
    PBKDF2_ITERATIONS = 150000  # High iteration count for security
    SALT_LENGTH = 32  # 32 bytes = 256 bits of salt (very secure)
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Generate password hash with explicit salting using PBKDF2-SHA256
        
        Uses:
        - Random salt generation (32 bytes = 256 bits)
        - PBKDF2 with SHA-256
        - 150,000 iterations (high security)
        - Salt is automatically included in the hash string
        
        Format: pbkdf2:sha256:150000$<salt>$<hash>
        """
        # Generate explicit random salt (32 bytes = 256 bits for maximum security)
        # Werkzeug's generate_password_hash automatically generates a unique salt
        # for each password, but we're making it explicit with longer salt_length
        
        # Use PBKDF2-SHA256 with high iteration count and long salt
        password_hash = generate_password_hash(
            password,
            method=f'pbkdf2:sha256:{AuthHelper.PBKDF2_ITERATIONS}',
            salt_length=AuthHelper.SALT_LENGTH
        )
        
        # Log that salting is being used (without exposing the actual salt/hash)
        logger.debug(f"Password hashed with PBKDF2-SHA256, salt_length={AuthHelper.SALT_LENGTH}, iterations={AuthHelper.PBKDF2_ITERATIONS}")
        
        # Verify the hash format includes salt (should be: method$salt$hash)
        if '$' not in password_hash or password_hash.count('$') < 2:
            error_logger.error("Generated password hash does not contain salt!")
            raise ValueError("Password hash generation failed - salt not included")
        
        # Extract salt from hash for verification (format: pbkdf2:sha256:iterations$salt$hash)
        parts = password_hash.split('$')
        if len(parts) >= 3:
            salt_part = parts[1]  # The salt is in the second part
            logger.debug(f"Password hash generated successfully with salt (length: {len(salt_part)} chars)")
        
        return password_hash
    
    @staticmethod
    def verify_password(password_hash: str, password: str) -> bool:
        """
        Verify password against hash (automatically extracts salt from hash)
        
        The hash string contains the salt, so we don't need to store it separately.
        Format: pbkdf2:sha256:iterations$salt$hash
        """
        if not password_hash or not password:
            return False
        
        # Verify hash format includes salt
        if '$' not in password_hash or password_hash.count('$') < 2:
            logger.warning("Password hash format invalid - missing salt")
            return False
        
        # Extract method info to verify it's using PBKDF2 with salt
        parts = password_hash.split('$')
        if len(parts) >= 3:
            method_part = parts[0]  # e.g., "pbkdf2:sha256:150000"
            salt_part = parts[1]    # The salt
            
            # Verify it's using PBKDF2 (which includes salting)
            if not method_part.startswith('pbkdf2:'):
                logger.warning(f"Password hash not using PBKDF2 method: {method_part}")
                return False
            
            logger.debug(f"Verifying password with salt (salt length: {len(salt_part)} chars)")
        
        # Werkzeug's check_password_hash automatically extracts salt from hash
        # and uses it to verify the password
        is_valid = check_password_hash(password_hash, password)
        
        if is_valid:
            logger.debug("Password verification successful (salt extracted from hash)")
        else:
            logger.debug("Password verification failed")
        
        return is_valid
    
    @staticmethod
    def validate_email(email: str) -> Tuple[bool, str]:
        """Validate email format - must be @innovasolutions.com domain"""
        if not email:
            return False, "Email is required"
        
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return False, "Invalid email format"
        
        # Check for @innovasolutions.com domain
        if not email.lower().endswith('@innovasolutions.com'):
            return False, "Email must be from @innovasolutions.com domain"
        
        return True, ""
