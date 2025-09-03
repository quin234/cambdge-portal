document.addEventListener('DOMContentLoaded', function() {
    const form = document.querySelector('.login-form');
    const passwordInput = document.querySelector('#password');

    // Simple validation - just check if password is not empty
    form.addEventListener('submit', function(e) {
        const password = passwordInput.value.trim();
        if (!password) {
            e.preventDefault();
            alert('Please enter your password');
        }
    });
}); 