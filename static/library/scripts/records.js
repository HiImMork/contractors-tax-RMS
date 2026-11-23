// Opens the add / edit / delete modals on the records page.
// In the record modal, the adjusted gross sales and the tax amount are calculated
// here as the user types. Both fields are disabled, so they cannot be typed into.
// The server does the real calculation on save, using the same rules (#taxConfig).
(() => {
    const recordModal = document.getElementById("recordModal");
    const deleteModal = document.getElementById("deleteModal");
    if (!recordModal || !deleteModal) return;

    const recordForm = document.getElementById("recordForm");
    const recordTitle = document.getElementById("recordModalTitle");
    const recordSubmit = document.getElementById("recordSubmit");
    const field = recordForm.elements;
    const taxField = document.getElementById("recTaxAmount");

    const deleteForm = document.getElementById("deleteForm");
    const deleteTaxpayer = document.getElementById("deleteTaxpayer");

    const taxConfig = JSON.parse(document.getElementById("taxConfig").textContent);

    // Works in whole centavos so rounding matches the server exactly.
    function toCents(value) {
        const n = parseFloat(value);
        return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) : null;
    }

    // Inside TMC: same as actual. Outside TMC: actual times the factor, rounded half up.
    function adjustedCents(actualCents, insideTmc) {
        if (insideTmc) return actualCents;
        const n = taxConfig.outsideNumerator;
        const d = taxConfig.outsideDenominator;
        return Math.floor((actualCents * n * 2 + d) / (2 * d));
    }

    // Mirrors computeTax() in route.py: brackets below the threshold,
    // the excess formula from the threshold up. Returns null if the input is not usable.
    function computeTax(gross) {
        if (!Number.isFinite(gross) || gross < 0) return null;
        if (gross >= taxConfig.threshold) {
            const tax = taxConfig.base + (gross - taxConfig.threshold) * taxConfig.rate;
            return Math.round((tax + Number.EPSILON) * 100) / 100;
        }
        for (const [lower, upper, tax] of taxConfig.brackets) {
            if (gross >= lower && gross < upper) return tax;
        }
        return null;
    }

    // Recalculates adjusted gross sales and tax from the actual gross sales and the checkbox.
    // Runs whenever either of them changes, and whenever a modal opens.
    function syncAdjusted() {
        const actualCents = toCents(field.ActGrossSales.value);
        if (actualCents === null) {
            field.AdjGrossSales.value = "";
            taxField.value = "";
            return;
        }
        const adjCents = adjustedCents(actualCents, field.InTMC.checked);
        field.AdjGrossSales.value = (adjCents / 100).toFixed(2);

        const tax = computeTax(adjCents / 100);
        taxField.value = tax === null
            ? ""
            : tax.toLocaleString("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    field.InTMC.addEventListener("change", syncAdjusted);
    field.ActGrossSales.addEventListener("input", syncAdjusted);

    // Add: blank form, posts to the add route, date defaults to today
    function openAdd() {
        recordForm.reset();
        recordForm.action = recordForm.dataset.addAction;
        recordTitle.textContent = "New record";
        recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save record</span>`;
        // "en-CA" gives YYYY-MM-DD in the user's local time
        field.DateAssessed.value = new Date().toLocaleDateString("en-CA");
        syncAdjusted();
        recordModal.showModal();
    }

    // Edit: fill the form from the clicked row's data attributes
    function openEdit(button) {
        const d = button.dataset;
        recordForm.reset();
        recordForm.action = d.action;
        recordTitle.textContent = "Edit record";
        recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save Changes</span>`

        field.TaxpayerName.value = d.taxpayer;
        field.DateAssessed.value = d.date;
        field.TypeofTax.value = d.taxType;
        field.InTMC.checked = d.inTmc === "1";
        field.ActGrossSales.value = d.actual;
        syncAdjusted(); // adjusted gross sales and tax are recalculated, not read from the row
        recordModal.showModal();
    }

    // Delete: ask for a reason, then post to the delete route
    function openDelete(button) {
        deleteForm.reset();
        deleteForm.action = button.dataset.action;
        deleteTaxpayer.textContent = button.dataset.taxpayer;
        deleteModal.showModal();
    }

    document.getElementById("NewRecordBtn").addEventListener("click", openAdd);

    // One listener for every row, so it also works for rows added later
    document.addEventListener("click", (event) => {
        const editBtn = event.target.closest(".edit-record-btn");
        if (editBtn) return openEdit(editBtn);

        const deleteBtn = event.target.closest(".delete-record-btn");
        if (deleteBtn) return openDelete(deleteBtn);

        // Close and Cancel buttons
        const closeBtn = event.target.closest("[data-close-modal]");
        if (closeBtn) closeBtn.closest("dialog").close();
    });

    // Clicking the dimmed area outside a dialog closes it.
    // (Esc already closes it natively.)
    [recordModal, deleteModal].forEach((dialog) => {
        dialog.addEventListener("click", (event) => {
            if (event.target === dialog) dialog.close();
        });
    });
})();