// Order of Payment page: opens the print dialog once the header and footer images have loaded.
// Add ?autoprint=0 to the address to look at the page without it.
(() => {
	const printButton = document.getElementById("printBtn");
	const closeLink = document.getElementById("closeBtn");

	printButton?.addEventListener("click", () => window.print());

	// Close this tab. A browser only allows that for tabs it opened itself,
	// so if it refuses, go back to the records page instead.
	closeLink?.addEventListener("click", (event) => {
		event.preventDefault();
		window.close();
		setTimeout(() => {
			window.location.href = closeLink.href;
		}, 200);
	});

	if (new URLSearchParams(window.location.search).get("autoprint") === "0") return;

	// The two images are large, so wait until they are ready; otherwise the preview would show them blank.
	// If one of them fails to load, print anyway.
	Promise.all([...document.images].map((img) => img.decode().catch(() => {}))).then(() => window.print());
})();