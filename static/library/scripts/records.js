/*  Dynamically handles add, edit, and delete modals.
    Modal content depends on which button was clicked based on the attribute `data-action=` in taxRecord.html
 */

(() => {
	const recordModal = document.getElementById("recordModal");
	const deleteModal = document.getElementById("deleteModal");

	// Check if modal types are loaded.
	if (!recordModal || !deleteModal) {
		console.log(`Missing modal components.`);
		return;
	}

	const recordForm = document.getElementById("recordForm");
	const recordTitle = document.getElementById("recordModalTitle");
	const recordSubmit = document.getElementById("recordSubmit");
	const field = recordForm.elements;
	const taxField = document.getElementById("taxAmount");
	const deleteForm = document.getElementById("deleteForm");
	const deleteTaxpayer = document.getElementById("deleteTaxpayer");
	actualGrossSales__field = field.recActGrossSales;
	adjustedGrossSales__field = field.recAdjGrossSales;
	inTMC__check = field.recInTMC;
	taxAmount__field = field.recTaxAmount;

	const taxConfig = JSON.parse(
		document.getElementById("taxConfig").textContent,
	);

	/* 	function roundNumber(value) {
		return Math.round(((parseFloat(value) + Number.EPSILON) * 100) / 100);
	} */

	// Actual tax computation
	function computeTax(taxableAmount) {
		if (taxableAmount < 0) return null;
		if (taxableAmount > taxConfig.treshold) {
			const taxAmount =
				taxConfig.base +
				(taxableAmount - taxConfig.threshold) * taxConfig.rate;
			return roundNumber(taxAmount);
		}
		for (const [lower, upper, tax] of taxConfig.brackets) {
			if (taxableAmount >= lower && taxableAmount < upper) return tax;
		}
		return null;
	}

	function SyncTaxableAmount() {
		let taxableAmount = parseFloat(actualGrossSales__field.value);
		if (!Number.isFinite(taxableAmount) || taxableAmount < 0) {
			adjustedGrossSales__field.value = "0.00";
			taxAmount__field.value = "0.00";
            return;
		}
        const adjustedTaxableAmount = inTMC__check ? taxableAmount : taxableAmount * 0.7
        adjustedGrossSales__field.value = adjustedTaxableAmount.toFixed(2);
        SyncTax();
	}

	inTMC.addEventListener("change", SyncTaxableAmount);
	actualGrossSales.addEventListener("input", SyncTaxableAmount);

	// Validation Message
	const errorBox = document.getElementById("recordErrors");
	const errorSummary = document.getElementById("recordErrorList");

	const stepText = actualGrossSales;

	// Function for opening New Record Modal
	function openNew() {
		recordForm.reset();
		recordForm.action = recordForm.dataset.addAction;
		recordTitle.textContent = "Create New Tax Assessment";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save record</span>`;
		field.DateAssessed.value = new Date().toLocaleDateString("en-CA");
		SyncTaxableAmount();
		recordModal.showModal();
	}

	function openEdit(record) {
		const currentRecord = record.dataset;
		recordForm.reset();
		recordForm.action = currentRecord.action;
		recordTitle.textContent = "Edit record";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save Changes</span>`;

		// Fetches value from database
		field.TaxpayerName.value = currentRecord.taxpayer;
		field.DateAssessed.value = currentRecord.date;
		field.TypeofTax.value = currentRecord.taxType;
		field.InTMC.checked = currentRecord.inTmc === "1";
		field.ActGrossSales.value = currentRecord.actual;
		SyncTaxableAmount();
		recordModal.showModal();
	}

	function openDelete(record) {
		deleteForm.reset();
		deleteForm.action = record.dataset.action;
		deleteTaxpayer.textContent = record.dataset.taxpayer;
		deleteModal.showModal();
	}

	// Hook functions to eventListeners for their respective buttons
	document.getElementById("NewRecordBtn").addEventListener("click", openNew);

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

	// Filter keys for actualGrossSales field
	actualGrossSales.addEventListener("keydown", (e) => {
		// Allows navigation, and modifier keys to be used.
		if (
			e.ctrlKey ||
			e.metakey ||
			e.altKey ||
			[
				"Backspace",
				"Delete",
				"Tab",
				"Escape",
				"Enter",
				"ArrowLeft",
				"ArrowRight",
				"ArrowUp",
				"ArrowDown",
				"Home",
				"End",
			].includes(e.key)
		) {
			return;
		}

		// Prevents non-numeric characters from being typed.
		if (!/^[0-9.,]$/.test(e.key)) {
			e.preventDefault();
		}
	});
})();
