// SpendSmart Core UI Scripts

document.addEventListener("DOMContentLoaded", () => {
    // Initialize Lucide icons
    if (window.lucide) {
        lucide.createIcons();
    }

    // Mobile Sidebar Drawer Toggle
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggleBtn");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("open");
        if (backdrop) backdrop.classList.remove("show");
    }

    if (toggleBtn && sidebar && backdrop) {
        toggleBtn.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            backdrop.classList.toggle("show");
        });
        backdrop.addEventListener("click", closeSidebar);
    }
});

/**
 * Filter a category <select> element to only show options matching `selectedType` ('income' or 'expense').
 */
function syncCategorySelect(typeSelect, categorySelect, preferredId = null) {
    if (!typeSelect || !categorySelect) return;
    const selectedType = typeSelect.value;
    const options = Array.from(categorySelect.options);
    let firstVisibleValue = null;
    let preferredVisible = false;

    options.forEach((opt) => {
        const optType = opt.getAttribute("data-type");
        if (!optType) return;
        const matches = optType === selectedType;
        opt.hidden = !matches;
        opt.disabled = !matches;
        if (matches) {
            if (firstVisibleValue === null) firstVisibleValue = opt.value;
            if (preferredId && String(opt.value) === String(preferredId)) {
                preferredVisible = true;
            }
        }
    });

    if (preferredVisible) {
        categorySelect.value = String(preferredId);
    } else if (firstVisibleValue !== null) {
        categorySelect.value = firstVisibleValue;
    }
}

/**
 * Format numeric values cleanly for Chart.js tooltips using active currency symbol.
 */
function formatChartCurrency(val, symbol = "₹") {
    const num = Number(val || 0);
    return `${symbol}${num.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    })}`;
}
