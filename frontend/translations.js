// Load only English and the selected language. Never discard the last working locale.
const TRANSLATIONS = {};
let activeLanguage = "en";
let languages = [];
let languageRequest = 0;

function getCurrentLanguage() {
    return activeLanguage;
}

function t(path, lang = activeLanguage) {
    const [group, key] = path.split(".");
    return TRANSLATIONS[lang]?.[group]?.[key] ?? TRANSLATIONS.en?.[group]?.[key] ?? path;
}

function translateCrop(name, lang = activeLanguage) {
    return TRANSLATIONS[lang]?.crops?.[name] || name || "";
}

function translateDisease(name, lang = activeLanguage) {
    const key = String(name || "").trim().replaceAll(" ", "_");
    return TRANSLATIONS[lang]?.diseases?.[key] || key.replaceAll("_", " ");
}

function applyTranslations(lang = activeLanguage, root = document) {
    for (const element of root.querySelectorAll("[data-i18n]")) {
        const key = element.dataset.i18n;
        const value = t(key, lang);
        if (key === "nav.brand" && value.endsWith(" AI")) {
            const suffix = document.createElement("b");
            suffix.textContent = "AI";
            element.replaceChildren(value.slice(0, -2), suffix);
        } else {
            element.textContent = value;
        }
    }
    for (const element of root.querySelectorAll("[data-i18n-placeholder]")) {
        element.placeholder = t(element.dataset.i18nPlaceholder, lang);
    }
    for (const element of root.querySelectorAll("[data-i18n-label]")) {
        element.setAttribute("aria-label", t(element.dataset.i18nLabel, lang));
    }
}

async function readCatalog(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error("Language file unavailable");
    return response.json();
}

async function setLanguage(code) {
    const request = ++languageRequest;
    const selected = languages.find(item => item.code === code) || languages[0];
    const selector = document.getElementById("languageSelector");
    try {
        TRANSLATIONS[selected.code] ??= await readCatalog('/locales/' + selected.code + '.json');
    } catch {
        if (request === languageRequest) selector.value = activeLanguage;
        return;
    }
    if (request !== languageRequest) return;
    activeLanguage = selected.code;
    document.documentElement.lang = activeLanguage;
    document.documentElement.dir = selected.rtl ? "rtl" : "ltr";
    selector.value = activeLanguage;
    const option = selector.selectedOptions[0];
    option.textContent = selected.native_name;
    selector.title = selected.name;
    try { localStorage.setItem("cropcure_lang", activeLanguage); } catch {}
    applyTranslations();
    window.dispatchEvent(new CustomEvent("cropcureLanguageChanged", {detail: {lang: activeLanguage}}));
}

async function initLanguages() {
    const select = document.getElementById("languageSelector");
    languages = await readCatalog("/languages.json");
    select.replaceChildren(...languages.map(({code, native_name, name}) =>
        new Option(code === "en" ? name : native_name + " · " + name, code)
    ));
    select.addEventListener("change", () => {
        const previous = languages.find(item => item.code === activeLanguage);
        if (previous && activeLanguage !== "en") {
            select.querySelector('option[value="' + activeLanguage + '"]').textContent =
                previous.native_name + " · " + previous.name;
        }
        setLanguage(select.value);
    });
    let saved;
    try { saved = localStorage.getItem("cropcure_lang"); } catch {}
    TRANSLATIONS.en = await readCatalog("/locales/en.json");
    applyTranslations();
    await setLanguage(saved);
}

if (typeof module !== "undefined" && module.exports) {
    languages = require("./languages.json");
    for (const {code} of languages) TRANSLATIONS[code] = require("./locales/" + code + ".json");
    module.exports = { TRANSLATIONS, getCurrentLanguage, t, translateCrop, translateDisease };
} else {
    window.languagesReady = initLanguages();
}
