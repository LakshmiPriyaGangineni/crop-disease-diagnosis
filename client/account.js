import { createAuthClient } from "@neon/auth";

const accountButton = document.getElementById("accountButton");
const supplierButton = document.getElementById("supplierButton");
const modal = document.createElement("dialog");
modal.className = "account-modal";
modal.setAttribute("aria-labelledby", "modalTitle");
modal.innerHTML = `
    <div class="modal-header">
        <h2 id="modalTitle"></h2>
        <button id="closeAccount" data-i18n-label="account.close" type="button">×</button>
    </div>
    <div id="panel"></div>
    <p role="status"></p>`;
document.body.append(modal);
const panel = modal.querySelector("#panel");
const feedback = modal.querySelector("[role=status]");
const title = modal.querySelector("h2");
let client;
let user;
let wantsShop = false;
let setupIssue;

function label(element, key) {
    element.dataset.i18n = key;
    element.textContent = t(key);
}

function show(key, markup) {
    label(title, key);
    feedback.textContent = "";
    panel.innerHTML = markup;
    applyTranslations(getCurrentLanguage(), modal);
    if (!modal.open) modal.showModal();
    panel.querySelector("input, button")?.focus();
}

function status(key) {
    feedback.textContent = key ? t(key) : "";
    feedback.classList.toggle("success", key === "supplier.saved");
}

function updateUser(value) {
    user = value;
    label(accountButton.querySelector("span"), user ? "account.profile" : "account.login");
}

