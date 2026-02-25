class ResumeParserApp {
    constructor() {
        this.files = [];
        this.maxFiles = 50;
        this.allowedTypes = ['.pdf', '.docx', '.doc', '.txt', '.pptx'];
        this.maxFileSize = 10 * 1024 * 1024;
        
        this.init();
    }

    init() {
        this.initTheme();
        this.showLoadingScreen();
        
        // OPTIMIZED: Initialize immediately, don't wait for animation
        // Animation runs in parallel, but app is ready as soon as DOM is ready
        try {
            this.initializeElements();
            this.attachEventListeners();
            this.initChatbot();
            this.initUserInfo();
            
            // Hide loading screen immediately after initialization (fast startup)
            // Animation can continue in background but won't block UI
            setTimeout(() => {
                this.hideLoadingScreen();
            }, 100); // Small delay to ensure DOM is ready
        } catch (error) {
            console.error('Error initializing app:', error);
            // Still hide loading screen even if there's an error
            this.hideLoadingScreen();
        }
        
        // Fallback timeout to ensure loading screen always hides (max 1 second)
        const fallbackTimeout = setTimeout(() => {
            console.warn('Loading screen fallback: Force hiding after timeout');
            this.hideLoadingScreen();
        }, 1000);
        
        // Start progress animation in background (non-blocking)
        this.animateProgressBar().then(() => {
            clearTimeout(fallbackTimeout);
        }).catch((error) => {
            clearTimeout(fallbackTimeout);
            console.error('Error in progress animation:', error);
        });
    }

    initTheme() {
        // Get saved theme or default to light
        const savedTheme = localStorage.getItem('theme') || 'light';
        document.documentElement.setAttribute('data-theme', savedTheme);
    }
    animateProgressBar() {
        return new Promise((resolve, reject) => {
            try {
                const progressBar = document.getElementById('progressBar');
                const loadingPercentage = document.getElementById('loadingPercentage');
                
                if (!progressBar || !loadingPercentage) {
                    console.warn('Progress bar elements not found, resolving immediately');
                    resolve();
                    return;
                }
                
                let progress = 0;
                const targetProgress = 100;
                const duration = 1200; // 1.2 seconds total
                const startTime = Date.now();
                let animationFrameId = null;
                
                const animate = () => {
                    try {
                        const elapsed = Date.now() - startTime;
                        progress = Math.min((elapsed / duration) * targetProgress, targetProgress);
                        
                        progressBar.style.width = progress + '%';
                        loadingPercentage.textContent = Math.floor(progress) + '%';
                        
                        if (progress >= targetProgress) {
                            // Ensure we show 100%
                            progressBar.style.width = '100%';
                            loadingPercentage.textContent = '100%';
                            // Cancel any pending animation frame
                            if (animationFrameId) {
                                cancelAnimationFrame(animationFrameId);
                            }
                            // Wait a moment then resolve
                            setTimeout(() => {
                                resolve();
                            }, 150);
                        } else {
                            animationFrameId = requestAnimationFrame(animate);
                        }
                    } catch (error) {
                        console.error('Error in animation loop:', error);
                        if (animationFrameId) {
                            cancelAnimationFrame(animationFrameId);
                        }
                        reject(error);
                    }
                };
                
                animationFrameId = requestAnimationFrame(animate);
                
                // Safety timeout - resolve after max duration + buffer
                setTimeout(() => {
                    if (animationFrameId) {
                        cancelAnimationFrame(animationFrameId);
                    }
                    progressBar.style.width = '100%';
                    loadingPercentage.textContent = '100%';
                    resolve();
                }, duration + 500);
            } catch (error) {
                console.error('Error setting up progress animation:', error);
                reject(error);
            }
        });
    }
    showLoadingScreen() {
        const loadingScreen = document.getElementById('loadingScreen');
        const appWrapper = document.getElementById('appWrapper');
        const progressBar = document.getElementById('progressBar');
        
        if (loadingScreen) {
            loadingScreen.classList.remove('hidden');
        }
        
        if (progressBar) {
            progressBar.style.width = '0%';
        }
        
        if (appWrapper) {
            appWrapper.style.opacity = '0';
        }
    }
    hideLoadingScreen() {
        try {
            const loadingScreen = document.getElementById('loadingScreen');
            const appWrapper = document.getElementById('appWrapper');
            
            if (!loadingScreen || !appWrapper) {
                console.warn('Loading screen or app wrapper not found');
                return;
            }
            
            // Hide loading screen
            loadingScreen.classList.add('hidden');
            
            // Show app wrapper
            appWrapper.style.opacity = '1';
            appWrapper.classList.add('loaded');
            
            // Trigger intro animations after loading screen fades out
            setTimeout(() => {
                appWrapper.classList.add('animate-in');
                // Remove loading screen from DOM after animation completes
                setTimeout(() => {
                    if (loadingScreen) {
                        loadingScreen.style.display = 'none';
                    }
                }, 500);
            }, 500);
        } catch (error) {
            console.error('Error hiding loading screen:', error);
            // Force hide as fallback
            const loadingScreen = document.getElementById('loadingScreen');
            const appWrapper = document.getElementById('appWrapper');
            if (loadingScreen) {
                loadingScreen.style.display = 'none';
            }
            if (appWrapper) {
                appWrapper.style.opacity = '1';
            }
        }
    }

    initializeElements() {
        this.fileInput = document.getElementById('fileInput');
        this.browseBtn = document.getElementById('browseBtn');
        this.uploadArea = document.getElementById('uploadArea');
        this.uploadCard = document.getElementById('uploadCard');
        this.fileList = document.getElementById('fileList');
        this.processBtn = document.getElementById('processBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.resultsSection = document.getElementById('resultsSection');
        this.resultsContainer = document.getElementById('resultsContainer');
        this.resultsStats = document.getElementById('resultsStats');
        this.btnLoader = document.getElementById('btnLoader');
        this.userInfo = document.getElementById('userInfo');
        this.emailDisplay = document.getElementById('emailDisplay');
        this.logoutBtn = document.getElementById('logoutBtn');
        this.btnText = document.querySelector('.btn-text');
        this.fileCount = document.getElementById('fileCount');
        this.fileCountNav = document.getElementById('fileCountNav');
        this.emptyState = document.getElementById('emptyState');
        this.themeToggle = document.getElementById('themeToggle');
        this.summarySearchInput = document.getElementById('summarySearchInput');
        this.searchClearBtn = document.getElementById('searchClearBtn');
        this.allResults = []; // Store all results for filtering
    }

    attachEventListeners() {
        // Make entire upload area clickable
        if (this.uploadArea) {
            this.uploadArea.addEventListener('click', (e) => {
                // Don't trigger if clicking the link button (it has its own handler)
                if (!e.target.closest('.link-button')) {
                    e.preventDefault();
                    this.fileInput.click();
                }
            });
        }
        
        this.browseBtn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation(); // Prevent triggering uploadArea click
            this.fileInput.click();
        });
        
        this.fileInput.addEventListener('change', (e) => this.handleFileSelect(e));
        this.uploadCard.addEventListener('dragover', (e) => this.handleDragOver(e));
        this.uploadCard.addEventListener('dragleave', (e) => this.handleDragLeave(e));
        this.uploadCard.addEventListener('drop', (e) => this.handleDrop(e));
        this.processBtn.addEventListener('click', () => this.processFiles());
        this.clearBtn.addEventListener('click', () => this.clearFiles());
        
        // Theme toggle
        if (this.themeToggle) {
            this.themeToggle.addEventListener('click', () => this.toggleTheme());
        }
        
        // Logout button
        if (this.logoutBtn) {
            this.logoutBtn.addEventListener('click', () => this.handleLogout());
        }
        
        // Search functionality
        if (this.summarySearchInput) {
            this.summarySearchInput.addEventListener('input', (e) => this.handleSearch(e));
            this.summarySearchInput.addEventListener('keydown', (e) => {
                if (e.key === 'Escape') {
                    this.clearSearch();
                }
            });
        }
        
        if (this.searchClearBtn) {
            this.searchClearBtn.addEventListener('click', () => this.clearSearch());
        }
    }
    
    initUserInfo() {
        // OPTIMIZED: Non-blocking user info check (runs async, doesn't delay page load)
        // Check if user is logged in and display first name only
        // Use requestIdleCallback if available for better performance
        const checkUserInfo = () => {
            fetch('/auth/status')
                .then(response => response.json())
                .then(data => {
                    if (data.logged_in && data.email) {
                        if (this.userInfo) {
                            this.userInfo.style.display = 'flex';
                        }
                        if (this.emailDisplay) {
                            // Extract first name from email (part before @ or before first dot)
                            const firstName = this.extractFirstName(data.email);
                            this.emailDisplay.textContent = firstName;
                        }
                    }
                })
                .catch(error => {
                    console.error('Error checking user status:', error);
                });
        };
        
        // Run after page is interactive (non-blocking)
        if ('requestIdleCallback' in window) {
            requestIdleCallback(checkUserInfo, { timeout: 2000 });
        } else {
            setTimeout(checkUserInfo, 100);
        }
    }
    
    extractFirstName(email) {
        if (!email) return '';
        // Extract first name from email (e.g., "aayush.verma@innovasolutions.com" -> "aayush")
        // Get the part before @, then get the part before the first dot
        const localPart = email.split('@')[0];
        const firstName = localPart.split('.')[0];
        // Capitalize first letter
        return firstName.charAt(0).toUpperCase() + firstName.slice(1).toLowerCase();
    }
    
    async handleLogout() {
        try {
            const response = await fetch('/auth/logout', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showToast('Logged out successfully', 'success');
                setTimeout(() => {
                    window.location.href = data.redirect || '/auth/login';
                }, 1000);
            } else {
                this.showToast('Logout failed', 'error');
            }
        } catch (error) {
            console.error('Logout error:', error);
            this.showToast('An error occurred during logout', 'error');
        }
    }

    toggleTheme() {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        
        document.documentElement.setAttribute('data-theme', newTheme);
        localStorage.setItem('theme', newTheme);
    }

    handleDragOver(e) {
        e.preventDefault();
        e.stopPropagation();
        this.uploadCard.classList.add('drag-over');
    }

    handleDragLeave(e) {
        e.preventDefault();
        e.stopPropagation();
        if (!this.uploadCard.contains(e.relatedTarget)) {
            this.uploadCard.classList.remove('drag-over');
        }
    }

    handleDrop(e) {
        e.preventDefault();
        e.stopPropagation();
        this.uploadCard.classList.remove('drag-over');
        const files = Array.from(e.dataTransfer.files);
        this.addFiles(files);
    }

    handleFileSelect(e) {
        const files = Array.from(e.target.files);
        this.addFiles(files);
    }

    validateFile(file) {
        const extension = '.' + file.name.split('.').pop().toLowerCase();
        if (!this.allowedTypes.includes(extension)) {
            return { valid: false, error: `File type ${extension} not allowed` };
        }
        if (file.size > this.maxFileSize) {
            return { valid: false, error: `File exceeds 10MB limit` };
        }
        return { valid: true };
    }

    addFiles(newFiles) {
        const validFiles = [];
        const errors = [];
        
        if (this.files.length + newFiles.length > this.maxFiles) {
            this.showToast(`Max ${this.maxFiles} files. Adding first ${this.maxFiles - this.files.length}`, 'error');
            newFiles = newFiles.slice(0, this.maxFiles - this.files.length);
        }
        
        newFiles.forEach(file => {
            if (this.files.some(f => f.name === file.name && f.size === file.size)) {
                errors.push(`${file.name} already added`);
                return;
            }
            const validation = this.validateFile(file);
            if (validation.valid) {
                validFiles.push(file);
            } else {
                errors.push(`${file.name}: ${validation.error}`);
            }
        });
        
        if (errors.length > 0) {
            errors.forEach(error => this.showToast(error, 'error'));
        }
        
        if (validFiles.length > 0) {
            this.files.push(...validFiles);
            this.updateFileList();
            this.updateUI();
            this.showToast(`Added ${validFiles.length} file(s)`, 'success');
        }
    }

    removeFile(index) {
        this.files.splice(index, 1);
        this.updateFileList();
        this.updateUI();
    }

    updateFileList() {
        if (this.files.length === 0) {
            this.fileList.classList.remove('has-files');
            this.fileList.innerHTML = '';
            return;
        }
        
        this.fileList.classList.add('has-files');
        this.fileList.innerHTML = this.files.map((file, index) => `
            <div class="file-item">
                <div class="file-icon">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                    </svg>
                </div>
                <div class="file-info">
                    <div class="file-name">${this.escapeHtml(file.name)}</div>
                    <div class="file-size">${this.formatFileSize(file.size)}</div>
                </div>
                <button class="file-remove" onclick="app.removeFile(${index})" title="Remove">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
        `).join('');
    }

    updateUI() {
        this.processBtn.disabled = this.files.length === 0;
        this.clearBtn.style.display = this.files.length > 0 ? 'inline-flex' : 'none';
        
        const count = this.files.length;
        if (this.fileCount) {
            this.fileCount.textContent = `${count} selected`;
        }
        if (this.fileCountNav) {
            this.fileCountNav.textContent = `${count} file${count !== 1 ? 's' : ''}`;
        }
    }

    async processFiles() {
        if (this.files.length === 0) return;
        
        this.processBtn.disabled = true;
        if (this.btnText) this.btnText.style.display = 'none';
        if (this.btnLoader) this.btnLoader.style.display = 'flex';
        
        // Show results section
        this.resultsSection.style.display = 'flex';
        if (this.emptyState) this.emptyState.classList.add('hidden');
        if (this.resultsContainer) this.resultsContainer.innerHTML = '';
        
        const totalFiles = this.files.length;
        let successfulCount = 0;
        const progressTrackers = {};
        
        try {
            // Create result cards with progress bars for all files first
            this.files.forEach((file, index) => {
                const resultId = `result-${index}`;
                this.createResultCardWithProgress(resultId, file.name);
                progressTrackers[resultId] = {
                    element: null,
                    progressBar: null,
                    progressStatus: null,
                    progressPercentage: null,
                    currentProgress: 0
                };
            });
            
            // Wait a bit for DOM to update
            await new Promise(resolve => setTimeout(resolve, 100));
            
            // Get references to all elements
            this.files.forEach((file, index) => {
                const resultId = `result-${index}`;
                const tracker = progressTrackers[resultId];
                if (tracker) {
                    tracker.element = document.getElementById(resultId);
                    tracker.progressBar = document.getElementById(`${resultId}-progress`);
                    tracker.progressStatus = document.getElementById(`${resultId}-status`);
                    tracker.progressPercentage = document.getElementById(`${resultId}-percentage`);
                }
            });
            
            // Start progress animations for all files
            const startTime = Date.now();
            const animationDuration = 15000; // 15 seconds for parallel processing
            
            // Start smooth progress animations for all files simultaneously
            const progressPromises = Object.keys(progressTrackers).map(resultId => {
                const tracker = progressTrackers[resultId];
                if (tracker && tracker.element) {
                    return this.animateProgressSmoothly(tracker, 0, 85, animationDuration);
                }
                return Promise.resolve();
            });
            
            // Send all files in parallel (backend will process them in parallel)
            const formData = new FormData();
            this.files.forEach(file => {
                formData.append('files', file);
            });
            
            try {
                // Send all files at once for parallel processing
                const response = await fetch('/upload', {
                    method: 'POST',
                    body: formData
                });
                
                const data = await response.json();
                
                // Wait for progress animations to reach 85%
                await Promise.all(progressPromises);
                
                // Calculate remaining time and complete all to 100%
                const elapsed = Date.now() - startTime;
                const remainingTime = Math.max(500, Math.min(2000, animationDuration - elapsed));
                
                // Complete all progress bars to 100% smoothly
                const completionPromises = Object.keys(progressTrackers).map(resultId => {
                    const tracker = progressTrackers[resultId];
                    if (tracker && tracker.element) {
                        const currentProgress = tracker.currentProgress || 85;
                        return this.animateProgressSmoothly(tracker, currentProgress, 100, remainingTime);
                    }
                    return Promise.resolve();
                });
                await Promise.all(completionPromises);
                
                if (response.ok && data.success && data.results && data.results.length > 0) {
                    // Map results to their respective trackers by filename
                    const resultsByFilename = {};
                    data.results.forEach(result => {
                        resultsByFilename[result.filename] = result;
                    });
                    
                    // Store all results for search functionality
                    this.allResults = data.results.map(r => ({ ...r }));
                    
                    // Update each result card with its corresponding result
                    this.files.forEach((file, index) => {
                        const resultId = `result-${index}`;
                        const tracker = progressTrackers[resultId];
                        const result = resultsByFilename[file.name];
                        
                        if (tracker && tracker.element) {
                            if (result) {
                                if (result.success) successfulCount++;
                                this.completeResultCard(tracker, result);
                            } else {
                                // File not in results (shouldn't happen, but handle gracefully)
                                const errorResult = {
                                    filename: file.name,
                                    success: false,
                                    error: 'Result not found in response',
                                    summary: null
                                };
                                this.completeResultCard(tracker, errorResult);
                            }
                        }
                    });
                } else {
                    // Store error results for search
                    const errorResults = this.files.map(file => ({
                        filename: file.name,
                        success: false,
                        error: data.error || 'Failed to process',
                        summary: null
                    }));
                    this.allResults = errorResults;
                    
                    // Error processing - mark all as failed
                    this.files.forEach((file, index) => {
                        const resultId = `result-${index}`;
                        const tracker = progressTrackers[resultId];
                        if (tracker && tracker.element) {
                            const errorResult = errorResults[index];
                            this.completeResultCard(tracker, errorResult);
                        }
                    });
                }
            } catch (error) {
                // Complete all progress bars even on error
                const completionPromises = Object.keys(progressTrackers).map(resultId => {
                    const tracker = progressTrackers[resultId];
                    if (tracker && tracker.element) {
                        const currentProgress = tracker.currentProgress || 85;
                        return this.animateProgressSmoothly(tracker, currentProgress, 100, 500);
                    }
                    return Promise.resolve();
                });
                await Promise.all(completionPromises);
                
                // Store error results for search
                const errorResults = this.files.map(file => ({
                    filename: file.name,
                    success: false,
                    error: error.message || 'Network error',
                    summary: null
                }));
                this.allResults = errorResults;
                
                // Mark all as failed
                this.files.forEach((file, index) => {
                    const resultId = `result-${index}`;
                    const tracker = progressTrackers[resultId];
                    if (tracker && tracker.element) {
                        const errorResult = errorResults[index];
                        this.completeResultCard(tracker, errorResult);
                    }
                });
            }
            
            // Update stats
            this.updateResultsStats(successfulCount, totalFiles);
            
            this.showToast(`Processed ${successfulCount}/${totalFiles} resumes`, 'success');
        } catch (error) {
            this.showToast(`Error: ${error.message}`, 'error');
        } finally {
            this.processBtn.disabled = false;
            if (this.btnText) this.btnText.style.display = 'inline';
            if (this.btnLoader) this.btnLoader.style.display = 'none';
        }
    }

    createResultCardWithProgress(resultId, filename) {
        if (!this.resultsContainer) return;
        
        const resultHTML = `
            <div class="result-item processing" id="${resultId}">
                <div class="result-header">
                    <div class="result-filename">${this.escapeHtml(filename)}</div>
                    <span class="result-status" style="display: none;">Processing</span>
                </div>
                <div class="result-progress-container">
                    <div class="result-progress-bar" id="${resultId}-progress"></div>
                </div>
                <div class="result-progress-info">
                    <span class="result-progress-status" id="${resultId}-status">Initializing...</span>
                    <span class="result-progress-percentage" id="${resultId}-percentage">0%</span>
                </div>
            </div>
        `;
        
        this.resultsContainer.insertAdjacentHTML('beforeend', resultHTML);
    }

    animateProgressSmoothly(tracker, startProgress, endProgress, duration) {
        if (!tracker || !tracker.progressBar) return Promise.resolve();
        
        return new Promise((resolve) => {
            const startTime = Date.now();
            const startValue = startProgress;
            const endValue = endProgress;
            
            const updateProgress = () => {
                const elapsed = Date.now() - startTime;
                const progress = Math.min(elapsed / duration, 1);
                
                // Use easing function for smooth animation
                const easedProgress = this.easeInOutCubic(progress);
                const currentValue = startValue + (endValue - startValue) * easedProgress;
                
                if (tracker.progressBar) {
                    tracker.progressBar.style.width = currentValue + '%';
                }
                if (tracker.progressPercentage) {
                    tracker.progressPercentage.textContent = Math.floor(currentValue) + '%';
                }
                if (tracker.progressStatus) {
                    if (currentValue < 25) {
                        tracker.progressStatus.textContent = 'Extracting text...';
                    } else if (currentValue < 50) {
                        tracker.progressStatus.textContent = 'Parsing content...';
                    } else if (currentValue < 75) {
                        tracker.progressStatus.textContent = 'Analyzing with AI...';
                    } else if (currentValue < 95) {
                        tracker.progressStatus.textContent = 'Generating summary...';
                    } else {
                        tracker.progressStatus.textContent = 'Finalizing...';
                    }
                }
                
                tracker.currentProgress = currentValue;
                
                if (progress < 1) {
                    requestAnimationFrame(updateProgress);
                } else {
                    resolve();
                }
            };
            
            updateProgress();
        });
    }

    easeInOutCubic(t) {
        return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    }

    completeResultCard(tracker, result) {
        if (!tracker || !tracker.element) return;
        
        // Ensure progress reaches 100%
        if (tracker.progressBar) {
            tracker.progressBar.style.width = '100%';
        }
        if (tracker.progressPercentage) {
            tracker.progressPercentage.textContent = '100%';
        }
        
        // Remove processing class and progress bar
        tracker.element.classList.remove('processing');
        
        // Update with final result
        let resultHTML = `
            <div class="result-header">
                <div class="result-filename">${this.escapeHtml(result.filename)}</div>
                <div class="result-header-actions">
                    <button class="collapse-toggle" aria-label="Toggle details">
                        <svg class="collapse-icon" width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M4 6L8 10L12 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                    </button>
                    <span class="result-status ${result.success ? 'success' : 'error'}">
                        ${result.success ? 'Success' : 'Error'}
                    </span>
                </div>
            </div>
        `;
        
        if (result.success) {
            if (result.structured_data) {
                // Display structured data
                const data = result.structured_data;
                resultHTML += `
                    <div class="result-content">
                    <div class="result-structured">
                        <div class="result-quick-info">
                            ${data.profile ? `<div class="info-item">
                                <span class="info-label">Profile:</span>
                                <span class="info-value">${this.escapeHtml(data.profile)}</span>
                            </div>` : ''}
                            ${data.years_experience ? `<div class="info-item">
                                <span class="info-label">Experience:</span>
                                <span class="info-value">${this.escapeHtml(data.years_experience)}</span>
                            </div>` : ''}
                            ${data.education ? `<div class="info-item">
                                <span class="info-label">Education:</span>
                                <span class="info-value">${this.escapeHtml(data.education)}</span>
                            </div>` : ''}
                        </div>
                        
                        ${data.key_experience && data.key_experience.length > 0 ? `
                            <div class="result-section">
                                <h4 class="section-title">Key Experience</h4>
                                <ul class="info-list">
                                    ${data.key_experience.slice(0, 3).map(exp => `<li>${this.escapeHtml(exp)}</li>`).join('')}
                                </ul>
                            </div>
                        ` : ''}
                        
                        ${(data.skills && data.skills.length > 0) || (data.technologies && data.technologies.length > 0) ? `
                            <div class="result-section">
                                <h4 class="section-title">Skills & Technologies</h4>
                                <div class="skills-tags">
                                    ${data.skills ? data.skills.map(skill => `<span class="skill-tag">${this.escapeHtml(skill)}</span>`).join('') : ''}
                                    ${data.technologies ? data.technologies.map(tech => `<span class="tech-tag">${this.escapeHtml(tech)}</span>`).join('') : ''}
                                </div>
                            </div>
                        ` : ''}
                        
                        ${data.summary ? `
                            <div class="result-section">
                                <h4 class="section-title">Summary</h4>
                                <p class="result-summary-text">${this.escapeHtml(data.summary)}</p>
                            </div>
                        ` : ''}
                    </div>
                    </div>
                `;
            } else {
                // Fallback to simple summary
                resultHTML += `<div class="result-content"><div class="result-summary">${this.escapeHtml(result.summary)}</div></div>`;
            }
        } else {
            resultHTML += `<div class="result-content"><div class="result-error"><strong>Error:</strong> ${this.escapeHtml(result.error)}</div></div>`;
        }
        
        tracker.element.innerHTML = resultHTML;
        
        // Add collapse/expand functionality
        const resultHeader = tracker.element.querySelector('.result-header');
        const collapseToggle = tracker.element.querySelector('.collapse-toggle');
        const resultContent = tracker.element.querySelector('.result-content');
        
        const toggleCollapse = (e) => {
            // Prevent double-triggering if clicking the button
            if (e && e.target.closest('.collapse-toggle')) {
                e.stopPropagation();
            }
            tracker.element.classList.toggle('collapsed');
            const isCollapsed = tracker.element.classList.contains('collapsed');
            if (collapseToggle) {
                collapseToggle.setAttribute('aria-expanded', !isCollapsed);
            }
        };
        
        if (resultHeader && resultContent) {
            resultHeader.addEventListener('click', toggleCollapse);
            if (collapseToggle) {
                collapseToggle.addEventListener('click', toggleCollapse);
            }
        }
        
        // Check if there's an active search query and re-apply search after a short delay
        // This ensures all results are stored before filtering
        if (this.summarySearchInput && this.summarySearchInput.value.trim()) {
            setTimeout(() => {
                this.handleSearch({ target: this.summarySearchInput });
            }, 100);
        } else {
            // Scroll to this result
            setTimeout(() => {
                tracker.element.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }, 100);
        }
    }


    updateResultsStats(successful, total) {
        const failed = total - successful;
        if (this.resultsStats) {
            this.resultsStats.innerHTML = `
                <span class="stat-badge info">${total}</span>
                <span class="stat-badge success">${successful}</span>
                ${failed > 0 ? `<span class="stat-badge error">${failed}</span>` : ''}
            `;
        }
    }

    displayResults(data) {
        this.resultsSection.style.display = 'flex';
        if (this.emptyState) this.emptyState.classList.add('hidden');
        
        const successful = data.successful || 0;
        const total = data.total_processed || 0;
        const failed = total - successful;
        
        this.resultsStats.innerHTML = `
            <span class="stat-badge info">${total}</span>
            <span class="stat-badge success">${successful}</span>
            ${failed > 0 ? `<span class="stat-badge error">${failed}</span>` : ''}
        `;
        
        this.resultsContainer.innerHTML = data.results.map(result => `
            <div class="result-item ${result.success ? '' : 'error'}">
                <div class="result-header">
                    <div class="result-filename">${this.escapeHtml(result.filename)}</div>
                    <span class="result-status ${result.success ? 'success' : 'error'}">
                        ${result.success ? 'Success' : 'Error'}
                    </span>
                </div>
                ${result.success ? `
                    <div class="result-summary">${this.escapeHtml(result.summary)}</div>
                ` : `
                    <div class="result-error"><strong>Error:</strong> ${this.escapeHtml(result.error)}</div>
                `}
            </div>
        `).join('');
    }

    clearFiles() {
        if (confirm('Clear all files?')) {
            this.files = [];
            this.fileInput.value = '';
            this.updateFileList();
            this.updateUI();
            this.resultsSection.style.display = 'none';
            if (this.emptyState) this.emptyState.classList.remove('hidden');
            this.showToast('Files cleared', 'success');
        }
    }

    showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-message">${this.escapeHtml(message)}</div>
            <button class="toast-close" onclick="this.parentElement.remove()">×</button>
        `;
        
        document.getElementById('toastContainer').appendChild(toast);
        setTimeout(() => toast.remove(), 5000);
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    // Extract person name from filename or profile
    extractPersonName(result) {
        // Extract from filename (e.g., "Mahesh_Vaka.pptx" -> "mahesh vaka")
        const filename = result.filename || '';
        // Remove extension
        let nameWithoutExt = filename.replace(/\.[^/.]+$/, '');
        // Remove common suffixes like "_Copy", "- Copy", "_-_Copy", etc.
        nameWithoutExt = nameWithoutExt.replace(/[\s_-]*(copy|copy_\d+|_\d+|_-_copy)$/i, '').trim();
        // Remove trailing underscores and hyphens
        nameWithoutExt = nameWithoutExt.replace(/[_\s-]+$/, '').trim();
        
        // Split by underscore, hyphen, or space
        const parts = nameWithoutExt.split(/[_\s-]+/).filter(p => p.length > 0 && !p.match(/^\d+$/));
        
        // If we have 2-4 parts, likely a name (first name + last name + middle name)
        if (parts.length >= 2 && parts.length <= 4) {
            // Take first 2 parts as name (first + last)
            const name = parts.slice(0, 2).join(' ').toLowerCase();
            // Normalize: remove extra spaces
            return name.replace(/\s+/g, ' ').trim();
        }
        
        // If only one part, check if it looks like a name (has letters)
        if (parts.length === 1 && parts[0].match(/^[a-zA-Z]+$/)) {
            return parts[0].toLowerCase();
        }
        
        // Fallback: try to extract from profile if it contains a name pattern
        if (result.structured_data?.profile) {
            const profile = result.structured_data.profile;
            // Look for name patterns like "John Doe - Title" or "Title - John Doe"
            const namePattern = /([A-Z][a-z]+\s+[A-Z][a-z]+)/;
            const match = profile.match(namePattern);
            if (match) {
                return match[1].toLowerCase();
            }
        }
        
        // Last resort: use cleaned filename
        return nameWithoutExt.toLowerCase().replace(/[_\s-]+/g, ' ').trim();
    }
    
    // Deduplicate results by person name, keeping best match
    deduplicateResultsByPerson(results) {
        const personMap = new Map();
        
        results.forEach(result => {
            const personName = this.extractPersonName(result);
            const similarity = result.similarity || 0;
            
            // Check if we already have this person
            if (personMap.has(personName)) {
                const existing = personMap.get(personName);
                // Keep the one with higher similarity score
                if (similarity > existing.similarity) {
                    personMap.set(personName, result);
                }
            } else {
                personMap.set(personName, result);
            }
        });
        
        // Convert back to array and sort by similarity (descending)
        return Array.from(personMap.values()).sort((a, b) => {
            return (b.similarity || 0) - (a.similarity || 0);
        });
    }
    
    // Extract keywords from query for intelligent highlighting
    extractKeywordsForHighlighting(originalQuery, rewrittenQuery) {
        const keywords = new Set();
        
        // Common abbreviation mappings (expanded forms)
        const abbreviationMap = {
            'py': ['python', 'py', 'pythonscript'],
            'dev': ['developer', 'development', 'dev', 'developing', 'developed'],
            'js': ['javascript', 'js', 'jsx'],
            'ts': ['typescript', 'ts', 'tsx'],
            'ml': ['machine learning', 'ml', 'ai', 'artificial intelligence'],
            'ds': ['data science', 'data scientist', 'ds', 'data analysis'],
            'aws': ['amazon web services', 'aws', 'amazon'],
            'azure': ['microsoft azure', 'azure', 'ms azure'],
            'gcp': ['google cloud', 'gcp', 'google cloud platform'],
            'react': ['react', 'reactjs', 'react.js'],
            'node': ['nodejs', 'node.js', 'node'],
            'sql': ['sql', 'database', 'mysql', 'postgresql'],
            'api': ['api', 'rest', 'graphql', 'restful'],
            'ui': ['ui', 'user interface', 'ux', 'interface'],
            'ux': ['ux', 'user experience', 'ui', 'usability'],
            'eng': ['engineer', 'engineering', 'eng'],
            'mgr': ['manager', 'management', 'mgr'],
            'sr': ['senior', 'sr'],
            'jr': ['junior', 'jr'],
            'exp': ['experience', 'experienced', 'exp']
        };
        
        // Combine both queries
        const combinedQuery = `${originalQuery} ${rewrittenQuery}`.toLowerCase();
        
        // Split into words (keep words with 2+ characters)
        const words = combinedQuery.split(/\s+/).filter(w => w.length > 1);
        
        words.forEach(word => {
            // Clean word (remove punctuation)
            const cleanWord = word.replace(/[^\w]/g, '');
            if (cleanWord.length < 2) return;
            
            // Add the word itself
            keywords.add(cleanWord);
            
            // Check for abbreviations
            if (abbreviationMap[cleanWord]) {
                abbreviationMap[cleanWord].forEach(expanded => {
                    keywords.add(expanded);
                    // Also add capitalized version
                    keywords.add(expanded.charAt(0).toUpperCase() + expanded.slice(1));
                });
            }
            
            // Add common variations
            if (cleanWord.endsWith('s') && cleanWord.length > 3) {
                keywords.add(cleanWord.slice(0, -1)); // Remove plural
            }
            if (cleanWord.length > 3 && !cleanWord.endsWith('s')) {
                keywords.add(cleanWord + 's'); // Add plural
            }
            
            // Add capitalized version
            keywords.add(cleanWord.charAt(0).toUpperCase() + cleanWord.slice(1));
        });
        
        // Also add full phrases (2-3 word combinations)
        const phrases = [];
        for (let i = 0; i < words.length - 1; i++) {
            const phrase = `${words[i]} ${words[i + 1]}`;
            phrases.push(phrase);
            keywords.add(phrase);
            // Capitalized phrase
            keywords.add(phrase.split(' ').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' '));
        }
        
        // Add 3-word phrases
        for (let i = 0; i < words.length - 2; i++) {
            const phrase = `${words[i]} ${words[i + 1]} ${words[i + 2]}`;
            keywords.add(phrase);
        }
        
        return Array.from(keywords).filter(k => k.length > 1);
    }
    
    // Highlight keywords in text (fuzzy matching)
    highlightKeywords(text, keywords) {
        if (!text || !keywords || keywords.length === 0) return text;
        
        // Sort keywords by length (longest first) to avoid partial matches
        const sortedKeywords = [...keywords].sort((a, b) => b.length - a.length);
        
        let highlightedText = text;
        const textLower = text.toLowerCase();
        
        // Track already highlighted positions to avoid double highlighting
        const highlightedRanges = [];
        
        sortedKeywords.forEach(keyword => {
            const keywordLower = keyword.toLowerCase();
            
            // Skip if keyword is too short
            if (keywordLower.length < 2) return;
            
            // Create regex pattern for fuzzy matching
            let pattern;
            
            // For short abbreviations like "py", match words starting with it
            if (keywordLower.length <= 3) {
                // Match word boundaries - allows "py" to match "python", "py", etc.
                pattern = new RegExp(`\\b${keywordLower.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}[a-z]*\\b`, 'gi');
            } else {
                // For longer keywords, match exact with word boundaries
                pattern = new RegExp(`\\b${keywordLower.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'gi');
            }
            
            // Find all matches
            let match;
            const matches = [];
            pattern.lastIndex = 0; // Reset regex
            
            while ((match = pattern.exec(textLower)) !== null) {
                const start = match.index;
                const end = match.index + match[0].length;
                
                // Check if this range overlaps with already highlighted text
                const overlaps = highlightedRanges.some(range => 
                    (start >= range.start && start < range.end) ||
                    (end > range.start && end <= range.end) ||
                    (start <= range.start && end >= range.end)
                );
                
                if (!overlaps) {
                    matches.push({ start, end });
                    highlightedRanges.push({ start, end });
                }
            }
            
            // Replace matches (in reverse order to maintain indices)
            matches.reverse().forEach(m => {
                const before = highlightedText.substring(0, m.start);
                const matchText = highlightedText.substring(m.start, m.end);
                const after = highlightedText.substring(m.end);
                highlightedText = before + `<mark class="chatbot-highlight">${matchText}</mark>` + after;
            });
        });
        
        return highlightedText;
    }
    
    // Improved fuzzy search with better scoring and ranking
    fuzzyMatch(query, text) {
        if (!query || !text) return { match: false, score: 0 };
        
        const queryLower = query.toLowerCase().trim();
        const textLower = text.toLowerCase();
        const queryWords = queryLower.split(/\s+/).filter(w => w.length > 0);
        const textWords = textLower.split(/\s+/);
        
        // Calculate Levenshtein-like similarity score
        const calculateSimilarity = (str1, str2) => {
            if (str1 === str2) return 1.0;
            if (str1.length === 0 || str2.length === 0) return 0;
            
            // Simple Levenshtein distance calculation
            const matrix = [];
            for (let i = 0; i <= str2.length; i++) {
                matrix[i] = [i];
            }
            for (let j = 0; j <= str1.length; j++) {
                matrix[0][j] = j;
            }
            
            for (let i = 1; i <= str2.length; i++) {
                for (let j = 1; j <= str1.length; j++) {
                    if (str2.charAt(i - 1) === str1.charAt(j - 1)) {
                        matrix[i][j] = matrix[i - 1][j - 1];
                    } else {
                        matrix[i][j] = Math.min(
                            matrix[i - 1][j - 1] + 1,
                            matrix[i][j - 1] + 1,
                            matrix[i - 1][j] + 1
                        );
                    }
                }
            }
            
            const distance = matrix[str2.length][str1.length];
            const maxLen = Math.max(str1.length, str2.length);
            return 1 - (distance / maxLen);
        };
        
        let totalScore = 0;
        let matchFound = false;
        
        // 1. Exact phrase match (highest priority)
        if (textLower.includes(queryLower)) {
            const index = textLower.indexOf(queryLower);
            const positionBonus = Math.max(0, 50 - (index / textLower.length) * 50);
            const fieldLengthNorm = Math.min(1, 100 / textLower.length); // Shorter fields get higher score
            totalScore = 100 + positionBonus + (fieldLengthNorm * 20);
            matchFound = true;
        }
        // 2. All query words found (multi-word query)
        else if (queryWords.length > 1) {
            let allWordsFound = true;
            let wordMatchScore = 0;
            let earliestMatch = textLower.length;
            
            for (const qWord of queryWords) {
                let bestWordScore = 0;
                let wordFound = false;
                
                // Check exact word match
                for (const tWord of textWords) {
                    if (tWord === qWord) {
                        bestWordScore = 100;
                        wordFound = true;
                        const wordIndex = textLower.indexOf(tWord);
                        if (wordIndex < earliestMatch) earliestMatch = wordIndex;
                        break;
                    }
                    // Check if word starts with query word
                    else if (tWord.startsWith(qWord)) {
                        const similarity = calculateSimilarity(qWord, tWord);
                        if (similarity > bestWordScore) {
                            bestWordScore = similarity * 80;
                            wordFound = true;
                            const wordIndex = textLower.indexOf(tWord);
                            if (wordIndex < earliestMatch) earliestMatch = wordIndex;
                        }
                    }
                    // Check if word contains query word
                    else if (tWord.includes(qWord)) {
                        const similarity = calculateSimilarity(qWord, tWord);
                        if (similarity > bestWordScore) {
                            bestWordScore = similarity * 60;
                            wordFound = true;
                        }
                    }
                }
                
                // Check fuzzy character matching within words
                if (!wordFound) {
                    for (const tWord of textWords) {
                        const similarity = calculateSimilarity(qWord, tWord);
                        if (similarity > 0.5) {
                            bestWordScore = similarity * 40;
                            wordFound = true;
                        }
                    }
                }
                
                if (!wordFound) {
                    allWordsFound = false;
                    break;
                }
                
                wordMatchScore += bestWordScore;
            }
            
            if (allWordsFound) {
                const avgWordScore = wordMatchScore / queryWords.length;
                const positionBonus = Math.max(0, 30 - (earliestMatch / textLower.length) * 30);
                const fieldLengthNorm = Math.min(1, 100 / textLower.length);
                totalScore = avgWordScore + positionBonus + (fieldLengthNorm * 15);
                matchFound = true;
            }
        }
        // 3. Single word query - check various match types
        else {
            const qWord = queryWords[0];
            let bestScore = 0;
            let earliestMatch = textLower.length;
            
            // Exact word match
            for (const tWord of textWords) {
                if (tWord === qWord) {
                    const wordIndex = textLower.indexOf(tWord);
                    if (wordIndex < earliestMatch) earliestMatch = wordIndex;
                    bestScore = 100;
                    matchFound = true;
                    break;
                }
            }
            
            // Word starts with query
            if (bestScore < 90) {
                for (const tWord of textWords) {
                    if (tWord.startsWith(qWord)) {
                        const similarity = calculateSimilarity(qWord, tWord);
                        const wordIndex = textLower.indexOf(tWord);
                        if (wordIndex < earliestMatch) earliestMatch = wordIndex;
                        bestScore = Math.max(bestScore, similarity * 90);
                        matchFound = true;
                    }
                }
            }
            
            // Word contains query
            if (bestScore < 70) {
                for (const tWord of textWords) {
                    if (tWord.includes(qWord)) {
                        const similarity = calculateSimilarity(qWord, tWord);
                        bestScore = Math.max(bestScore, similarity * 70);
                        matchFound = true;
                    }
                }
            }
            
            // Fuzzy character matching (subsequence)
            if (bestScore < 50) {
                let queryIndex = 0;
                let matchCount = 0;
                let firstMatchIndex = -1;
                
                for (let i = 0; i < textLower.length && queryIndex < qWord.length; i++) {
                    if (textLower[i] === qWord[queryIndex]) {
                        if (firstMatchIndex === -1) firstMatchIndex = i;
                        matchCount++;
                        queryIndex++;
                    }
                }
                
                if (queryIndex === qWord.length) {
                    const completeness = matchCount / qWord.length;
                    const positionPenalty = Math.min(30, firstMatchIndex / textLower.length * 30);
                    bestScore = completeness * 50 - positionPenalty;
                    matchFound = true;
                }
            }
            
            // Levenshtein similarity for close matches
            if (bestScore < 30) {
                for (const tWord of textWords) {
                    const similarity = calculateSimilarity(qWord, tWord);
                    if (similarity > 0.6) {
                        bestScore = Math.max(bestScore, similarity * 30);
                        matchFound = true;
                    }
                }
            }
            
            if (matchFound) {
                const positionBonus = Math.max(0, 20 - (earliestMatch / textLower.length) * 20);
                const fieldLengthNorm = Math.min(1, 100 / textLower.length);
                totalScore = bestScore + positionBonus + (fieldLengthNorm * 10);
            }
        }
        
        return { match: matchFound, score: Math.max(0, Math.min(100, totalScore)) };
    }
    
    // Search through summaries
    handleSearch(e) {
        const query = e.target.value.trim();
        
        // Show/hide clear button
        if (this.searchClearBtn) {
            this.searchClearBtn.style.display = query ? 'flex' : 'none';
        }
        
        if (!query) {
            // Show all results
            this.displayFilteredResults(this.allResults);
            return;
        }
        
        // Filter results based on fuzzy search with weighted scoring
        const filteredResults = this.allResults.map(result => {
            const scores = [];
            let searchText = '';
            
            // Field weights (higher = more important)
            const weights = {
                profile: 1.5,      // Profile matches are most important
                skills: 1.3,       // Skills are very important
                technologies: 1.3, // Technologies are very important
                experience: 1.2,   // Experience is important
                education: 1.1,    // Education is somewhat important
                summary: 1.0,      // Summary is baseline
                filename: 0.8      // Filename is less important
            };
            
            // Search in structured data (weighted)
            if (result.structured_data) {
                const data = result.structured_data;
                
                // Profile (highest weight)
                if (data.profile) {
                    const match = this.fuzzyMatch(query, data.profile);
                    if (match.match) {
                        scores.push({ score: match.score * weights.profile, field: 'profile', text: data.profile });
                    }
                }
                
                // Skills (high weight)
                if (data.skills && Array.isArray(data.skills)) {
                    const skillsText = data.skills.join(' ');
                    const match = this.fuzzyMatch(query, skillsText);
                    if (match.match) {
                        scores.push({ score: match.score * weights.skills, field: 'skills', text: skillsText });
                    }
                    // Also check individual skills for better matching
                    data.skills.forEach(skill => {
                        const skillMatch = this.fuzzyMatch(query, skill);
                        if (skillMatch.match) {
                            scores.push({ score: skillMatch.score * weights.skills * 1.2, field: 'skill', text: skill });
                        }
                    });
                }
                
                // Technologies (high weight)
                if (data.technologies && Array.isArray(data.technologies)) {
                    const techText = data.technologies.join(' ');
                    const match = this.fuzzyMatch(query, techText);
                    if (match.match) {
                        scores.push({ score: match.score * weights.technologies, field: 'technologies', text: techText });
                    }
                    // Also check individual technologies
                    data.technologies.forEach(tech => {
                        const techMatch = this.fuzzyMatch(query, tech);
                        if (techMatch.match) {
                            scores.push({ score: techMatch.score * weights.technologies * 1.2, field: 'technology', text: tech });
                        }
                    });
                }
                
                // Key experience
                if (data.key_experience && Array.isArray(data.key_experience)) {
                    const expText = data.key_experience.join(' ');
                    const match = this.fuzzyMatch(query, expText);
                    if (match.match) {
                        scores.push({ score: match.score * weights.experience, field: 'experience', text: expText });
                    }
                }
                
                // Education
                if (data.education) {
                    const match = this.fuzzyMatch(query, data.education);
                    if (match.match) {
                        scores.push({ score: match.score * weights.education, field: 'education', text: data.education });
                    }
                }
            }
            
            // Summary (baseline weight)
            if (result.summary) {
                const summaryMatch = this.fuzzyMatch(query, result.summary);
                if (summaryMatch.match) {
                    scores.push({ score: summaryMatch.score * weights.summary, field: 'summary', text: result.summary });
                }
            }
            
            // Filename (lower weight)
            const filenameMatch = this.fuzzyMatch(query, result.filename);
            if (filenameMatch.match) {
                scores.push({ score: filenameMatch.score * weights.filename, field: 'filename', text: result.filename });
            }
            
            if (scores.length === 0) {
                return null; // No matches
            }
            
            // Calculate final score: combine top matches with diminishing returns
            scores.sort((a, b) => b.score - a.score);
            
            // Use weighted combination: top match gets full weight, others get diminishing weight
            let finalScore = scores[0].score; // Best match
            if (scores.length > 1) {
                finalScore += scores[1].score * 0.3; // Second best gets 30%
            }
            if (scores.length > 2) {
                finalScore += scores[2].score * 0.1; // Third best gets 10%
            }
            
            // Bonus for multiple field matches
            const uniqueFields = new Set(scores.map(s => s.field));
            if (uniqueFields.size > 1) {
                finalScore *= 1.1; // 10% bonus for matches in multiple fields
            }
            
            return {
                ...result,
                searchScore: finalScore,
                searchText: scores[0].text || searchText,
                matchFields: Array.from(uniqueFields)
            };
        }).filter(result => result !== null && result.searchScore > 0)
          .sort((a, b) => {
              // Primary sort: by score (descending)
              if (Math.abs(b.searchScore - a.searchScore) > 0.1) {
                  return b.searchScore - a.searchScore;
              }
              // Secondary sort: by number of matching fields (more fields = better)
              const aFields = a.matchFields?.length || 0;
              const bFields = b.matchFields?.length || 0;
              if (bFields !== aFields) {
                  return bFields - aFields;
              }
              // Tertiary sort: by filename (alphabetical)
              return a.filename.localeCompare(b.filename);
          });
        
        this.displayFilteredResults(filteredResults, query);
    }
    
    // Display filtered results
    displayFilteredResults(results, query = '') {
        if (!this.resultsContainer) return;
        
        if (results.length === 0) {
            this.resultsContainer.innerHTML = `
                <div class="empty-search-state">
                    <div class="empty-icon">🔍</div>
                    <h3>No matches found</h3>
                    <p>Try different keywords or clear the search</p>
                </div>
            `;
            return;
        }
        
        // Re-render results with highlighting
        this.resultsContainer.innerHTML = results.map(result => {
            return this.renderResultItem(result, query);
        }).join('');
        
        // Re-attach collapse handlers
        this.attachCollapseHandlers();
    }
    
    // Render a single result item with search highlighting
    renderResultItem(result, query = '') {
        const highlightText = (text, query) => {
            if (!text || !query) return this.escapeHtml(text || '');
            
            const textEscaped = this.escapeHtml(text);
            const queryEscaped = this.escapeHtml(query);
            const regex = new RegExp(`(${queryEscaped.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
            return textEscaped.replace(regex, '<mark class="search-highlight">$1</mark>');
        };
        
        let resultHTML = `
            <div class="result-item ${result.success ? '' : 'error'}">
                <div class="result-header">
                    <div class="result-filename">${highlightText(result.filename, query)}</div>
                    <div class="result-header-actions">
                        <button class="collapse-toggle" aria-label="Toggle details">
                            <svg class="collapse-icon" width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
                                <path d="M4 6L8 10L12 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                            </svg>
                        </button>
                        <span class="result-status ${result.success ? 'success' : 'error'}">
                            ${result.success ? 'Success' : 'Error'}
                        </span>
                    </div>
                </div>
        `;
        
        if (result.success) {
            if (result.structured_data) {
                const data = result.structured_data;
                resultHTML += `
                    <div class="result-content">
                    <div class="result-structured">
                        <div class="result-quick-info">
                            ${data.profile ? `<div class="info-item">
                                <span class="info-label">Profile:</span>
                                <span class="info-value">${highlightText(data.profile, query)}</span>
                            </div>` : ''}
                            ${data.years_experience ? `<div class="info-item">
                                <span class="info-label">Experience:</span>
                                <span class="info-value">${highlightText(data.years_experience, query)}</span>
                            </div>` : ''}
                            ${data.education ? `<div class="info-item">
                                <span class="info-label">Education:</span>
                                <span class="info-value">${highlightText(data.education, query)}</span>
                            </div>` : ''}
                        </div>
                        
                        ${data.key_experience && data.key_experience.length > 0 ? `
                            <div class="result-section">
                                <h4 class="section-title">Key Experience</h4>
                                <ul class="info-list">
                                    ${data.key_experience.slice(0, 3).map(exp => `<li>${highlightText(exp, query)}</li>`).join('')}
                                </ul>
                            </div>
                        ` : ''}
                        
                        ${(data.skills && data.skills.length > 0) || (data.technologies && data.technologies.length > 0) ? `
                            <div class="result-section">
                                <h4 class="section-title">Skills & Technologies</h4>
                                <div class="skills-tags">
                                    ${data.skills ? data.skills.map(skill => `<span class="skill-tag">${highlightText(skill, query)}</span>`).join('') : ''}
                                    ${data.technologies ? data.technologies.map(tech => `<span class="tech-tag">${highlightText(tech, query)}</span>`).join('') : ''}
                                </div>
                            </div>
                        ` : ''}
                        
                        ${data.summary ? `
                            <div class="result-section">
                                <h4 class="section-title">Summary</h4>
                                <p class="result-summary-text">${highlightText(data.summary, query)}</p>
                            </div>
                        ` : ''}
                    </div>
                    </div>
                `;
            } else {
                resultHTML += `<div class="result-content"><div class="result-summary">${highlightText(result.summary, query)}</div></div>`;
            }
        } else {
            resultHTML += `<div class="result-content"><div class="result-error"><strong>Error:</strong> ${this.escapeHtml(result.error)}</div></div>`;
        }
        
        resultHTML += `</div>`;
        return resultHTML;
    }
    
    // Attach collapse handlers to result items
    attachCollapseHandlers() {
        const resultItems = this.resultsContainer.querySelectorAll('.result-item');
        resultItems.forEach(item => {
            const resultHeader = item.querySelector('.result-header');
            const collapseToggle = item.querySelector('.collapse-toggle');
            const resultContent = item.querySelector('.result-content');
            
            if (!resultHeader || !resultContent) return;
            
            const toggleCollapse = (e) => {
                if (e && e.target.closest('.collapse-toggle')) {
                    e.stopPropagation();
                }
                item.classList.toggle('collapsed');
                const isCollapsed = item.classList.contains('collapsed');
                if (collapseToggle) {
                    collapseToggle.setAttribute('aria-expanded', !isCollapsed);
                }
            };
            
            // Remove existing listeners by cloning
            const newHeader = resultHeader.cloneNode(true);
            resultHeader.parentNode.replaceChild(newHeader, resultHeader);
            const newToggle = newHeader.querySelector('.collapse-toggle');
            
            newHeader.addEventListener('click', toggleCollapse);
            if (newToggle) {
                newToggle.addEventListener('click', toggleCollapse);
            }
        });
    }
    
    clearSearch() {
        if (this.summarySearchInput) {
            this.summarySearchInput.value = '';
        }
        if (this.searchClearBtn) {
            this.searchClearBtn.style.display = 'none';
        }
        this.displayFilteredResults(this.allResults);
    }

    initChatbot() {
        this.chatbotContainer = document.getElementById('chatbotContainer');
        this.chatbotNavBtn = document.getElementById('chatbotNavBtn');
        this.chatbotClose = document.getElementById('chatbotClose');
        this.chatbotInput = document.getElementById('chatbotInput');
        this.chatbotSend = document.getElementById('chatbotSend');
        this.chatbotMessages = document.getElementById('chatbotMessages');
        
        if (!this.chatbotContainer) return;
        
        // Toggle chatbot from nav button
        if (this.chatbotNavBtn) {
            this.chatbotNavBtn.addEventListener('click', () => {
                if (this.chatbotContainer.classList.contains('open')) {
                    this.closeChatbot();
                } else {
                    this.openChatbot();
                }
            });
        }
        
        // Close chatbot
        if (this.chatbotClose) {
            this.chatbotClose.addEventListener('click', () => this.closeChatbot());
        }
        
        // Send message
        if (this.chatbotSend) {
            this.chatbotSend.addEventListener('click', () => this.sendChatbotMessage());
        }
        
        if (this.chatbotInput) {
            this.chatbotInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendChatbotMessage();
                }
            });
        }
        
        // Check chatbot status when nav button is clicked
        if (this.chatbotNavBtn) {
            this.chatbotNavBtn.addEventListener('click', () => {
                setTimeout(() => this.checkChatbotStatus(), 100);
            });
        }
    }
    
    async checkChatbotStatus() {
        try {
            const response = await fetch('/chatbot/status');
            const data = await response.json();
            
            if (!data.ready && data.resume_count === 0) {
                // Update welcome message if no resumes
                const welcome = this.chatbotMessages.querySelector('.chatbot-welcome');
                if (welcome) {
                    welcome.innerHTML = `
                        <p>👋 Hi! I can help you find relevant candidates.</p>
                        <p><strong>⚠️ Note:</strong> No resumes have been processed yet.</p>
                        <p>Please upload and process resumes first, then I can help you search!</p>
                        <p>Try asking:</p>
                        <ul>
                            <li>"Find data scientist with 6 years experience"</li>
                            <li>"Show me Python developers"</li>
                            <li>"Who has Azure experience?"</li>
                        </ul>
                    `;
                }
            }
        } catch (error) {
            console.error('Error checking chatbot status:', error);
        }
    }

    openChatbot() {
        if (this.chatbotContainer) {
            this.chatbotContainer.classList.add('open');
            if (this.chatbotInput) {
                this.chatbotInput.focus();
            }
            this.checkChatbotStatus();
            
            // Update nav button state
            if (this.chatbotNavBtn) {
                this.chatbotNavBtn.classList.add('active');
            }
        }
    }
    
    closeChatbot() {
        if (this.chatbotContainer) {
            this.chatbotContainer.classList.remove('open');
            
            // Update nav button state
            if (this.chatbotNavBtn) {
                this.chatbotNavBtn.classList.remove('active');
            }
        }
    }

    async sendChatbotMessage() {
        const query = this.chatbotInput.value.trim();
        if (!query) return;
        
        // Disable input
        this.chatbotInput.disabled = true;
        this.chatbotSend.disabled = true;
        
        // Add user message
        this.addChatbotMessage(query, 'user');
        this.chatbotInput.value = '';
        
        // Add loading message
        const loadingId = this.addChatbotLoading();
        
        try {
            const response = await fetch('/chatbot/search', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ query })
            });
            
            const data = await response.json();
            
            // Remove loading
            this.removeChatbotLoading(loadingId);
            
            if (data.error === 'no_resumes') {
                // No resumes processed yet
                this.addChatbotMessage(
                    `📋 No resumes have been processed yet. Please upload and process resumes first, then I can help you find candidates!`,
                    'bot'
                );
            } else if (data.success && data.results && data.results.length > 0) {
                // Check if query was rewritten
                const originalQuery = data.original_query || query;
                const rewrittenQuery = data.rewritten_query || data.query || query;
                const wasRewritten = rewrittenQuery.toLowerCase() !== originalQuery.toLowerCase();
                
                // Extract keywords for highlighting (use both original and rewritten query)
                const keywordsToHighlight = this.extractKeywordsForHighlighting(originalQuery, rewrittenQuery);
                
                // Deduplicate results by person/profile name - keep only best match per person
                const deduplicatedResults = this.deduplicateResultsByPerson(data.results);
                
                // Format results
                let resultsHTML = `<div class="chatbot-message bot">
                    <div class="chatbot-message-content">
                        ${wasRewritten ? `
                            <p style="font-size: 0.75rem; color: var(--text-secondary); margin-bottom: 0.5rem; font-style: italic;">
                                💡 Rewrote your query: "${this.escapeHtml(originalQuery)}" → "${this.escapeHtml(rewrittenQuery)}"
                            </p>
                        ` : ''}
                        <p>✅ Found ${deduplicatedResults.length} matching candidate(s):</p>`;
                
                deduplicatedResults.forEach(result => {
                    const profile = result.structured_data?.profile || 'N/A';
                    const experience = result.structured_data?.years_experience || 'N/A';
                    const similarity = result.similarity || 0;
                    const skills = result.structured_data?.skills || [];
                    const technologies = result.structured_data?.technologies || [];
                    
                    resultsHTML += `
                        <div class="chatbot-result-item">
                            <div class="chatbot-result-filename">${this.highlightKeywords(this.escapeHtml(result.filename), keywordsToHighlight)}</div>
                            <div class="chatbot-result-similarity">${similarity}% match</div>
                            <div class="chatbot-result-summary">
                                <strong>Profile:</strong> ${this.highlightKeywords(this.escapeHtml(profile), keywordsToHighlight)}<br>
                                <strong>Experience:</strong> ${this.highlightKeywords(this.escapeHtml(experience), keywordsToHighlight)}<br>
                                ${skills.length > 0 ? `<strong>Skills:</strong> ${this.highlightKeywords(skills.map(s => this.escapeHtml(s)).join(', '), keywordsToHighlight)}<br>` : ''}
                                ${technologies.length > 0 ? `<strong>Technologies:</strong> ${this.highlightKeywords(technologies.map(t => this.escapeHtml(t)).join(', '), keywordsToHighlight)}<br>` : ''}
                                ${result.summary ? `<strong>Summary:</strong> ${this.highlightKeywords(this.escapeHtml(result.summary.substring(0, 150)), keywordsToHighlight)}...` : ''}
                            </div>
                        </div>
                    `;
                });
                
                resultsHTML += `</div></div>`;
                this.chatbotMessages.insertAdjacentHTML('beforeend', resultsHTML);
            } else {
                // No matches found - show rewritten query if it was changed
                const originalQuery = data.original_query || query;
                const rewrittenQuery = data.rewritten_query || data.query || query;
                const wasRewritten = rewrittenQuery.toLowerCase() !== originalQuery.toLowerCase();
                
                let message = `🔍 No matching candidates found`;
                if (wasRewritten) {
                    message += ` for "${this.escapeHtml(rewrittenQuery)}"`;
                    message += ` (searched for: "${this.escapeHtml(originalQuery)}")`;
                } else {
                    message += ` for "${this.escapeHtml(query)}"`;
                }
                message += `. Try rephrasing your query or use different keywords. Examples: "data scientist with 6 years experience", "Python developer", "candidate with Azure skills"`;
                
                this.addChatbotMessage(message, 'bot');
            }
        } catch (error) {
            this.removeChatbotLoading(loadingId);
            this.addChatbotMessage(
                `Sorry, I encountered an error. Please try again.`,
                'bot'
            );
            console.error('Chatbot error:', error);
        }
        
        // Re-enable input
        this.chatbotInput.disabled = false;
        this.chatbotSend.disabled = false;
        this.chatbotInput.focus();
        
        // Scroll to bottom
        this.chatbotMessages.scrollTop = this.chatbotMessages.scrollHeight;
    }

    addChatbotMessage(text, type) {
        const messageHTML = `
            <div class="chatbot-message ${type}">
                <div class="chatbot-message-content">${this.escapeHtml(text)}</div>
            </div>
        `;
        this.chatbotMessages.insertAdjacentHTML('beforeend', messageHTML);
        this.chatbotMessages.scrollTop = this.chatbotMessages.scrollHeight;
    }

    addChatbotLoading() {
        const loadingHTML = `
            <div class="chatbot-message bot" data-loading="true">
                <div class="chatbot-loading">
                    <span>Searching...</span>
                    <div class="chatbot-loading-dots">
                        <div class="chatbot-loading-dot"></div>
                        <div class="chatbot-loading-dot"></div>
                        <div class="chatbot-loading-dot"></div>
                    </div>
                </div>
            </div>
        `;
        this.chatbotMessages.insertAdjacentHTML('beforeend', loadingHTML);
        this.chatbotMessages.scrollTop = this.chatbotMessages.scrollHeight;
        return this.chatbotMessages.lastElementChild;
    }

    removeChatbotLoading(loadingElement) {
        if (loadingElement && loadingElement.hasAttribute('data-loading')) {
            loadingElement.remove();
        } else {
            // Fallback: remove last loading element
            const loading = this.chatbotMessages.querySelector('[data-loading="true"]');
            if (loading) loading.remove();
        }
    }
}

let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new ResumeParserApp();
});