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

	const taxConfig = JSON.parse(
		document.getElementById("taxConfig").textContent,
	);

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
			const tax =
				taxConfig.base + (gross - taxConfig.threshold) * taxConfig.rate;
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
		taxField.value =
			tax === null
				? ""
				: tax.toLocaleString("en-PH", {
						minimumFractionDigits: 2,
						maximumFractionDigits: 2,
					});
	}

	field.InTMC.addEventListener("change", syncAdjusted);
	field.ActGrossSales.addEventListener("input", syncAdjusted);

	// Add: blank form, posts to the add route, date defaults to today
	function openAdd() {
		recordForm.reset();
		clearErrors();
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
		clearErrors();
		recordForm.action = d.action;
		recordTitle.textContent = "Edit record";
		recordSubmit.innerHTML = `<i class="fa-regular fa-floppy-disk"></i>
        <span class="text">Save Changes</span>`;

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

	// Only digits, period and comma can be typed into actual gross sales
	const actualInput = field.ActGrossSales;

	actualInput.addEventListener("keydown", (event) => {
		// Allow navigation, editing, and shortcut keys
		if (
			event.ctrlKey ||
			event.metaKey ||
			event.altKey ||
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
			].includes(event.key)
		) {
			return;
		}

		// Allow digits, period, and comma only
		if (!/^[0-9.,]$/.test(event.key)) {
			event.preventDefault();
		}
	});

	actualInput.addEventListener("input", () => {
		const cleaned = actualInput.value.replace(/[^0-9.,]/g, "");
		if (actualInput.value !== cleaned) {
			actualInput.value = cleaned;
		}
	});

	// ---- Validation messages ----
	// The form has `novalidate`, so the browser's own check (which only focuses the first
	// empty field) is replaced by this one. When Save is pressed with problems, every one of
	// them is listed at the top of the modal and shown under its own field, and the first
	// field gets the focus. The server still checks everything again on save.
	const errorBox = document.getElementById("recordErrors");
	const errorList = document.getElementById("recordErrorList");

	// Decimal places allowed in actual gross sales, read from the box's own step:
	// step="1" means whole pesos, step="0.01" means centavos.
	const stepText = actualInput.getAttribute("step") || "1";
	const amountDecimals = stepText === "any" ? 2 : (stepText.split(".")[1] || "").length;

	// Each check returns a message saying what is wrong, or "" when the field is fine
	const checks = [
		{
			input: field.TaxpayerName,
			label: "Taxpayer's name",
			test() {
				return field.TaxpayerName.value.trim() ? "" : "Enter the taxpayer's name.";
			},
		},
		{
			input: field.DateAssessed,
			label: "Date assessed",
			test() {
				const input = field.DateAssessed;
				if (input.validity.badInput) return "Enter a complete date: month, day and year.";
				if (!input.value) return "Enter the date assessed.";
				const year = Number(input.value.split("-")[0]);
				if (year < 1900 || year > 9999) return "Enter a year between 1900 and 9999.";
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
			input: actualInput,
			label: "Actual gross sales",
			test() {
				if (actualInput.validity.badInput) {
					return "Use digits and a decimal point only, with no commas or letters.";
				}
				if (actualInput.value.trim() === "") return "Enter the actual gross sales.";
				const amount = Number(actualInput.value);
				if (!Number.isFinite(amount)) return "Enter a valid amount.";
				if (amount < 0) return "Actual gross sales can't be negative.";
				const scaled = amount * 10 ** amountDecimals;
				if (Math.abs(scaled - Math.round(scaled)) > 1e-7) {
					return amountDecimals === 0
						? "Enter a whole number of pesos, without centavos."
						: `Use at most ${amountDecimals} decimal place${amountDecimals === 1 ? "" : "s"}.`;
				}
				return "";
			},
		},
	];

	// Shows (or clears) the message under one field and marks the field as invalid
	function showFieldError(check, message) {
		const el = document.getElementById(`${check.input.id}Error`);
		if (message) check.input.setAttribute("aria-invalid", "true");
		else check.input.removeAttribute("aria-invalid");
		if (!el) return;

		if (message) {
			const icon = document.createElement("i");
			icon.className = "fa-solid fa-circle-exclamation";
			icon.setAttribute("aria-hidden", "true");
			el.replaceChildren(icon, " ", message);
		} else {
			el.replaceChildren();
		}
		el.hidden = !message;
	}

	// The list at the top of the modal: just the names of the fields to fix, each linking to its field.
	// What is wrong with each one is written under the field itself.
	function showSummary(problems) {
		if (!errorBox || !errorList) return;
		errorList.replaceChildren(
			...problems.map(({ check }) => {
				const item = document.createElement("li");
				const link = document.createElement("a");
				link.href = `#${check.input.id}`;
				link.textContent = check.label;
				item.append(link);
				return item;
			}),
		);
		errorBox.hidden = problems.length === 0;
	}

	function validateAll() {
		const problems = [];
		checks.forEach((check) => {
			const message = check.test();
			showFieldError(check, message);
			if (message) problems.push({ check, message });
		});
		showSummary(problems);
		return problems;
	}

	// Don't nag while the user is still filling the form in for the first time;
	// after a failed Save, re-check on every change so messages disappear as things are fixed.
	let triedToSave = false;

	function clearErrors() {
		triedToSave = false;
		checks.forEach((check) => showFieldError(check, ""));
		showSummary([]);
	}

	checks.forEach(({ input }) => {
		["input", "change"].forEach((type) => {
			input.addEventListener(type, () => {
				if (triedToSave) validateAll();
			});
		});
	});

	recordForm.addEventListener("submit", (event) => {
		triedToSave = true;
		const problems = validateAll();
		if (problems.length) {
			event.preventDefault();
			problems[0].check.input.focus();
		}
	});

	// A link in the list jumps to the field that needs fixing
	errorList?.addEventListener("click", (event) => {
		const link = event.target.closest("a");
		if (!link) return;
		event.preventDefault();
		document.getElementById(link.hash.slice(1))?.focus();
	});
})();