async function init() {
    if (location.protocol === "file:") return;
    const response = await fetch("/api/auth/config", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("Missing Flask API");
    const config = await response.json();
    if (!config.url) {
        setupIssue = "configuration";
        return;
    }
    client = createAuthClient(config.url);
}

function setupHelp() {
    const serverMissing = setupIssue !== "configuration";
    const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
    show("account.login", '<p data-i18n="account.unavailable"></p>');
    if (location.protocol === "file:" || (serverMissing && isLocal)) {
        title.textContent = "Sign in";
        panel.querySelector("p").textContent = "Start CropCure with python app.py, then open the app here.";
        panel.insertAdjacentHTML("beforeend", '<a class="action" href="http://localhost:5000/">http://localhost:5000/</a>');
    } else if (!serverMissing && isLocal) {
        panel.insertAdjacentHTML("beforeend", "<code>.env → NEON_AUTH_BASE_URL</code>");
    }
    if (location.protocol !== "file:") {
        const retry = document.createElement("button");
        retry.className = "action";
        label(retry, "common.retry");
        retry.onclick = () => location.reload();
        panel.append(retry);
    }
}

function signIn(register = false) {
    const action = register ? "account.signup" : "account.login";
    show(action, `
        ${wantsShop ? '<p data-i18n="supplier.signin"></p>' : ""}
        <form class="account-form">
            ${register ? '<label><span data-i18n="account.name"></span><input name="name" required maxlength="100" autocomplete="name"></label>' : ""}
            <label><span data-i18n="account.email"></span><input name="email" type="email" autocomplete="email" required></label>
            <label><span data-i18n="account.password"></span>
                <input name="password" type="password" minlength="8" maxlength="128" required autocomplete="${register ? 'new' : 'current'}-password">
                ${register ? '<small data-i18n="account.min"></small>' : ""}
            </label>
            <button class="action" data-i18n="${action}"></button>
        </form>
        <button class="action outline" id="google" data-i18n="account.google"></button>
        <button class="link" id="switchAuth" data-i18n="${register ? "account.login" : "account.signup"}"></button>`);
    panel.querySelector("#switchAuth").onclick = () => signIn(!register);
    panel.querySelector("#google").onclick = () => run(async () => {
        const callbackURL = new URL(location.pathname, location.origin);
        if (wantsShop) callbackURL.searchParams.set("supplier", "1");
        const result = await client.signIn.social({provider: "google", callbackURL: callbackURL.href});
        if (result.error) throw result.error;
    }, "account.error");
    panel.querySelector("form").onsubmit = event => {
        event.preventDefault();
        const details = Object.fromEntries(new FormData(event.target));
        run(async () => {
            const result = register ? await client.signUp.email(details) : await client.signIn.email(details);
            if (result.error) throw result.error;
            if (register && !result.data.token) return verify(details.email);
            await signedIn(result.data.user);
        }, register ? "account.failed" : "account.error");
    };
}

function verify(email) {
    show("account.confirm", `<form class="account-form">
        <label><span data-i18n="account.verify"></span><input name="otp" required autocomplete="one-time-code" inputmode="numeric"></label>
        <button class="action" data-i18n="account.confirm"></button></form>`);
    panel.querySelector("form").onsubmit = event => {
        event.preventDefault();
        const otp = event.target.elements.otp.value;
        run(async () => {
            const result = await client.emailOtp.verifyEmail({email, otp});
            if (result.error) return status("account.failed");
            const session = await client.getSession();
            if (session.data?.user) await signedIn(session.data.user);
            else signIn();
        }, "account.failed");
    };
}

async function signedIn(account) {
    updateUser(account);
    if (wantsShop) await shop();
    else modal.close();
}

async function run(task, invalid = "account.unavailable") {
    const buttons = panel.querySelectorAll("button");
    buttons.forEach(button => button.disabled = true);
    status("");
    try {
        await task();
    } catch (error) {
        // Neon can throw an HTTP error or return it in the response.
        const code = error?.status ?? error?.error?.status;
        status([400, 401, 403, 409, 422].includes(code) ? invalid : "account.unavailable");
    } finally {
        buttons.forEach(button => button.disabled = false);
    }
}

function profile() {
    show("account.profile", `
        <p dir="auto"></p>
        <button class="action" id="myShop" data-i18n="supplier.edit"></button>
        <button class="link" id="logout" data-i18n="account.logout"></button>`);
    panel.querySelector("p").textContent = user.email;
    panel.querySelector("#myShop").onclick = openShop;
    panel.querySelector("#logout").onclick = () => run(async () => {
        const { error } = await client.signOut();
        if (error) throw new Error();
        updateUser(null);
        modal.close();
    });
}

async function shopRequest(data) {
    const result = await client.token();
    if (!result.data?.token) {
        updateUser(null);
        signIn();
        return;
    }
    const response = await fetch("/api/suppliers/me", {
        method: data ? "PUT" : "GET",
        headers: { Authorization: "Bearer " + result.data.token, "Content-Type": "application/json" },
        body: data ? JSON.stringify(data) : undefined
    });
    if (response.status === 401) {
        updateUser(null);
        signIn();
        return;
    }
    if (response.status === 400) return status("supplier.invalid");
    if (!response.ok) throw new Error();
    return response.json();
}

async function shop() {
    show("supplier.title", '<p data-i18n="common.loading"></p>');
    const result = await shopRequest();
    if (!result || !modal.open) return;
    const fields = {
        store: 'autocomplete="organization" minlength="2" maxlength="100"',
        phone: 'type="tel" pattern="[6-9][0-9]{9}" placeholder="9876543210" autocomplete="tel-national"',
        address: 'autocomplete="street-address" minlength="3" maxlength="200"',
        city: 'autocomplete="address-level2" minlength="2" maxlength="80"',
        state: 'autocomplete="address-level1" minlength="2" maxlength="80"',
        pin: 'inputmode="numeric" pattern="[1-9][0-9]{5}" placeholder="500001" autocomplete="postal-code"'
    };
    show(result.shop ? "supplier.edit" : "supplier.title", `
        <form class="account-form shop-form">
            ${Object.entries(fields).map(([key, attrs]) => `
                <label><span data-i18n="supplier.${key}"></span>
                <input name="${key}" ${attrs} required></label>`).join("")}
            <label class="consent"><input name="published" type="checkbox"><span data-i18n="supplier.consent"></span></label>
            <button class="action" data-i18n="supplier.save"></button>
        </form>`);
    const form = panel.querySelector("form");
    if (result.shop) {
        for (const key of Object.keys(fields)) form.elements[key].value = result.shop[key];
        form.elements.published.checked = result.shop.published;
    }
    form.oninput = () => status("");
    form.onsubmit = event => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(form));
        data.published = form.elements.published.checked;
        run(async () => {
            if (await shopRequest(data)) {
                label(title, "supplier.edit");
                status("supplier.saved");
                window.dispatchEvent(new Event("supplierSaved"));
            }
        });
    };
}

// A slow or failed session lookup must never disable the two sign-in methods.
const ready = init().catch(() => { setupIssue = "server"; });
ready.then(async () => {
    if (!client) return;
    const {data} = await client.getSession();
    await window.languagesReady;
    if (!data?.user || user) return;
    updateUser(data.user);
    if (modal.open && panel.querySelector("#google:enabled")) openAccount(wantsShop);
}).catch(() => { /* No restored session. Interactive sign-in remains available. */ });

async function openAccount(supplier = false) {
    wantsShop = supplier;
    if (location.protocol === "file:") return setupHelp();
    show(supplier ? "supplier.title" : "account.login", '<p data-i18n="common.loading"></p>');
    await ready;
    if (!modal.open) return;
    if (!client) return setupHelp();
    if (!user) return signIn();
    if (wantsShop) return run(shop);
    profile();
}
function openShop() { return openAccount(true); }
if (supplierButton) supplierButton.onclick = openShop;
accountButton.onclick = () => openAccount();
modal.querySelector("#closeAccount").onclick = () => modal.close();
modal.addEventListener("close", () => panel.replaceChildren());
const landing = new URL(location.href);
if (landing.searchParams.get("supplier") === "1") {
    landing.searchParams.delete("supplier");
    history.replaceState(null, "", landing);
    openShop();
}
