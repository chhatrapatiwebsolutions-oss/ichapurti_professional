function closeModal() {
    alert('Modal closed!');
}

function switchTab(tab) {
    const tabs = document.querySelectorAll('.tab');
    tabs.forEach(t => {
        t.classList.remove('active');
        t.setAttribute('aria-selected', 'false');
    });
    event.target.classList.add('active');
    event.target.setAttribute('aria-selected', 'true');

    const form = document.getElementById('main-form');
    const title = document.getElementById('form-title');
    const nameInput = document.getElementById('name-input');
    const emailInput = document.getElementById('email-input');
    const passwordContainer = document.getElementById('password-container');
    const confirmPasswordContainer = document.getElementById('confirm-password-container');
    const submitBtn = document.getElementById('submit-btn');
    const footerText = document.getElementById('footer-text');

    if (tab === 'signup') {
        title.textContent = 'Create an account';
        nameInput.style.display = 'block';
        nameInput.placeholder = 'Enter your full name';
        emailInput.placeholder = 'Enter your email';
        if (passwordContainer) passwordContainer.style.display = 'block';
        if (confirmPasswordContainer) confirmPasswordContainer.style.display = 'block';
        if (submitBtn) submitBtn.textContent = 'Create Account';
        if (footerText) footerText.textContent = 'By creating an account, you agree to our Terms of Service and Privacy Policy';
    } else {
        title.textContent = 'Sign In';
        nameInput.style.display = 'none';
        emailInput.placeholder = 'Enter your email';
        if (passwordContainer) passwordContainer.style.display = 'block';
        if (confirmPasswordContainer) confirmPasswordContainer.style.display = 'none';
        if (submitBtn) submitBtn.textContent = 'Sign In';
        if (footerText) footerText.textContent = 'By signing in, you agree to our Terms of Service and Privacy Policy';
    }
}

function socialLogin(provider) {
    alert(`${provider.toUpperCase()} login clicked!`);
}

// Password validation function
function validatePassword() {
    const passwordInput = document.getElementById('password-input');
    const confirmPasswordInput = document.getElementById('confirm-password-input');
    const passwordError = document.getElementById('password-error');
    
    if (!passwordInput || !confirmPasswordInput || !passwordError) return true;
    
    const password = passwordInput.value.trim();
    const confirmPassword = confirmPasswordInput.value.trim();
    
    // Clear error message
    passwordError.style.display = 'none';
    passwordError.textContent = '';
    
    // Check if both fields are filled during signup
    const submitBtn = document.getElementById('submit-btn');
    const isSignup = submitBtn && submitBtn.textContent.trim().toLowerCase() === 'create account';
    
    if (isSignup) {
        // Validate password length
        if (password.length < 6) {
            passwordError.textContent = 'Password must be at least 6 characters';
            passwordError.style.display = 'block';
            return false;
        }
        
        // Check if passwords match
        if (password !== confirmPassword) {
            passwordError.textContent = 'Passwords do not match';
            passwordError.style.display = 'block';
            return false;
        }
    }
    
    return true;
}

// Form submission - only runs if main-form exists (login page)
const mainForm = document.getElementById('main-form');
if (mainForm) {
    mainForm.addEventListener('submit', function(e) {
        e.preventDefault();
        const form = e.currentTarget;
        const submitBtn = form.querySelector('button');
        const submitBtnText = submitBtn ? submitBtn.textContent.trim().toLowerCase() : '';
        const email = document.getElementById('email-input').value.trim();
        const passwordInput = document.getElementById('password-input');
        const nameInput = document.getElementById('name-input');

        // If the form is in "Sign in" mode
        if (submitBtnText === 'sign in' || submitBtnText === 'signin') {
            if (!email) {
                alert('Please enter your email address');
                return;
            }
            
            const password = passwordInput ? passwordInput.value : '';
            if (!password) {
                alert('Please enter your password');
                return;
            }

            // Call backend sign-in endpoint
            const protocol = window.location.protocol || 'http:';
            const apiBase = protocol + '//localhost:5000'
            console.log('Attempting sign in to:', apiBase + '/auth/signin');
            fetch(apiBase + '/auth/signin', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ email, password })
            })
            .then(res => {
                console.log('Response status:', res.status);
                return res.json().then(data => ({ status: res.status, data }));
            })
            .then(({ status, data }) => {
                console.log('Response data:', data);
                if (status === 200 && data.token) {
                    sessionStorage.setItem('login_token', data.token);
                    if (data.isAdmin) {
                        sessionStorage.setItem('admin_token', data.token);
                    }
                    console.log('Sign in successful, redirecting to:', data.redirectTo);
                    window.location.href = data.redirectTo || 'home.html';
                } else {
                    alert(data.error || 'Sign in failed');
                }
            })
            .catch(err => {
                console.error('Fetch error:', err);
                alert('Network error: ' + err.message);
            });
            return;
        }

        // Validate create account form
        if (submitBtnText === 'create account') {
            if (!nameInput || !nameInput.value.trim()) {
                alert('Please enter your full name');
                return;
            }
            
            if (!email) {
                alert('Please enter your email address');
                return;
            }
            
            if (!passwordInput || !passwordInput.value.trim()) {
                alert('Please enter a password');
                return;
            }
            
            // Validate password requirements
            if (!validatePassword()) {
                return;
            }
            
            alert(`Account created successfully!\\n\\nName: ${nameInput.value.trim()}\\nEmail: ${email}\\n(Demo)`);
            // In production, send data to backend
        }
    });
    
    // Real-time password validation
    const confirmPasswordInput = document.getElementById('confirm-password-input');
    if (confirmPasswordInput) {
        confirmPasswordInput.addEventListener('input', function() {
            const submitBtn = document.getElementById('submit-btn');
            if (submitBtn && submitBtn.textContent.trim().toLowerCase() === 'create account') {
                validatePassword();
            }
        });
    }
    
    const passwordInput = document.getElementById('password-input');
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            const submitBtn = document.getElementById('submit-btn');
            if (submitBtn && submitBtn.textContent.trim().toLowerCase() === 'create account') {
                validatePassword();
            }
        });
    }
}

