// Страница не использует innerHTML: весь текст из API вставляется через textContent (см. el()).
"use strict";

const app = document.getElementById("app");
const authBox = document.getElementById("auth");
const notice = document.getElementById("notice");

// Токен хранится только в памяти страницы, не в localStorage. После перезагрузки нужно войти снова.
let token = null;
let me = null;
let listQuery = "";

function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
        if (key === "className") node.className = value;
        else if (key === "onclick") node.addEventListener("click", value);
        else if (key === "onsubmit") node.addEventListener("submit", value);
        else if (key === "value") node.value = value;
        else node.setAttribute(key, value);
    }
    for (const child of children) {
        if (child === null || child === undefined || child === false) continue;
        node.append(typeof child === "object" ? child : String(child));
    }
    return node;
}

function showNotice(text, kind = "error") {
    notice.textContent = text;
    notice.className = kind;
}

const STATUS_TEXT = {
    400: "Проверьте данные",
    401: "Нужно войти",
    403: "Это не ваша запись",
    404: "Не найдено",
    409: "Уже есть",
    429: "Слишком много попыток, подождите минуту",
};

async function api(method, path, body) {
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (token) headers["Authorization"] = "Bearer " + token;

    const response = await fetch(path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (response.status === 204) return null;

    let data = null;
    try {
        data = await response.json();
    } catch (e) {
        data = null;
    }
    if (!response.ok) {
        const prefix = STATUS_TEXT[response.status] || "Ошибка " + response.status;
        const serverText = data && data.error ? ": " + data.error : "";
        const field = data && data.field ? " (поле «" + data.field + "»)" : "";
        throw new Error(prefix + serverText + field);
    }
    return data;
}

// ---------- Вход ----------

function renderAuth() {
    if (me) {
        authBox.replaceChildren(
            el("span", {}, "Вы вошли как " + me.username),
            el("button", { className: "secondary", onclick: logout }, "Выйти"),
        );
        return;
    }
    authBox.replaceChildren(
        el("form", { onsubmit: (e) => { e.preventDefault(); login(); } },
            el("input", { id: "login-user", placeholder: "логин", autocomplete: "username" }),
            el("input", { id: "login-pass", type: "password", placeholder: "пароль", autocomplete: "current-password" }),
            el("button", { type: "submit", className: "primary" }, "Войти"),
            el("button", { type: "button", className: "secondary", onclick: register }, "Регистрация"),
        ),
    );
}

async function login() {
    const username = document.getElementById("login-user").value.trim();
    const password = document.getElementById("login-pass").value;
    try {
        const data = await api("POST", "/auth/login", { username, password });
        token = data.access_token;
        me = await api("GET", "/auth/me");
        renderAuth();
        showNotice("Вход выполнен", "ok");
        route();
    } catch (e) {
        showNotice(e.message);
    }
}

async function register() {
    const username = document.getElementById("login-user").value.trim();
    const password = document.getElementById("login-pass").value;
    try {
        await api("POST", "/auth/register", { username, password });
    } catch (e) {
        showNotice(e.message);
        return;
    }
    await login();
}

function logout() {
    token = null;
    me = null;
    renderAuth();
    showNotice("Вы вышли", "ok");
    route();
}

function canEdit(playlist) {
    return me !== null && (me.role === "admin" || playlist.owner_id === me.id);
}

// ---------- Список плейлистов ----------

function createForm() {
    return el("form", {
        className: "card",
        onsubmit: async (e) => {
            e.preventDefault();
            const name = document.getElementById("new-name").value.trim();
            const author = document.getElementById("new-author").value.trim() || me.username;
            try {
                const created = await api("POST", "/api/playlists", { name, author });
                showNotice("Плейлист создан", "ok");
                location.hash = "#/playlist/" + created.id;
            } catch (err) {
                showNotice(err.message);
            }
        },
    },
        el("h3", {}, "Новый плейлист"),
        el("input", { id: "new-name", placeholder: "название" }),
        el("input", { id: "new-author", placeholder: "автор (по умолчанию вы)" }),
        el("button", { type: "submit", className: "primary" }, "Создать"),
    );
}

async function showList() {
    const list = el("ul", { id: "list", className: "items" });
    app.replaceChildren(
        el("h2", {}, "Плейлисты"),
        el("div", { className: "row" },
            el("input", { id: "search", placeholder: "поиск по названию", value: listQuery }),
            el("button", {
                className: "primary",
                onclick: () => {
                    listQuery = document.getElementById("search").value.trim();
                    showList();
                },
            }, "Найти"),
        ),
        me ? createForm() : el("p", {}, "Войдите, чтобы создать плейлист."),
        list,
    );
    try {
        const params = new URLSearchParams({ limit: "100" });
        if (listQuery) params.set("q", listQuery);
        const items = await api("GET", "/api/playlists?" + params.toString());
        if (items.length === 0) list.append(el("li", { className: "item" }, "Ничего не найдено"));
        for (const p of items) {
            list.append(el("li", { className: "item" },
                el("a", { href: "#/playlist/" + p.id }, p.name),
                el("span", { className: "meta" }, "автор: " + p.author)));
        }
    } catch (e) {
        showNotice(e.message);
    }
}

// ---------- Страница плейлиста: редактирование, треки, добавление ----------

function editForm(playlist) {
    return el("form", {
        className: "card",
        onsubmit: async (e) => {
            e.preventDefault();
            const name = document.getElementById("edit-name").value.trim();
            try {
                await api("PATCH", "/api/playlists/" + playlist.id, { name });
                showNotice("Сохранено", "ok");
                showPlaylist(playlist.id);
            } catch (err) {
                showNotice(err.message);
            }
        },
    },
        el("h3", {}, "Редактировать название"),
        el("input", { id: "edit-name", value: playlist.name }),
        el("button", { type: "submit", className: "primary" }, "Сохранить"),
    );
}

function addTrackForm(playlistId) {
    return el("form", {
        className: "card",
        onsubmit: async (e) => {
            e.preventDefault();
            const body = {
                title: document.getElementById("track-title").value.trim(),
                artist: document.getElementById("track-artist").value.trim(),
                duration: Number(document.getElementById("track-duration").value),
            };
            try {
                await api("POST", "/api/playlists/" + playlistId + "/tracks", body);
                showNotice("Трек добавлен", "ok");
                showPlaylist(playlistId);
            } catch (err) {
                showNotice(err.message);
            }
        },
    },
        el("h3", {}, "Добавить трек"),
        el("input", { id: "track-title", placeholder: "название трека" }),
        el("input", { id: "track-artist", placeholder: "исполнитель" }),
        el("input", { id: "track-duration", type: "number", min: "1", placeholder: "длительность, с" }),
        el("button", { type: "submit", className: "primary" }, "Добавить"),
    );
}

async function deleteTrack(playlistId, trackId) {
    try {
        await api("DELETE", "/api/playlists/" + playlistId + "/tracks/" + trackId);
        showNotice("Трек удалён", "ok");
        showPlaylist(playlistId);
    } catch (e) {
        showNotice(e.message);
    }
}

async function showPlaylist(id) {
    app.replaceChildren(el("p", {}, "Загрузка..."));
    try {
        const playlist = await api("GET", "/api/playlists/" + id);
        const stats = await api("GET", "/api/playlists/" + id + "/stats");
        const editable = canEdit(playlist);
        const tracks = playlist.tracks || [];

        const parts = [
            el("a", { href: "#/" }, "← ко всем плейлистам"),
            el("h2", {}, playlist.name),
            el("p", {}, "Автор: " + playlist.author + ". Треков: " + stats.total_tracks
                + ", общая длительность: " + stats.total_duration + " с."),
        ];

        if (editable) {
            parts.push(editForm(playlist));
            parts.push(el("button", {
                className: "danger",
                onclick: async () => {
                    if (!confirm("Удалить плейлист вместе с треками?")) return;
                    try {
                        await api("DELETE", "/api/playlists/" + playlist.id);
                        showNotice("Плейлист удалён", "ok");
                        location.hash = "#/";
                    } catch (err) {
                        showNotice(err.message);
                    }
                },
            }, "Удалить плейлист"));
        } else if (me === null) {
            parts.push(el("p", {}, "Войдите, чтобы изменять плейлист."));
        } else {
            parts.push(el("p", {}, "Это чужой плейлист: изменять его может только владелец."));
        }

        parts.push(el("h3", {}, "Треки"));
        const list = el("ul", { className: "items" });
        if (tracks.length === 0) list.append(el("li", { className: "item" }, "Треков пока нет"));
        for (const t of tracks) {
            const row = el("li", { className: "item" },
                el("span", {}, t.title + " — " + t.artist + " (" + t.duration + " с)"));
            if (editable) {
                row.append(el("button", { className: "danger small", onclick: () => deleteTrack(playlist.id, t.id) }, "Удалить"));
            }
            list.append(row);
        }
        parts.push(list);

        if (editable) parts.push(addTrackForm(playlist.id));

        app.replaceChildren(...parts);
    } catch (e) {
        app.replaceChildren(el("a", { href: "#/" }, "← ко всем плейлистам"));
        showNotice(e.message);
    }
}

// ---------- Маршрутизация и обновления в реальном времени (SSE) ----------

function currentPlaylistId() {
    const match = location.hash.match(/^#\/playlist\/(\d+)$/);
    return match ? Number(match[1]) : null;
}

function route() {
    const id = currentPlaylistId();
    if (id !== null) showPlaylist(id);
    else showList();
}

window.addEventListener("hashchange", route);

function startRealtime() {
    const source = new EventSource("/api/events");
    source.addEventListener("playlist_changed", (event) => {
        const data = JSON.parse(event.data);
        const id = currentPlaylistId();
        if (id === null) {
            showList();
        } else if (id === data.playlist_id) {
            showPlaylist(id);
        }
        showNotice("Обновлено: " + data.action + (data.name ? " («" + data.name + "»)" : ""), "ok");
    });
}

renderAuth();
route();
startRealtime();
