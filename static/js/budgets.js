// SpendSmart Budgets Page Scripts

document.addEventListener("DOMContentLoaded", () => {
    const monthPicker = document.getElementById("budgetsMonthPicker");
    if (monthPicker) {
        monthPicker.addEventListener("change", () => {
            if (monthPicker.value) {
                window.location.href = `/budgets/?month=${encodeURIComponent(monthPicker.value)}`;
            }
        });
    }

    // Pre-fill Category Budget Modal when editing an existing category budget
    const catSelect = document.getElementById("budgetCategoryId");
    const catAmount = document.getElementById("budgetCategoryAmount");
    document.querySelectorAll(".btn-edit-cat-budget").forEach((btn) => {
        btn.addEventListener("click", () => {
            if (catSelect) catSelect.value = btn.getAttribute("data-category-id") || "";
            if (catAmount) catAmount.value = btn.getAttribute("data-amount") || "";
        });
    });
});
