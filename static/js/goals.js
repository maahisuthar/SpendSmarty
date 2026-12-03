// SpendSmart Savings Goals Page Scripts

document.addEventListener("DOMContentLoaded", () => {
    // Contribute Modal
    const contributeForm = document.getElementById("contributeGoalForm");
    const contributeGoalTitle = document.getElementById("contributeGoalTitle");
    document.querySelectorAll(".btn-contribute-goal").forEach((btn) => {
        btn.addEventListener("click", () => {
            const id = btn.getAttribute("data-id");
            const name = btn.getAttribute("data-name") || "Goal";
            if (contributeForm) contributeForm.action = `/goals/contribute/${id}`;
            if (contributeGoalTitle) contributeGoalTitle.textContent = name;
        });
    });

    // Edit Goal Modal
    const editGoalForm = document.getElementById("editGoalForm");
    document.querySelectorAll(".btn-edit-goal").forEach((btn) => {
        btn.addEventListener("click", () => {
            const id = btn.getAttribute("data-id");
            if (editGoalForm) editGoalForm.action = `/goals/edit/${id}`;
            document.getElementById("editGoalName").value = btn.getAttribute("data-name") || "";
            document.getElementById("editGoalTarget").value = btn.getAttribute("data-target") || "";
            document.getElementById("editGoalCurrent").value = btn.getAttribute("data-current") || "0.00";
            document.getElementById("editGoalDate").value = btn.getAttribute("data-date") || "";
        });
    });

    // Delete Goal Modal
    const deleteGoalForm = document.getElementById("deleteGoalForm");
    const deleteGoalTitle = document.getElementById("deleteGoalName");
    document.querySelectorAll(".btn-delete-goal").forEach((btn) => {
        btn.addEventListener("click", () => {
            const id = btn.getAttribute("data-id");
            const name = btn.getAttribute("data-name") || "this goal";
            if (deleteGoalForm) deleteGoalForm.action = `/goals/delete/${id}`;
            if (deleteGoalTitle) deleteGoalTitle.textContent = name;
        });
    });
});
