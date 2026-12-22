// Order of Payment page: opens the print dialog once the header and footer images have loaded.
(() => {
	// Controls located on top of the page.
	const printButton = document.getElementById("printBtn");
	const closeBtn = document.getElementById("closeBtn");

	printButton.addEventListener("click", () => window.print());

	// Close button to close the tab
	closeBtn.addEventListener("click", (event) => window.close());

	if (new URLSearchParams(window.location.search).get("autoprint") === "0")
		return;

	// Ensures that the header and footer elements are fully loaded before rendering.
	Promise.all(
		[...document.images].map((img) => img.decode().catch(() => {})),
	).then(() => window.print());
})();
