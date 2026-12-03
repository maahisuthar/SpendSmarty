// SpendSmart Transactions Page Scripts

document.addEventListener("DOMContentLoaded", () => {
    // Add Modal Type/Category sync
    const addType = document.getElementById("addTxType");
    const addCat = document.getElementById("addTxCategory");
    if (addType && addCat) {
        syncCategorySelect(addType, addCat);
        addType.addEventListener("change", () => syncCategorySelect(addType, addCat));
    }

    // Edit Modal Population & Type/Category sync
    const editModalEl = document.getElementById("editTransactionModal");
    const editForm = document.getElementById("editTransactionForm");
    const editType = document.getElementById("editTxType");
    const editCat = document.getElementById("editTxCategory");

    if (editType && editCat) {
        editType.addEventListener("change", () => syncCategorySelect(editType, editCat));
    }

    if (editModalEl && editForm) {
        document.querySelectorAll(".btn-edit-tx").forEach((btn) => {
            btn.addEventListener("click", () => {
                const txId = btn.getAttribute("data-id");
                editForm.action = `/transactions/edit/${txId}`;
                document.getElementById("editTxTitle").value = btn.getAttribute("data-title") || "";
                document.getElementById("editTxAmount").value = btn.getAttribute("data-amount") || "";
                document.getElementById("editTxDate").value = btn.getAttribute("data-date") || "";
                document.getElementById("editTxPayment").value = btn.getAttribute("data-payment") || "UPI";
                document.getElementById("editTxDescription").value = btn.getAttribute("data-description") || "";

                const txType = btn.getAttribute("data-type") || "expense";
                const catId = btn.getAttribute("data-category-id");
                editType.value = txType;
                syncCategorySelect(editType, editCat, catId);
            });
        });
    }

    // Delete Modal Population
    const deleteForm = document.getElementById("deleteTransactionForm");
    const deleteTitleEl = document.getElementById("deleteTxName");
    if (deleteForm) {
        document.querySelectorAll(".btn-delete-tx").forEach((btn) => {
            btn.addEventListener("click", () => {
                const txId = btn.getAttribute("data-id");
                const txTitle = btn.getAttribute("data-title") || "this transaction";
                deleteForm.action = `/transactions/delete/${txId}`;
                if (deleteTitleEl) deleteTitleEl.textContent = txTitle;
            });
        });
    }
});
