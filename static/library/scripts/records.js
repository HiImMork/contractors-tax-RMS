/*  
	Dynamically handles add, edit, and delete modals.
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
	const deleteForm = document.getElementById("deleteForm");
	const deleteTaxpayer = document.getElementById("deleteTaxpayer");
	const actualGrossSalesField = field.recActGrossSales;
	const adjustedGrossSalesField = field.recAdjGrossSales;
	const inTMCCheck = field.recInTMC;
	const taxAmountField = field.taxAmount;

	// Get tax bracket from route.py.
	const taxConfig = JSON.parse(
		document.getElementById("taxConfig").textContent,
	);

	// An easy way to convert any value to the desired number format (0.00)
	// @param value: number to be rounded to.
	// @returns: number rounded to 2 decimal places.
	function formatCurrency(value) {
		formattedNumber = Math.round((value + Number.EPSILON) * 100) / 100;
		return formattedNumber.toFixed(2);
	}

	// Actual tax computation
	// @param adjustedGrossSales: Adjusted Gross Sales which tax computation is based on.
	// @returns: Amount of tax to pay.
	function computeTax(adjustedGrossSales) {
		// Returns 0.00 adjusted gross sales is negative.
		if (adjustedGrossSales < 0) return "0.00";

		// Performs the computation if the adjusted gross sales is greater than the threshold of 2,000,00 in Philippine Peso
		if (adjustedGrossSales >= taxConfig.threshold) {
			const taxAmount =
				taxConfig.base +
				(adjustedGrossSales - taxConfig.threshold) * taxConfig.rate;
			return formatCurrency(taxAmount);
		}

		// Looks up for the tax amount based on the tax brackets.
		for (const [lowerLimit, upperLimit, taxAmount] of taxConfig.brackets) {
			if (
				adjustedGrossSales >= lowerLimit &&
				adjustedGrossSales < upperLimit
			)
				return formatCurrency(taxAmount);
		}
		return null;
	}

	// Syncs value of adjustedGrossSalesField to the changes of actualGrossSalesField
	function syncAdjustedGS() {
		const actualGrossSales = parseFloat(actualGrossSalesField.value);
		// Checks if actualGrossSales is a 0 or postive number.
		if (!Number.isFinite(actualGrossSales) && actualGrossSales < 0) {
			adjustedGrossSalesField.value = "0.00";
			taxAmountField.value = "0.00";
			return;
		}
		// Applies inTMC rule check
		const adjustedGrossSales = inTMCCheck.checked
			? actualGrossSales
			: actualGrossSales * 0.7;
		adjustedGrossSalesField.value = formatCurrency(adjustedGrossSales);
		syncTaxAmount();
	}

	// Syncs value of taxAmountField to the changes of adjustedGrossSalesField
	function syncTaxAmount() {
		const taxAmount = computeTax(adjustedGrossSalesField.value);
		taxAmountField.value = taxAmount;
	}

	inTMCCheck.addEventListener("change", syncAdjustedGS);
	actualGrossSalesField.addEventListener("input", syncAdjustedGS);

	// Loads content for new record
	function openNew() {
		recordForm.reset();
		clearAllErrorMessages();
		recordForm.action = recordForm.dataset.addAction;
		recordTitle.textContent = "Create New Tax Assessment";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save record</span>`;
		field.DateAssessed.value = new Date().toLocaleDateString("en-PH");
		syncAdjustedGS();
		recordModal.showModal();
	}

	// Loads modal_recordEntry.html with values of the existing record
	// @param recordIDButton: the button with the TaxRecord.Id of the record to be edited.
	// @returns: Returns the value of the following attributes: -action & -taxpayer to display the modal hooked to that record.
	function openEdit(recordIdButton) {
		const currentRecord = recordIdButton.dataset;
		recordForm.reset();
		clearAllErrorMessages();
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
		syncAdjustedGS();
		recordModal.showModal();
	}

	// Loads modal__recordDelte.html to delete record.
	// @param recordIDButton: the button with the TaxRecord.Id of the record to be deleted.
	// @returns: Returns the value of the following attributes: -action & -taxpayer to display the modal hooked to that record.
	function openDelete(recordIDButton) {
		deleteForm.reset();
		deleteForm.action = recordIDButton.dataset.action;
		deleteTaxpayer.textContent = recordIDButton.dataset.taxpayer;
		deleteModal.showModal();
	}

	// Hook functions to eventListeners for their respective buttons
	// For new records
	document.getElementById("NewRecordBtn").addEventListener("click", openNew);
	// Action buttons found in each row of the table in taxRecord.html
	// @param buttonType: type of button that is clicked.
	// @returns: the element of the specified class.
	document.addEventListener("click", (buttonType) => {
		const editBtn = buttonType.target.closest(".edit-record-btn");
		if (editBtn) return openEdit(editBtn);
		// Delete button for delete modal
		const deleteBtn = buttonType.target.closest(".delete-record-btn");
		if (deleteBtn) return openDelete(deleteBtn);
		// Close and Cancel buttons located at the header of both modals.
		const closeBtn = buttonType.target.closest("[data-close-modal]");
		if (closeBtn) closeBtn.closest("dialog").close();
	});

	// Prevents keys other than the navigation keys, some modifiers, numerals, and period(.).
	// @param key: Keycode to be whitelisted/allowed to be pressed while focused on the actualGrossSalesField
	actualGrossSalesField.addEventListener("keydown", (key) => {
		// Allows navigation, and modifier keys to be used.
		if (
			key.ctrlKey ||
			key.metaKey ||
			key.altKey ||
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
			].includes(key.key)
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

	// Dictionary of fields that needs to be validated
	const fieldsToValidate = [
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
			input: actualGrossSalesField,
			label: "Actual gross sales",
			test() {
				if (actualGrossSalesField.value.trim() === "")
					return "Actual Gross Sales field cannot be empty.";
				if (Number(actualGrossSalesField.value) < 0)
					return "Actual gross sales cannot be a negative amount.";
				return "";
			},
		},
	];

	// Display error message of all fields that are invalid.
	// This function must be called alongside displayErrorSummary() and must be called when saving new records or changes to existing records
	// @param field: required input field where the error mesage should appear.
	// @param message: message that should appear above the input field it's tied to.
	// @returns: The input field's HTML tag.
	// @returns: error message tied to the field with an invalid input.
	function displayFieldError(field, message) {
		const inputFields = document.getElementById(`${field.input.id}Error`);
		if (message) field.input.setAttribute("aria-invalid", "true");
		else field.input.removeAttribute("aria-invalid");
		if (!inputFields) return;

		if (message) {
			const icon = document.createElement("i");
			icon.className = "fa-solid fa-circle-exclamation";
			icon.setAttribute("aria-hidden", "true");
			inputFields.replaceChild(icon, " ", message); // adds the message and icon as child element
		} else inputFields.replaceChildren(); // removes any child elements from the input
		inputFields.hidden = !message; // Hides the input field if there is no message to show
	}

	// Display summary of invalid fields on top of the modal_recordEntry.html
	// This function must be called alongside displayFieldError() and must be called when saving new records or changes to existing records
	// @param error: List of all fields with an error/invalid input.
	// @return: Displays a list of all fields with an invalid input above the modal.
	function displayErrorSummary(errors) {
		if (!errorBox || !errorList) return;
		errorList.replaceChildren(
			...errors.map(({ field }) => {
				const item = document.createElement("li");
				const link = document.createElement("a");
				link.href = `#${field.input.id}`;
				link.textContent = field.label;
				item.append(link);
				return item;
			}),
		);
		errorBox.hidden = errors.length === 0;
	}

	// Calls both displayFieldError() and displayErrorSummary()
	function validateAll() {
		const errors = [];
		// @param field: element of fieldsToValidate array. Checks each existing field in displayed by the browser based on the array.
		// @return: calls displayFieldError() function to display error message.
		fieldsToValidate.forEach((field) => {
			const message = field.test();
			displayFieldError(field, message);
			if (message) errors.push({ check, message });
		});
		displayErrorSummary(errors);
		return errors;
	}

	// Checks if the user tries to save the form
	// false by default.
	let saveAttempt = false;

	// Resets all displayed error messages
	function clearAllErrorMessages() {
		saveAttempt = false;
		// @param field: Field where an error is currently showed.
		fieldsToValidate.forEach((field) => displayFieldError(field, ""));
		displayErrorSummary([]);
	}

	// Adds an event listener for all input fields in the modal if their inputs were changed. 
	fieldsToValidate.forEach(({ input }) => {
		["input", "change"].forEach((type) => {
			input.addEventListener(type, () => {
				// Checks all field if all inputs are valid
				if (saveAttempt) validateAll();
			});
		});
	});

	// Adds an event listener to recordForm to validate all input fields upon form submission.
	recordForm.addEventListener("submit", (event) => {
		saveAttempt = true;
		const errors = validateAll();
		if (errors.length) {
			event.preventDefault();
			errors[0].check.input.focus();
		}
	});

	// Adds an event listener for focusing the field with invalid input.
	errorList?.addEventListener("click", (event) => {
		const link = event.target.closest("a");
		if (!link) return;
		event.preventDefault();
		document.getElementById(link.hash.slice(1))?.focus();
	});
})();