// Menu dropdown toggle
(function() {
    const menuToggle = document.getElementById('menuToggle');
    const headerMenu = document.getElementById('headerMenu');
    const menuOverlay = document.getElementById('menuOverlay');
    
    if (!menuToggle || !headerMenu) return;

    // Toggle menu on button click
    menuToggle.addEventListener('click', function(e) {
        e.stopPropagation();
        const isActive = headerMenu.classList.contains('active');
        
        if (isActive) {
            headerMenu.classList.remove('active');
            if (menuOverlay) menuOverlay.classList.remove('active');
            menuToggle.setAttribute('aria-expanded', 'false');
        } else {
            headerMenu.classList.add('active');
            if (menuOverlay) menuOverlay.classList.add('active');
            menuToggle.setAttribute('aria-expanded', 'true');
        }
    });

    // Close menu when clicking outside
    document.addEventListener('click', function(e) {
        if (!headerMenu.contains(e.target) && e.target !== menuToggle && !menuToggle.contains(e.target)) {
            headerMenu.classList.remove('active');
            if (menuOverlay) menuOverlay.classList.remove('active');
            menuToggle.setAttribute('aria-expanded', 'false');
        }
    });
    
    // Close menu when overlay is clicked
    if (menuOverlay) {
        menuOverlay.addEventListener('click', function() {
            headerMenu.classList.remove('active');
            menuOverlay.classList.remove('active');
            menuToggle.setAttribute('aria-expanded', 'false');
        });
    }
    
    // Close menu when a menu item is clicked
    const menuItems = headerMenu.querySelectorAll('a');
    menuItems.forEach(item => {
        item.addEventListener('click', function() {
            headerMenu.classList.remove('active');
            if (menuOverlay) menuOverlay.classList.remove('active');
            menuToggle.setAttribute('aria-expanded', 'false');
        });
    });
})();

// Dashboard sidebar toggle
(function() {
    const toggle = document.getElementById('dash-toggle');
    const dashboard = document.getElementById('dashboard');
    const closeBtn = document.getElementById('dash-close');
    const overlay = document.getElementById('dash-overlay');

    if (!toggle || !dashboard) return;

    const focusableSelector = 'a, button, input, textarea, select, [tabindex]';

    function setDashboardFocusable(enabled) {
        const elems = dashboard.querySelectorAll(focusableSelector);
        elems.forEach(el => {
            if (enabled) {
                // remove programmatic tabindex if present
                if (el.hasAttribute('data-prev-tabindex')) {
                    el.setAttribute('tabindex', el.getAttribute('data-prev-tabindex'));
                    el.removeAttribute('data-prev-tabindex');
                } else {
                    el.removeAttribute('tabindex');
                }
            } else {
                // store previous tabindex and make unfocusable
                if (el.hasAttribute('tabindex')) {
                    el.setAttribute('data-prev-tabindex', el.getAttribute('tabindex'));
                }
                el.setAttribute('tabindex', '-1');
            }
        });
    }

    function openDash() {
        dashboard.classList.add('open');
        dashboard.removeAttribute('inert');
        setDashboardFocusable(true);
        if (overlay) {
            overlay.classList.add('show');
            overlay.hidden = false;
        }
        // move focus to the dashboard close button for keyboard users
        const firstFocusable = dashboard.querySelector(focusableSelector);
        if (firstFocusable) firstFocusable.focus();
    }

    function closeDash() {
        // move focus back to the toggle to avoid focus on an inert element
        toggle.focus();
        dashboard.classList.remove('open');
        dashboard.setAttribute('inert', '');
        setDashboardFocusable(false);
        if (overlay) {
            overlay.classList.remove('show');
            // allow transition to finish then hide to keep it non-interactive
            setTimeout(() => overlay.hidden = true, 300);
        }
    }

    // initially make dashboard unfocusable when hidden
    if (dashboard.hasAttribute('inert')) setDashboardFocusable(false);

    toggle.addEventListener('click', function(e) {
        e.stopPropagation();
        if (dashboard.classList.contains('open')) closeDash(); else openDash();
    });

    if (closeBtn) closeBtn.addEventListener('click', closeDash);
    if (overlay) overlay.addEventListener('click', closeDash);

    // close with Escape
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && dashboard.classList.contains('open')) {
            closeDash();
        }
    });
})();

