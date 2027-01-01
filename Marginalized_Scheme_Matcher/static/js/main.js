let currentLang = localStorage.getItem("lang") || "en";

function applyLanguage(lang) {
    document.querySelectorAll("[data-en]").forEach(el => {
        el.textContent = el.getAttribute(`data-${lang}`);
    });
}

function toggleLanguage() {
    currentLang = currentLang === "en" ? "ta" : "en";
    localStorage.setItem("lang", currentLang);
    applyLanguage(currentLang);
}

document.addEventListener("DOMContentLoaded", () => {
    applyLanguage(currentLang);
});
