// Reports page: pick a report, press Generate to preview it, then save it as .xlsx.
// Nothing is generated on page load or when an option changes; only the Generate button does it.
// All numbers come from the server (route.py); this file only displays them.
(() => {
    const root = document.getElementById("reportsApp");
    if (!root) return;

    const config = JSON.parse(document.getElementById("reportsConfig").textContent);

    const typeSelect = document.getElementById("reportType");
    // Each option a report can ask for: its wrapper (shown or hidden) and its input
    const options = {
        year: { wrapper: document.getElementById("yearField"), input: document.getElementById("reportYear") },
        quarter: { wrapper: document.getElementById("quarterField"), input: document.getElementById("reportQuarter") },
        month: { wrapper: document.getElementById("monthField"), input: document.getElementById("reportMonth") },
    };
    const generateButton = document.getElementById("generateReportBtn");
    const saveButton = document.getElementById("saveReportBtn");

    const titleEl = document.getElementById("reportTitle");
    const scopeEl = document.getElementById("reportScope");
    const table = document.getElementById("reportTable");
    const message = document.getElementById("reportMessage");

    const moneyFormat = new Intl.NumberFormat("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    // The options of the report currently on screen. Save as .xlsx uses these, not whatever
    // the selectors say now, so the file always matches the preview.
    let generatedParams = null;

    // Start on the current year, quarter and month
    const now = new Date();
    options.year.input.value = now.getFullYear();
    options.quarter.input.value = Math.floor(now.getMonth() / 3) + 1;
    options.month.input.value = now.getMonth() + 1;

    // Only show the inputs the selected report needs
    function applyReportType() {
        const needed = config.reports[typeSelect.value].filters;
        Object.entries(options).forEach(([name, option]) => {
            option.wrapper.hidden = !needed.includes(name);
        });
    }

    // True if every visible input is valid; otherwise shows the browser's own message on the first bad one
    function visibleInputsValid() {
        const needed = config.reports[typeSelect.value].filters;
        return needed.every((name) => options[name].input.reportValidity());
    }

    // The query string for the selected report, shared by the preview and the download
    function selectedParams() {
        const params = new URLSearchParams({ type: typeSelect.value });
        config.reports[typeSelect.value].filters.forEach((name) => {
            params.set(name, options[name].input.value);
        });
        return params.toString();
    }

    function cell(tag, text, type) {
        const el = document.createElement(tag);
        el.textContent = text; // textContent, so record data is never treated as HTML
        if (type === "money") el.className = "num";
        return el;
    }

    function showMessage(text) {
        table.hidden = true;
        message.textContent = text;
        saveButton.disabled = true;
        generatedParams = null;
    }

    function render(report, params) {
        titleEl.textContent = report.title;
        const noun = report.count === 1 ? "record" : "records";
        scopeEl.textContent = `${report.scope}, ${report.count} ${noun}`;

        if (report.rows.length === 0) {
            showMessage(report.type === "all" ? "No records yet." : `No records found for ${report.scope}.`);
            return;
        }

        const head = document.createElement("tr");
        report.columns.forEach((col) => head.append(cell("th", col.header, col.type)));
        table.tHead.replaceChildren(head);

        const rows = report.rows.map((row) => {
            const tr = document.createElement("tr");
            report.columns.forEach((col) => {
                const value = col.type === "money" ? "₱ " + moneyFormat.format(row[col.key]) : row[col.key];
                tr.append(cell("td", value, col.type));
            });
            return tr;
        });
        table.tBodies[0].replaceChildren(...rows);

        // Total row: a label in the first column, sums under the money columns
        const totals = document.createElement("tr");
        report.columns.forEach((col, i) => {
            let text = "";
            if (i === 0) text = "Total";
            else if (col.type === "money") text = "₱ " + moneyFormat.format(report.totals[col.key]);
            totals.append(cell("td", text, col.type));
        });
        table.tFoot.replaceChildren(totals);

        message.textContent = "";
        table.hidden = false;
        generatedParams = params;
        saveButton.disabled = false;
    }

    async function generate() {
        if (!visibleInputsValid()) return;

        const params = selectedParams();
        generateButton.disabled = true;
        saveButton.disabled = true;
        message.textContent = "Generating report...";
        table.hidden = true;
        try {
            const response = await fetch(`${root.dataset.dataUrl}?${params}`, {
                headers: { Accept: "application/json" },
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            render(await response.json(), params);
        } catch (error) {
            showMessage("The report could not be generated. Check the options and try again.");
        } finally {
            generateButton.disabled = false;
        }
    }

    typeSelect.addEventListener("change", applyReportType); // only changes the inputs, never generates
    generateButton.addEventListener("click", generate);
    options.year.input.addEventListener("keydown", (event) => {
        if (event.key === "Enter") generate();
    });

    saveButton.addEventListener("click", () => {
        if (generatedParams) window.location.href = `${root.dataset.exportUrl}?${generatedParams}`;
    });

    applyReportType();
})();