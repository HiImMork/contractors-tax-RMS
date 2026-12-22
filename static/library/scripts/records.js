/*  Dynamically handles add, edit, and delete modals.
    Modal content depends on which button was clicked based on the attribute `data-action` in taxRecord.html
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
	taxAmount__field = field.taxAmount;

	const taxConfig = JSON.parse(
		document.getElementById("taxConfig").textContent,
	);

	// Actual tax computation
	// @param adjustedGrossSales__param = adjustedGrossSales to be used to compute for TaxAmount
	function computeTax(adjustedGrossSales__param) {
		if (adjustedGrossSales__param < 0) return null;
		if (adjustedGrossSales__param >= taxConfig.threshold) {
			const taxAmount =
				taxConfig.base +
				(adjustedGrossSales__param - taxConfig.threshold) *
					taxConfig.rate;
			return Math.round(
				((parseFloat(taxAmount) + Number.EPSILON) * 100) / 100,
			);
		}
		for (const [lower, upper, tax] of taxConfig.brackets) {
			if (
				adjustedGrossSales__param >= lower &&
				adjustedGrossSales__param < upper
			)
				return tax;
		}
		return null;
	}

	/* Syncs value of adjustedGrossSales__field to the changes of actualGrossSales__field */
	function SyncAdjusted() {
		const actualGrossSales = parseFloat(actualGrossSales__field.value);
		if (!Number.isFinite(actualGrossSales) || actualGrossSales < 0) {
			adjustedGrossSales__field.value = "0.00";
			taxAmount = "0.00";
		}
		adjustedGrossSales = inTMC__check
			? actualGrossSales
			: actualGrossSales * 0.7;
		adjustedGrossSales__field.value = adjustedGrossSales.toFixed(2);
		SyncTaxAmount();
	}

	/* Syncs value of taxAmount__field to the changes of adjustedGrossSales__field */
	function SyncTaxAmount() {
		taxAmount__field.value = computeTax(adjustedGrossSales).toFixed(2);
	}

	inTMC__check.addEventListener("change", SyncAdjusted);
	actualGrossSales__field.addEventListener("input", SyncAdjusted);

	// Loads content for new record
	function openNew() {
		recordForm.reset();
		recordForm.action = recordForm.dataset.addAction;
		recordTitle.textContent = "Create New Tax Assessment";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save record</span>`;
		field.DateAssessed.value = new Date().toLocaleDateString("en-CA");
		SyncAdjusted();
		recordModal.showModal();
	}

	// Loads modal_recordEntry.html with values of the existing record
	// @param recordID refers to the ID of the record from TaxRecord
	function openEdit(recordID) {
		const currentRecord = recordID.dataset;
		recordForm.reset();
		recordForm.action = currentRecord.action;
		recordTitle.textContent = "Edit record";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save Changes</span>`;

		// Fetches value from database
		field.recTaxpayerName.value = currentRecord.taxpayer;
		field.recDateAssessed.value = currentRecord.date;
		field.recTypeofTax.value = currentRecord.taxType;
		field.recInTMC.checked = currentRecord.inTmc === "1";
		field.recActGrossSales.value = currentRecord.actual;
		SyncAdjusted();
		recordModal.showModal();
	}

	// Loads modal__recordDelte.html to delete record.
	// @param recordID refers to the ID of the record from TaxRecord.
	function openDelete(recordID) {
		deleteForm.reset();
		deleteForm.action = recordID.dataset.action;
		deleteTaxpayer.textContent = recordID.dataset.taxpayer;
		deleteModal.showModal();
	}

	// Hook functions to eventListeners for their respective buttons
	// For new records
	document.getElementById("NewRecordBtn").addEventListener("click", openNew);
	// Action buttons in the table
	// @param event refers to value of the attribute `data-action` in taxRecord.html
	document.addEventListener("click", (event) => {
		const editBtn = event.target.closest(".edit-record-btn");
		if (editBtn) return openEdit(editBtn);

		const deleteBtn = event.target.closest(".delete-record-btn");
		if (deleteBtn) return openDelete(deleteBtn);

		// Close and Cancel buttons located at the header of both modals.
		const closeBtn = event.target.closest("[data-close-modal]");
		if (closeBtn) closeBtn.closest("dialog").close();
	});

	// Input validation for actualGrossSales__field and prevent prohibited charcters from being typed.
	// @param e refers to the event
	actualGrossSales__field.addEventListener("keydown", (e) => {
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

	// Form validation
	const errorBox = document.getElementById("recordErrors");
	const errorList = document.getElementById("recordErrorList");

	// Lists of fields that needs to be checked
	const checks = [
		{
			input: field.TaxpayerName,
			label: "Taxpayer's name",
			test() {
				return field.TaxpayerName.value.trim()
					? ""
					: "Enter the taxpayer's name.";
			},
		},
		{
			input: field.DateAssessed,
			label: "Date assessed",
			test() {
				const input = field.DateAssessed;
				if (input.validity.badInput)
					return "Enter a complete date: month, day and year.";
				if (!input.value) return "Enter the date assessed.";
				const year = Number(input.value.split("-")[0]);
				if (year < 1900 || year > 9999)
					return "Enter a year between 1900 and 9999.";
				return "";
			},
		},
		{
			input: field.TypeofTax,
			label: "Type of tax",
			test() {
				return field.TypeofTax.value ? "" : "Choose a type of tax.";
			},
		},
		{
			input: actualGrossSales__field,
			label: "Actual gross sales",
			test() {
				if (actualGrossSales__field.value.trim() === "")
					return "Actual Gross Sales field cannot be empty.";
				if (Number(actualGrossSales__field.value) < 0)
					return "Actual gross sales cannot be a negative amount.";
				return "";
			},
		},
	];

	// Toggles the visibility of message under the field and marks them invalid.
	// @param check refers to the form which the error message should show up.
	// @param message refers to the message to be shown under the input.
	function validateForm(check, message) {
		const inputFields = document.getElementById(`${check.input.id}Error`);
		if (message) check.input.setAttribute("aria-invalid", "true");
		else check.input.removeAttribute("aria-invalid");
		if (!inputFields) return;

		if (message){
			const icon = document.createElement("i");
			icon.className = "fa-solid fa-circle-exclamation";
			icon.setAttribute("aria-hidden", "true");
			inputFields.replaceChild(icon, " ", message); // adds the message and icon as child element
		} else inputFields.replaceChildren(); // removes any child elements from the input
		inputFields.hidden = !message; // Hides the input field if there is no message to show
	}

})();
