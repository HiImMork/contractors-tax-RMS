// Search and filters for the tax records table.
// They work on the rows already on the page, so results update as you type and the server isn't involved.
(() => {
    const bar = document.getElementById("recordFilters");
    if (!bar) return; // no records yet, so no filter bar

    const nameInput = document.getElementById("filterName");
    const typeSelect = document.getElementById("filterType");
    const insideBox = document.getElementById("filterInside");
    const outsideBox = document.getElementById("filterOutside");
    const fromInput = document.getElementById("filterFrom");
    const toInput = document.getElementById("filterTo");
    const clearButton = document.getElementById("clearFiltersBtn");
    const countEl = document.getElementById("recordCount");
    const noMatchRow = document.getElementById("noMatchRow");
    const noMatchText = document.getElementById("noMatchText");

    const NO_MATCH_DEFAULT = noMatchText.textContent;
    const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

    // Lowercase and drop accents, so "pena" finds "Peña" and "JOSE" finds "José"
    const normalize = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

    // Read each row's values once, from the data-* attributes set in taxRecord.html
    const records = [...document.querySelectorAll("tr[data-record]")].map((row) => ({
        row,
        name: normalize(row.dataset.name),
        type: row.dataset.type,
        date: row.dataset.date, // YYYY-MM-DD
        inTmc: row.dataset.inTmc === "1",
    }));
    const total = records.length;

    // Records saved before Type of Tax became a fixed list may have other values: add them to the dropdown too
    const knownTypes = new Set([...typeSelect.options].map((option) => option.value));
    [...new Set(records.map((rec) => rec.type))]
        .filter((type) => type && !knownTypes.has(type))
        .sort()
        .forEach((type) => typeSelect.append(new Option(type, type)));

    function readFilters() {
        return {
            terms: normalize(nameInput.value).split(/\s+/).filter(Boolean),
            type: typeSelect.value,
            inside: insideBox.checked,
            outside: outsideBox.checked,
            from: fromInput.value, // "" until a complete date is entered
            to: toInput.value,
        };
    }

    function isDefault(f) {
        return !f.terms.length && !f.type && f.inside && f.outside && !f.from && !f.to;
    }

    function matches(rec, f) {
        // Every word typed must appear somewhere in the name, in any order
        if (f.terms.some((term) => !rec.name.includes(term))) return false;
        if (f.type && rec.type !== f.type) return false;
        if (rec.inTmc ? !f.inside : !f.outside) return false;
        if (f.from || f.to) {
            if (!ISO_DATE.test(rec.date)) return false; // can't place a malformed date in a range
            if (f.from && rec.date < f.from) return false; // YYYY-MM-DD sorts correctly as text
            if (f.to && rec.date > f.to) return false;
        }
        return true;
    }

    function strong(text) {
        const b = document.createElement("b");
        const u = document.createElement("u");
        u.textContent = text;
        b.append(u);
        return b;
    }

    function updateCount(shown, filtering) {
        if (filtering) countEl.replaceChildren("Showing ", strong(shown), " of ", strong(total), " Records.");
        else countEl.replaceChildren("Showing all ", strong(total), " Records.");
    }

    function apply() {
        const f = readFilters();
        const filtering = !isDefault(f);

        let shown = 0;
        records.forEach((rec) => {
            const visible = matches(rec, f);
            rec.row.hidden = !visible;
            if (visible) shown++;
        });

        noMatchRow.hidden = shown !== 0;
        if (f.from && f.to && f.from > f.to) noMatchText.textContent = "The From date is after the To date.";
        else if (!f.inside && !f.outside) noMatchText.textContent = "Both TMC options are unchecked.";
        else noMatchText.textContent = NO_MATCH_DEFAULT;

        // Stop the date pickers from offering an end date before the start date
        toInput.min = f.from;
        fromInput.max = f.to;

        clearButton.disabled = !filtering;
        updateCount(shown, filtering);
    }

    function clearFilters() {
        nameInput.value = "";
        typeSelect.value = "";
        insideBox.checked = true;
        outsideBox.checked = true;
        fromInput.value = "";
        toInput.value = "";
        apply();
        nameInput.focus();
    }

    bar.addEventListener("input", apply);
    bar.addEventListener("change", apply);
    clearButton.addEventListener("click", clearFilters);

    // Also when the browser restores form values after going back to this page
    window.addEventListener("pageshow", apply);
    apply();
})();