// Image Slider
(function() {
    const slider = document.querySelector('.slider');
    const slides = document.querySelectorAll('.slide');
    const dotsContainer = document.getElementById('slider-dots');
    const prevBtn = document.getElementById('slider-prev');
    const nextBtn = document.getElementById('slider-next');

    if (!slider || slides.length === 0) return;
    
    // Only proceed if dotsContainer exists
    if (!dotsContainer) return;

    let currentSlide = 0;
    let autoPlayInterval;

    // Create dots
    slides.forEach((_, index) => {
        const dot = document.createElement('div');
        dot.className = 'slider-dot' + (index === 0 ? ' active' : '');
        dot.addEventListener('click', () => goToSlide(index));
        dotsContainer.appendChild(dot);
    });

    function updateSlide() {
        slides.forEach((slide, index) => {
            slide.classList.toggle('active', index === currentSlide);
        });
        document.querySelectorAll('.slider-dot').forEach((dot, index) => {
            dot.classList.toggle('active', index === currentSlide);
        });
    }

    function goToSlide(n) {
        currentSlide = (n + slides.length) % slides.length;
        updateSlide();
        resetAutoPlay();
    }

    function nextSlide() {
        goToSlide(currentSlide + 1);
    }

    function prevSlide() {
        goToSlide(currentSlide - 1);
    }

    function startAutoPlay() {
        autoPlayInterval = setInterval(nextSlide, 4000);
    }

    function resetAutoPlay() {
        clearInterval(autoPlayInterval);
        startAutoPlay();
    }

    if (prevBtn) prevBtn.addEventListener('click', prevSlide);
    if (nextBtn) nextBtn.addEventListener('click', nextSlide);

    startAutoPlay();
})();

// Contact bar toggle for small devices
(function() {
    const toggle = document.getElementById('contact-toggle');
    const contactBar = document.getElementById('contact-bar');
    if (!toggle || !contactBar) return;

    function open() {
        contactBar.classList.add('open');
        toggle.setAttribute('aria-expanded', 'true');
        // make sure contactBar focusable when open
        contactBar.removeAttribute('inert');
        // move focus inside
        const focusable = contactBar.querySelector('a, button, input, textarea, select, [tabindex]');
        if (focusable) focusable.focus();
    }

    function close() {
        contactBar.classList.remove('open');
        toggle.setAttribute('aria-expanded', 'false');
        contactBar.setAttribute('inert', '');
        toggle.focus();
    }

    toggle.addEventListener('click', function(e) {
        const isOpen = contactBar.classList.contains('open');
        if (isOpen) close(); else open();
    });

    // Close when resizing to larger screens to avoid stuck state
    window.addEventListener('resize', function() {
        if (window.innerWidth > 600) {
            contactBar.classList.remove('open');
            contactBar.removeAttribute('inert');
            toggle.setAttribute('aria-expanded', 'false');
        } else {
            // on small screens default hidden
            contactBar.setAttribute('inert', contactBar.classList.contains('open') ? '' : '');
        }
    });

    // Initialize inert on load for small screens
    if (window.innerWidth <= 600) {
        if (!contactBar.classList.contains('open')) {
            contactBar.setAttribute('inert', '');
        }
    }
})();

