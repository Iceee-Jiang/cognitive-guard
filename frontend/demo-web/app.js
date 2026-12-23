const messagesEl = document.getElementById("messages");
const formEl = document.getElementById("chat-form");
const messageEl = document.getElementById("message");
const modeEl = document.getElementById("mode");
const overrideEl = document.getElementById("override");
const resetBtn = document.getElementById("reset-btn");

const history = [];
const sessionId = `web-${Date.now()}`;

function addBubble(role, text) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  messagesEl.appendChild(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function setHealth(ok, title, meta) {
  document.getElementById("health-dot").className = `dot ${ok ? "ok" : "bad"}`;
  document.getElementById("health-text").textContent = title;
  document.getElementById("health-meta").textContent = meta;
}

function renderDecision(data) {
  const policy = data.policy;
  const gate = data.gate_decision;
  const badge = document.getElementById("badge");
  if (!policy || !gate) {
    badge.className = "badge idle";
    badge.textContent = data.mode === "raw" ? "普通模型直出" : "尚未评估";
    document.getElementById("gate-json").textContent = "{}";
    return;
  }
  badge.className = `badge ${policy.badge_tone}`;
  badge.textContent = `${policy.intervention_level} · ${policy.badge_label}`;
  document.getElementById("fact-level").textContent = policy.intervention_level;
  document.getElementById("fact-intent").textContent = gate.task_intent;
  document.getElementById("fact-context").textContent = gate.learning_context;
  document.getElementById("fact-identity").textContent = gate.explicit_student_status;
  document.getElementById("fact-knowledge").textContent = gate.knowledge_state;
  document.getElementById("rationale").textContent = policy.policy_reason || gate.rationale;
  document.getElementById("gate-json").textContent = JSON.stringify(gate, null, 2);
}

async function refreshHealth() {
  try {
    const response = await fetch("/api/v1/health");
    const data = await response.json();
    const mode = data.mock_mode ? "模拟模式（未配置 API Key）" : "已接入模型 API";
    setHealth(true, "后端已连接", `${mode} · Gate ${data.gate_model}`);
  } catch (error) {
    setHealth(false, "后端未连接", "请先启动 python -m backend.main");
  }
}

formEl.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = messageEl.value.trim();
  if (!message) return;
  addBubble("user", message);
  messageEl.value = "";

  const payload = {
    session_id: sessionId,
    message,
    history,
    override: overrideEl.checked,
    override_reason: overrideEl.checked ? "user_clicked_override" : null,
    mode: modeEl.value,
  };

  try {
    const response = await fetch("/api/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    addBubble("assistant", data.reply || data.error || "没有返回内容");
    renderDecision(data);
    history.push({ role: "user", content: message });
    history.push({ role: "assistant", content: data.reply || "" });
  } catch (error) {
    addBubble("assistant", "请求失败，请确认后端已经启动。");
  }
});

resetBtn.addEventListener("click", () => {
  history.length = 0;
  messagesEl.innerHTML = "";
  renderDecision({ mode: modeEl.value });
});

refreshHealth();
