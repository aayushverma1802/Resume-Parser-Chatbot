// Authentication JavaScript

class AuthApp {
    constructor() {
        this.init();
    }

    init() {
        // Check if we're on login or register page
        const loginForm = document.getElementById('loginForm');
        const registerForm = document.getElementById('registerForm');

        if (loginForm) {
            this.initLogin();
        }

        if (registerForm) {
            this.initRegister();
        }

        // Initialize password toggles
        this.initPasswordToggles();
    }

    initLogin() {
        const form = document.getElementById('loginForm');
        const emailInput = document.getElementById('email');
        const passwordInput = document.getElementById('password');
        const loginBtn = document.getElementById('loginBtn');
        const loginLoader = document.getElementById('loginLoader');
        const btnText = loginBtn.querySelector('.btn-text');

        // Real-time email validation
        emailInput.addEventListener('input', () => {
            this.validateEmail(emailInput.value);
        });

        form.addEventListener('submit', async (e) => {
            e.preventDefault();

            const email = emailInput.value.trim();
            const password = passwordInput.value;
            const remember = document.getElementById('rememberMe')?.checked || false;

            // Clear previous errors
            this.clearErrors();

            // Basic validation
            const emailValid = this.validateEmail(email);
            if (!emailValid) {
                return;
            }

            if (!password) {
                this.showError('passwordError', 'Password is required');
                return;
            }

            // Disable form
            loginBtn.disabled = true;
            btnText.style.display = 'none';
            loginLoader.style.display = 'flex';

            try {
                const response = await fetch('/auth/login', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        email,
                        password,
                        remember
                    })
                });

                const data = await response.json();

                if (response.ok && data.success) {
                    this.showToast('Login successful! Redirecting...', 'success');
                    setTimeout(() => {
                        window.location.href = data.redirect || '/';
                    }, 1000);
                } else {
                    this.showError('emailError', data.message || 'Invalid email or password');
                    this.showToast(data.message || 'Login failed', 'error');
                }
            } catch (error) {
                console.error('Login error:', error);
                this.showToast('An error occurred. Please try again.', 'error');
            } finally {
                loginBtn.disabled = false;
                btnText.style.display = 'block';
                loginLoader.style.display = 'none';
            }
        });
    }

    initRegister() {
        const form = document.getElementById('registerForm');
        const emailInput = document.getElementById('email');
        const passwordInput = document.getElementById('password');
        const confirmPasswordInput = document.getElementById('confirmPassword');
        const registerBtn = document.getElementById('registerBtn');
        const registerLoader = document.getElementById('registerLoader');
        const btnText = registerBtn.querySelector('.btn-text');

        // Real-time password validation
        passwordInput.addEventListener('input', () => {
            const password = passwordInput.value;
            this.validatePasswordStrength(password);
            // Only check match if confirm password has been entered
            if (confirmPasswordInput.value.length > 0) {
                this.checkPasswordMatch(password, confirmPasswordInput.value);
            }
        });

        confirmPasswordInput.addEventListener('input', () => {
            // Only check match if password has been entered
            if (passwordInput.value.length > 0) {
                this.checkPasswordMatch(passwordInput.value, confirmPasswordInput.value);
            } else {
                // Clear error if password field is empty
                this.clearError('confirmPasswordError');
            }
        });

        // Handle paste events - check match after paste
        passwordInput.addEventListener('paste', (e) => {
            setTimeout(() => {
                if (confirmPasswordInput.value.length > 0) {
                    this.checkPasswordMatch(passwordInput.value, confirmPasswordInput.value);
                }
            }, 0);
        });

        confirmPasswordInput.addEventListener('paste', (e) => {
            setTimeout(() => {
                if (passwordInput.value.length > 0) {
                    this.checkPasswordMatch(passwordInput.value, confirmPasswordInput.value);
                }
            }, 0);
        });

        // Real-time email validation
        emailInput.addEventListener('input', () => {
            this.validateEmail(emailInput.value);
        });

        form.addEventListener('submit', async (e) => {
            e.preventDefault();

            const email = emailInput.value.trim();
            const password = passwordInput.value;
            const confirmPassword = confirmPasswordInput.value;

            // Clear all previous errors
            this.clearErrors();
            let isValid = true;

            // 1. Email validation
            if (!this.validateEmail(email)) {
                isValid = false;
            }

            // 2. Password validation
            const passwordTrimmed = password ? password.trim() : '';
            const confirmPasswordTrimmed = confirmPassword ? confirmPassword.trim() : '';
            
            if (!passwordTrimmed) {
                this.showError('passwordError', 'Password is required');
                isValid = false;
            } else {
                // Validate password strength
                if (!this.validatePassword(passwordTrimmed)) {
                    isValid = false;
                }
            }

            // 3. Confirm password validation
            if (!confirmPasswordTrimmed) {
                this.showError('confirmPasswordError', 'Please confirm your password');
                isValid = false;
            } else if (passwordTrimmed && passwordTrimmed !== confirmPasswordTrimmed) {
                // Only check match if password is also filled
                this.showError('confirmPasswordError', 'Passwords do not match');
                isValid = false;
            }

            // Stop here if validation failed
            if (!isValid) {
                return;
            }

            // Disable form
            registerBtn.disabled = true;
            btnText.style.display = 'none';
            registerLoader.style.display = 'flex';

            try {
                const response = await fetch('/auth/register', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        email,
                        password: passwordTrimmed,
                        confirmPassword: confirmPasswordTrimmed
                    })
                });

                const data = await response.json();

                if (response.ok && data.success) {
                    this.showToast('Account created successfully! Redirecting to login...', 'success');
                    setTimeout(() => {
                        window.location.href = '/auth/login';
                    }, 1500);
                } else {
                    if (data.field) {
                        this.showError(`${data.field}Error`, data.message);
                    } else {
                        this.showToast(data.message || 'Registration failed', 'error');
                    }
                }
            } catch (error) {
                console.error('Registration error:', error);
                this.showToast('An error occurred. Please try again.', 'error');
            } finally {
                registerBtn.disabled = false;
                btnText.style.display = 'block';
                registerLoader.style.display = 'none';
            }
        });
    }

    validateEmail(email) {
        const errorEl = document.getElementById('emailError');
        
        if (!email) {
            this.showError('emailError', 'Email is required');
            return false;
        }

        const emailPattern = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
        if (!emailPattern.test(email)) {
            this.showError('emailError', 'Invalid email format');
            return false;
        }

        // Check for @innovasolutions.com domain
        if (!email.toLowerCase().endsWith('@innovasolutions.com')) {
            this.showError('emailError', 'Email must be from @innovasolutions.com domain');
            return false;
        }

        this.clearError('emailError');
        return true;
    }

    validatePassword(password) {
        const requirements = {
            length: password.length >= 8,
            uppercase: /[A-Z]/.test(password),
            lowercase: /[a-z]/.test(password),
            number: /\d/.test(password),
            special: /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)
        };

        // Update requirement indicators
        document.getElementById('req-length').classList.toggle('valid', requirements.length);
        document.getElementById('req-uppercase').classList.toggle('valid', requirements.uppercase);
        document.getElementById('req-lowercase').classList.toggle('valid', requirements.lowercase);
        document.getElementById('req-number').classList.toggle('valid', requirements.number);
        document.getElementById('req-special').classList.toggle('valid', requirements.special);

        // Check all requirements
        const allValid = Object.values(requirements).every(req => req === true);

        if (!allValid) {
            if (!requirements.length) {
                this.showError('passwordError', 'Password must be at least 8 characters');
            } else if (!requirements.uppercase) {
                this.showError('passwordError', 'Password must contain at least one uppercase letter');
            } else if (!requirements.lowercase) {
                this.showError('passwordError', 'Password must contain at least one lowercase letter');
            } else if (!requirements.number) {
                this.showError('passwordError', 'Password must contain at least one number');
            } else if (!requirements.special) {
                this.showError('passwordError', 'Password must contain at least one special character');
            }
            return false;
        }

        // Check for weak passwords
        const weakPasswords = ['password', 'password123', '12345678', 'qwerty123', 'admin123'];
        if (weakPasswords.includes(password.toLowerCase())) {
            this.showError('passwordError', 'Password is too common. Please choose a stronger password');
            return false;
        }

        this.clearError('passwordError');
        return true;
    }

    validatePasswordStrength(password) {
        const strengthFill = document.getElementById('strengthFill');
        const strengthText = document.getElementById('strengthText');

        if (!strengthFill || !strengthText) return;

        let score = 0;
        let strength = 'weak';

        if (password.length >= 8) score++;
        if (password.length >= 12) score++;
        if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
        if (/\d/.test(password)) score++;
        if (/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)) score++;
        if (password.length >= 16) score++;

        if (score <= 2) strength = 'weak';
        else if (score <= 4) strength = 'medium';
        else if (score <= 5) strength = 'strong';
        else strength = 'very-strong';

        strengthFill.className = `strength-fill ${strength}`;
        strengthText.textContent = `Password strength: ${strength.charAt(0).toUpperCase() + strength.slice(1).replace('-', ' ')}`;
    }

    checkPasswordMatch(password, confirmPassword) {
        // Clear error first
        this.clearError('confirmPasswordError');
        
        // If either is empty, don't show error (user is still typing)
        if (!password || password.trim().length === 0) {
            return true;
        }
        
        if (!confirmPassword || confirmPassword.trim().length === 0) {
            return true;
        }

        // Compare trimmed values
        if (password.trim() !== confirmPassword.trim()) {
            this.showError('confirmPasswordError', 'Passwords do not match');
            return false;
        }

        // Passwords match
        return true;
    }

    initPasswordToggles() {
        const toggles = document.querySelectorAll('.password-toggle');
        toggles.forEach(toggle => {
            toggle.addEventListener('click', () => {
                const wrapper = toggle.closest('.password-input-wrapper');
                const input = wrapper.querySelector('input');
                const isPassword = input.type === 'password';
                
                input.type = isPassword ? 'text' : 'password';
                toggle.classList.toggle('active', isPassword);
            });
        });
    }

    showError(fieldId, message) {
        const errorEl = document.getElementById(fieldId);
        if (errorEl) {
            errorEl.textContent = message;
        }
    }

    clearError(fieldId) {
        const errorEl = document.getElementById(fieldId);
        if (errorEl) {
            errorEl.textContent = '';
        }
    }

    clearErrors() {
        const errorElements = document.querySelectorAll('.error-message');
        errorElements.forEach(el => {
            el.textContent = '';
        });
    }

    showToast(message, type = 'info') {
        const container = document.getElementById('toastContainer') || document.body;
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-message">${this.escapeHtml(message)}</div>
            <button class="toast-close" onclick="this.parentElement.remove()">×</button>
        `;
        
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 5000);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    new AuthApp();
});
