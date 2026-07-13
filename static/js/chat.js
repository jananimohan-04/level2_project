// Real-time chat client: WebSocket streaming, auto-reconnect, history,
// structured table rendering, quick actions, and Gmail connect.
(function () {
  const token = localStorage.getItem("m7_token");
  const user = JSON.parse(localStorage.getItem("m7_user") || "null");
  if (!token || !user) {
    window.location.href = "/login/";
    return;
  }

  const messagesEl = document.getElementById("messages");
  const composer = document.getElementById("composer");
  const input = document.getElementById("composer-input");
  const wsStatus = document.getElementById("ws-status");
  const gmailStatus = document.getElementById("gmail-status");
  document.getElementById("user-label").textContent = "@" + user.username;

  let socket = null;
  let conversationId = null;
  let reconnectDelay = 1000;
  let currentAssistant = null; // {bubble, text}

  // ── WebSocket lifecycle with auto-reconnect ─────────────────────────
  function connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    socket = new WebSocket(`${proto}://${location.host}/ws/chat/`);

    socket.onopen = () => {
      setStatus(true);
      reconnectDelay = 1000;
    };
    socket.onclose = () => {
      setStatus(false);
      setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(reconnectDelay * 1.6, 10000); // exponential backoff
    };
    socket.onerror = () => socket.close();
    socket.onmessage = (ev) => handleServerMessage(JSON.parse(ev.data));
  }

  function setStatus(ok) {
    wsStatus.textContent = ok ? "● connected" : "● reconnecting…";
    wsStatus.className = "pill " + (ok ? "pill-on" : "pill-off");
  }

  // ── Incoming server messages ────────────────────────────────────────
  function handleServerMessage(msg) {
    switch (msg.type) {
      case "history":
        conversationId = msg.conversation_id;
        renderHistory(msg.messages || []);
        break;
      case "chunk":
        appendChunk(msg.delta);
        break;
      case "meta":
        renderMeta(msg);
        break;
      case "done":
        conversationId = msg.conversation_id;
        finishAssistant();
        break;
      case "error":
        addMessage("assistant", "⚠️ " + msg.detail);
        break;
    }
  }

  function renderHistory(msgs) {
    messagesEl.innerHTML = "";
    if (!msgs.length) {
      addMessage(
        "assistant",
        "Hi @" + user.username + "! Ask me about donors (inactive, recent, poor " +
          "feedback, today's donations) or your Gmail inbox (today's emails, unread, " +
          "escalations). Try a quick action on the left."
      );
      return;
    }
    msgs.forEach((m) => {
      const el = addMessage(m.role, m.content);
      if (m.metadata && Object.keys(m.metadata).length) {
        renderMetaInto(el, m.metadata);
      }
    });
  }

  // ── Message DOM helpers ─────────────────────────────────────────────
  function addMessage(role, text) {
    const wrap = document.createElement("div");
    wrap.className = "msg " + role;
    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = role === "user" ? "You".charAt(0) : "AI";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text || "";
    wrap.appendChild(avatar);
    wrap.appendChild(bubble);
    messagesEl.appendChild(wrap);
    scrollDown();
    return bubble;
  }

  function appendChunk(delta) {
    if (!currentAssistant) {
      const bubble = addMessage("assistant", "");
      currentAssistant = { bubble, text: "" };
    }
    currentAssistant.text += delta;
    currentAssistant.bubble.textContent = currentAssistant.text;
    scrollDown();
  }

  function finishAssistant() {
    currentAssistant = null;
  }

  function renderMeta(meta) {
    const bubble = currentAssistant ? currentAssistant.bubble : addMessage("assistant", "");
    renderMetaInto(bubble, meta);
  }

  function renderMetaInto(bubble, meta) {
    // Source badges (RAG)
    if (meta.sources && meta.sources.length) {
      const badges = document.createElement("div");
      badges.className = "meta-badges";
      meta.sources.forEach((s) => {
        const b = document.createElement("span");
        b.className = "badge src";
        b.textContent = s.source + (s.score != null ? ` (${s.score})` : "");
        badges.appendChild(b);
      });
      bubble.appendChild(badges);
    }

    // Donor / email tables
    if (meta.rows && meta.rows.length) {
      bubble.appendChild(meta.intent === "gmail" ? emailTable(meta.rows) : donorTable(meta.rows));
    }

    // Gmail summary object
    if (meta.summary && typeof meta.summary === "object") {
      const badges = document.createElement("div");
      badges.className = "meta-badges";
      const s = meta.summary;
      [`${s.count} today`, `${s.unread} unread`, `${s.escalations} escalations`].forEach((t) => {
        const b = document.createElement("span");
        b.className = "badge";
        b.textContent = t;
        badges.appendChild(b);
      });
      bubble.appendChild(badges);
    }

    // CSV export link (donor analytics)
    if (meta.csv_available) {
      const a = document.createElement("a");
      a.className = "csv-link";
      a.href = `/api/donors/export/?q=${encodeURIComponent(meta.csv_query || "all")}`;
      a.textContent = "⬇ Export as CSV";
      a.target = "_blank";
      bubble.appendChild(a);
    }
    scrollDown();
  }

  function donorTable(rows) {
    const t = document.createElement("table");
    t.className = "data";
    t.innerHTML =
      "<tr><th>UQID</th><th>Name</th><th>Status</th><th>Feedback</th><th>Last donation</th></tr>";
    rows.slice(0, 15).forEach((r) => {
      const tr = document.createElement("tr");
      const status = (r.status || "").toLowerCase();
      tr.innerHTML =
        `<td>${esc(r.uqid)}</td><td>${esc(r.name)}</td>` +
        `<td><span class="tag ${status}">${esc(r.status)}</span></td>` +
        `<td>${esc(r.feedback)}</td><td>${esc(r.donation_date || "—")}</td>`;
      t.appendChild(tr);
    });
    if (rows.length > 15) {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td colspan="5" class="muted">…and ${rows.length - 15} more</td>`;
      t.appendChild(tr);
    }
    return t;
  }

  function emailTable(rows) {
    const t = document.createElement("table");
    t.className = "data";
    t.innerHTML = "<tr><th>From</th><th>Subject</th><th>Flags</th></tr>";
    rows.forEach((r) => {
      const tr = document.createElement("tr");
      let flags = "";
      if (r.escalation) flags += '<span class="tag esc">escalation</span> ';
      if (r.unread) flags += '<span class="tag unread">unread</span>';
      tr.innerHTML = `<td>${esc(r.sender)}</td><td>${esc(r.subject)}</td><td>${flags}</td>`;
      t.appendChild(tr);
    });
    return t;
  }

  function esc(s) {
    const d = document.createElement("div");
    d.textContent = s == null ? "" : String(s);
    return d.innerHTML;
  }

  function scrollDown() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  // ── Sending ─────────────────────────────────────────────────────────
  function send(text) {
    if (!text.trim()) return;
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      addMessage("assistant", "⚠️ Not connected yet — reconnecting…");
      return;
    }
    addMessage("user", text);
    socket.send(JSON.stringify({ type: "message", text, conversation_id: conversationId }));
  }

  composer.addEventListener("submit", (e) => {
    e.preventDefault();
    send(input.value);
    input.value = "";
  });

  document.querySelectorAll(".quick button").forEach((btn) => {
    btn.addEventListener("click", () => send(btn.dataset.q));
  });

  // ── Gmail status + connect ──────────────────────────────────────────
  async function api(path) {
    const res = await fetch(path, {
      headers: { Authorization: "Token " + token },
      credentials: "same-origin",
    });
    return res.json();
  }

  api("/api/gmail/status/").then((s) => {
    if (s.backend === "gmail") {
      gmailStatus.textContent = "Gmail: connected";
      gmailStatus.className = "pill pill-on";
    } else {
      gmailStatus.textContent = "Gmail: mock inbox";
    }
  });

  document.getElementById("connect-gmail").addEventListener("click", async () => {
    const s = await api("/api/gmail/oauth/start/");
    if (s.authorization_url) {
      window.location.href = s.authorization_url;
    } else {
      alert(s.detail || "Gmail OAuth is not configured. Running on the mock inbox.");
    }
  });

  document.getElementById("logout-btn").addEventListener("click", async () => {
    try {
      await fetch("/api/auth/logout/", {
        method: "POST",
        headers: { Authorization: "Token " + token },
        credentials: "same-origin",
      });
    } catch (e) {}
    localStorage.clear();
    window.location.href = "/login/";
  });

  connect();
})();
