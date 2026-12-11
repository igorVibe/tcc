const ACCOUNT_MODE_API_URL = "http://127.0.0.1:8000";

function getUsernameFromAccessToken(token) {
    try {
        const payload = token.split(".")[1];
        const base64 = payload
            .replace(/-/g, "+")
            .replace(/_/g, "/")
            .padEnd(Math.ceil(payload.length / 4) * 4, "=");
        const claims = JSON.parse(atob(base64));
        return typeof claims.username === "string" ? claims.username : null;
    } catch (error) {
        console.error("Não foi possível ler a identificação do token.", error);
        return null;
    }
}

function atualizarIdentificacaoDaConta(username) {
    const displayName = username === "tcc26" ? "TCC" : username === "Igor" ? "Igor" : null;
    if (!displayName) {
        return;
    }

    const accountName = document.querySelector(".sidebar-account .account-details strong");
    const accountRole = document.querySelector(".sidebar-account .account-details span");
    const accountAvatar = document.querySelector(".sidebar-account .account-avatar");
    const accountContainer = document.querySelector(".sidebar-account");

    if (accountName) {
        accountName.textContent = displayName;
    }
    if (accountRole && username === "tcc26") {
        accountRole.textContent = "Demonstração visual";
    }
    if (accountAvatar) {
        accountAvatar.textContent = username.charAt(0).toUpperCase();
    }
    if (accountContainer) {
        accountContainer.setAttribute("aria-label", `Conta: ${displayName}`);
    }
}

window.roverAccountMode = (async () => {
    const token = localStorage.getItem("access_token");
    if (!token) {
        window.location.href = "login.html";
        throw new Error("É necessário entrar para carregar o modo da conta.");
    }

    const tokenUsername = getUsernameFromAccessToken(token);
    if (!tokenUsername) {
        throw new Error("O token não contém uma identificação de usuário válida.");
    }

    if (tokenUsername !== "tcc26") {
        atualizarIdentificacaoDaConta(tokenUsername);
        return { username: tokenUsername, demoMode: false };
    }

    const response = await fetch(`${ACCOUNT_MODE_API_URL}/api/account-mode/`, {
        headers: {
            "Authorization": `Bearer ${token}`
        }
    });

    if (response.status === 401) {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        window.location.href = "login.html";
        throw new Error("A sessão expirou. Entre novamente.");
    }
    if (!response.ok) {
        throw new Error(`Não foi possível confirmar a conta (HTTP ${response.status}).`);
    }

    const account = await response.json();
    if (account.username !== "tcc26" || account.demo_mode !== true) {
        throw new Error("A API não confirmou o modo demonstrativo da conta.");
    }

    document.body.classList.add("demo-mode");
    atualizarIdentificacaoDaConta(account.username);
    return { username: account.username, demoMode: true };
})();

window.addDemoBanner = function (main, description) {
    if (!main || main.querySelector(".demo-mode-banner")) {
        return;
    }

    const banner = document.createElement("aside");
    banner.className = "demo-mode-banner";
    banner.setAttribute("role", "note");

    const title = document.createElement("strong");
    title.textContent = "Demonstração visual — sem leituras exibidas";

    const detail = document.createElement("p");
    detail.textContent = description;

    banner.append(title, detail);
    main.prepend(banner);
};

window.addDemoExplanation = function (container, text) {
    if (!container) {
        return;
    }

    const existing = container.querySelector(".demo-explanation");
    if (existing) {
        existing.textContent = text;
        return;
    }

    const explanation = document.createElement("p");
    explanation.className = "demo-explanation";
    explanation.textContent = text;
    container.appendChild(explanation);
};