// Menu button toggle functionality
document.addEventListener('DOMContentLoaded', function() {
    const menuBtn = document.getElementById('menu-btn');
    const menu = document.getElementById('menu');
    
    if (menuBtn && menu) {
        menuBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            menu.classList.toggle('show');
        });
        
        // Close menu when clicking outside
        document.addEventListener('click', function(e) {
            if (!menu.contains(e.target) && !menuBtn.contains(e.target)) {
                menu.classList.remove('show');
            }
        });
        
        // Close menu when clicking a menu item
        const menuLinks = menu.querySelectorAll('a');
        menuLinks.forEach(link => {
            link.addEventListener('click', function() {
                if (!this.hasAttribute('onclick') || !this.getAttribute('onclick').includes('showLogoutModal')) {
                    menu.classList.remove('show');
                }
            });
        });
    }
});
// ===== ADMIN LOGIN FUNCTIONALITY =====
document.addEventListener('DOMContentLoaded', function() {
    const loginCard = document.getElementById('loginCard');
    const adminArea = document.getElementById('adminArea');
    const loginBtn = document.getElementById('loginBtn');
    const logoutBtn = document.getElementById('logoutBtn');
    const adminEmail = document.getElementById('adminEmail');
    const adminPassword = document.getElementById('adminPassword');
    const loginError = document.getElementById('loginError');
    
    if (!loginBtn) return; // Not on admin page
    
    // Check if already logged in
    checkAdminSession();
    
    function checkAdminSession() {
        fetch('/api/admin/check-session', {
            method: 'GET',
            headers: {'Content-Type': 'application/json'}
        })
        .then(res => res.json())
        .then(data => {
            if (data.authenticated) {
                showAdminArea();
                loadDatabaseTables();
            }
        })
        .catch(err => console.error('Session check error:', err));
    }
    
    if (loginBtn) {
        loginBtn.addEventListener('click', function() {
            const email = adminEmail.value.trim();
            const password = adminPassword.value.trim();
            
            if (!email || !password) {
                showLoginError('Please enter email and password');
                return;
            }
            
            fetch('/api/admin/login', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({email, password})
            })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'success') {
                    loginError.style.display = 'none';
                    showAdminArea();
                    loadDatabaseTables();
                } else {
                    showLoginError(data.error || 'Login failed');
                }
            })
            .catch(err => {
                showLoginError('Network error: ' + err.message);
            });
        });
        
        // Allow Enter key to login
        adminPassword.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                loginBtn.click();
            }
        });
    }
    
    if (logoutBtn) {
        logoutBtn.addEventListener('click', function() {
            fetch('/api/admin/logout', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(res => res.json())
            .then(data => {
                hideAdminArea();
                adminEmail.value = '';
                adminPassword.value = '';
            })
            .catch(err => console.error('Logout error:', err));
        });
    }
    
    function showLoginError(message) {
        loginError.textContent = message;
        loginError.style.display = 'block';
    }
    
    function showAdminArea() {
        if (loginCard) loginCard.classList.add('hidden');
        if (adminArea) adminArea.classList.remove('hidden');
    }
    
    function hideAdminArea() {
        if (loginCard) loginCard.classList.remove('hidden');
        if (adminArea) adminArea.classList.add('hidden');
    }
    
    function loadDatabaseTables() {
        const dbContainer = document.getElementById('dbContainer');
        if (!dbContainer) return;
        
        fetch('/api/admin/get-tables', {
            method: 'GET',
            headers: {'Content-Type': 'application/json'}
        })
        .then(res => res.json())
        .then(data => {
            dbContainer.innerHTML = '';
            
            if (data.error) {
                dbContainer.innerHTML = `<p style="color: red;">Error: ${data.error}</p>`;
                return;
            }
            
            Object.keys(data).forEach(tableName => {
                const table = data[tableName];
                const section = document.createElement('div');
                section.className = 'db-section';
                
                let html = `<h3>${tableName} (${table.count} rows)</h3>`;
                
                if (table.data.length === 0) {
                    html += '<p>No data in this table</p>';
                } else {
                    html += '<div class="table-preview"><table><thead><tr>';
                    
                    table.columns.forEach(col => {
                        html += `<th>${col}</th>`;
                    });
                    
                    html += '</tr></thead><tbody>';
                    
                    table.data.forEach(row => {
                        html += '<tr>';
                        table.columns.forEach(col => {
                            const value = row[col];
                            const displayValue = value === null ? 'NULL' : String(value).substring(0, 50);
                            html += `<td>${displayValue}</td>`;
                        });
                        html += '</tr>';
                    });
                    
                    html += '</tbody></table></div>';
                }
                
                section.innerHTML = html;
                dbContainer.appendChild(section);
            });
        })
        .catch(err => {
            const dbContainer = document.getElementById('dbContainer');
            if (dbContainer) {
                dbContainer.innerHTML = `<p style="color: red;">Error loading tables: ${err.message}</p>`;
            }
        });
    }
});