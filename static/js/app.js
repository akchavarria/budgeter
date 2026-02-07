/* Budget Tracker - Shared Client-Side Logic */

/**
 * Format cents to dollar display: 12345 -> "$123.45"
 */
function formatCents(cents) {
    const dollars = Math.abs(cents) / 100;
    const sign = cents < 0 ? '-' : '';
    return sign + '$' + dollars.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/**
 * Format a date string for display
 */
function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

/* htmx event listeners */
document.addEventListener('htmx:afterSwap', function(event) {
    // Re-initialize any dynamic elements after htmx swaps
});

document.addEventListener('htmx:responseError', function(event) {
    console.error('htmx error:', event.detail);
});
