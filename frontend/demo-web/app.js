const messagesEl = document.getElementById("messages");
const formEl = document.getElementById("chat-form");
const messageEl = document.getElementById("message");
const modeEl = document.getElementById("mode");
const overrideEl = document.getElementById("override");
const resetBtn = document.getElementById("reset-btn");
const summaryBtn = document.getElementById("summary-btn");
const imageInputEl = document.getElementById("image-input");
const imagePreviewEl = document.getElementById("image-preview");
const fileInputEl = document.getElementById("file-input");
const filePreviewEl = document.getElementById("file-preview");

const history = [];
const sessionId = `web-${Date.now()}`;
const pendingImages = [];
const pendingFiles = [];
const MAX_FILES = 4;
const MAX_FILE_BYTES = 8000000;
const ALLOWED_FILE_EXT = new Set([
  ".txt", ".md", ".py", ".json", ".csv", ".html", ".css", ".js", ".ts",
  ".java", ".c", ".cpp", ".h", ".tex", ".xml", ".yaml", ".yml", ".sql",
  ".r", ".go", ".rs", ".log", ".pdf",
]);
const MATH_DELIMITERS = [
  { left: "$$", right: "$$", display: true },
  { left: "\\[", right: "\\]", display: true },
  { left: "$", right: "$", display: false },
  { left: "\\(", right: "\\)", display: false },
];

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function protectMath(text) {
  const blocks = [];
  const protectedText = text.replace(
    /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?:\\\$|[^$\n])+\$/g,
    (match) => {
      const token = `@@MATH${blocks.length}@@`;
      blocks.push(match);
      return token;
    }
  );
  return { protectedText, blocks };
}

function restoreMath(html, blocks) {
  return blocks.reduce(
    (current, block, index) => current.replaceAll(`@@MATH${index}@@`, escapeHtml(block)),
    html
  );
}

function renderRichText(text) {
  const source = text || "";
  const { protectedText, blocks } = protectMath(source);
  const rawHtml = window.marked
    ? window.marked.parse(protectedText, { breaks: true })
    : `<p>${escapeHtml(protectedText)}</p>`;
  const restored = restoreMath(rawHtml, blocks);
  if (window.DOMPurify) {
    return window.DOMPurify.sanitize(restored, {
      ADD_TAGS: ["img"],
      ADD_ATTR: ["src", "alt", "title"],
    });
  }
  return restored;
}

function renderMath(element) {
  if (!window.renderMathInElement) return;
  window.renderMathInElement(element, {
    delimiters: MATH_DELIMITERS,
    throwOnError: false,
  });
}

function addBubble(role, text, images = [], files = []) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.innerHTML = renderRichText(text);
  images.forEach((src) => {
    const image = document.createElement("img");
    image.src = src;
    image.alt = "上传的图片";
    bubble.appendChild(image);
  });
  if (files.length) {
    const list = document.createElement("div");
    list.className = "download-list";
    files.forEach((file) => {
      const chip = document.createElement("div");
      chip.className = role === "assistant" ? "download-chip" : "file-chip";
      if (role === "assistant" && file.data) {
        const link = document.createElement("a");
        link.href = file.data;
        link.download = file.name || "reply.txt";
        link.textContent = `下载 ${file.name || "文件"}`;
        chip.appendChild(link);
      } else {
        chip.textContent = file.name || "附件";
      }
      list.appendChild(chip);
    });
    bubble.appendChild(list);
  }
  messagesEl.appendChild(bubble);
  renderMath(bubble);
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
  const studentProb = Number(gate.student_probability);
  document.getElementById("fact-identity").textContent = Number.isFinite(studentProb)
    ? `${gate.explicit_student_status} · ${Math.round(studentProb * 100)}%`
    : gate.explicit_student_status;
  document.getElementById("fact-knowledge").textContent = gate.knowledge_state;
  document.getElementById("rationale").textContent = policy.policy_reason || gate.rationale;
  document.getElementById("gate-json").textContent = JSON.stringify(gate, null, 2);
}

function renderImagePreview() {
  imagePreviewEl.innerHTML = "";
  imagePreviewEl.hidden = pendingImages.length === 0;
  pendingImages.forEach((src, index) => {
    const chip = document.createElement("div");
    chip.className = "preview-chip";
    const image = document.createElement("img");
    image.src = src;
    image.alt = `待发送图片 ${index + 1}`;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost";
    remove.textContent = "移除";
    remove.addEventListener("click", () => {
      pendingImages.splice(index, 1);
      renderImagePreview();
    });
    chip.appendChild(image);
    chip.appendChild(remove);
    imagePreviewEl.appendChild(chip);
  });
}

function renderFilePreview() {
  filePreviewEl.innerHTML = "";
  filePreviewEl.hidden = pendingFiles.length === 0;
  pendingFiles.forEach((file, index) => {
    const chip = document.createElement("div");
    chip.className = "file-chip";
    const name = document.createElement("span");
    name.textContent = file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost";
    remove.textContent = "移除";
    remove.addEventListener("click", () => {
      pendingFiles.splice(index, 1);
      renderFilePreview();
    });
    chip.appendChild(name);
    chip.appendChild(remove);
    filePreviewEl.appendChild(chip);
  });
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function fileExtension(name) {
  const index = String(name || "").lastIndexOf(".");
  return index >= 0 ? String(name).slice(index).toLowerCase() : "";
}

async function addFiles(fileList) {
  const files = [...fileList].filter((file) => file.type.startsWith("image/"));
  for (const file of files) {
    if (pendingImages.length >= 8) break;
    pendingImages.push(await readFileAsDataUrl(file));
  }
  renderImagePreview();
}

async function addUploads(fileList) {
  for (const file of fileList) {
    if (pendingFiles.length >= MAX_FILES) break;
    const ext = fileExtension(file.name);
    if (!ALLOWED_FILE_EXT.has(ext)) {
      addBubble("assistant", `暂不支持 ${file.name}。请上传文本文件或 PDF。`);
      continue;
    }
    if (file.size > MAX_FILE_BYTES) {
      addBubble("assistant", `${file.name} 超过 8MB，请换一个更小的文件。`);
      continue;
    }
    pendingFiles.push({
      name: file.name,
      mime: file.type || "text/plain",
      data: await readFileAsDataUrl(file),
    });
  }
  renderFilePreview();
}

function buildUserContent(message, images) {
  if (!images.length) return message;
  return [
    { type: "text", text: message || "请看这张图片。" },
    ...images.map((url) => ({ type: "image_url", image_url: { url } })),
  ];
}

async function refreshHealth() {
  try {
    const response = await fetch("/api/v1/health");
    const data = await response.json();
    const mode = data.mock_mode ? "模拟模式（未配置 API Key）" : "已接入模型 API";
    setHealth(true, "后端已连接", `${mode} · Gate ${data.gate_model} · 主模型 ${data.main_model}`);
  } catch (error) {
    setHealth(false, "后端未连接", "请先启动 python -m backend.main");
  }
}

imageInputEl.addEventListener("change", async (event) => {
  await addFiles(event.target.files || []);
  imageInputEl.value = "";
});

fileInputEl.addEventListener("change", async (event) => {
  await addUploads(event.target.files || []);
  fileInputEl.value = "";
});

messageEl.addEventListener("paste", async (event) => {
  const files = [...(event.clipboardData?.files || [])];
  if (!files.length) return;
  event.preventDefault();
  const images = files.filter((file) => file.type.startsWith("image/"));
  const uploads = files.filter((file) => !file.type.startsWith("image/"));
  if (images.length) await addFiles(images);
  if (uploads.length) await addUploads(uploads);
});

formEl.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = messageEl.value.trim();
  const images = [...pendingImages];
  const files = pendingFiles.map((file) => ({ ...file }));
  if (!message && !images.length && !files.length) return;
  const fallbackText = files.length ? "请看这个文件。" : "请看这张图片。";
  addBubble("user", message || fallbackText, images, files);
  messageEl.value = "";
  pendingImages.length = 0;
  pendingFiles.length = 0;
  renderImagePreview();
  renderFilePreview();

  const payload = {
    session_id: sessionId,
    message,
    images,
    files,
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
    addBubble(
      "assistant",
      data.reply || data.error || data.detail || "没有返回内容",
      [],
      data.files || []
    );
    renderDecision(data);
    const historyText = data.resolved_message || message || fallbackText;
    const historyImages = data.input_images && data.input_images.length ? data.input_images : images;
    history.push({ role: "user", content: buildUserContent(historyText, historyImages) });
    history.push({ role: "assistant", content: data.reply || "" });
  } catch (error) {
    addBubble("assistant", "请求失败，请确认后端已经启动。");
  }
});

summaryBtn.addEventListener("click", () => {
  if (!history.length) {
    addBubble("assistant", "当前还没有可总结的学习对话。先聊几轮，再生成总结 PDF。");
    return;
  }
  messageEl.value = "请把当前学习对话总结成 PDF";
  formEl.requestSubmit();
});

resetBtn.addEventListener("click", () => {
  history.length = 0;
  pendingImages.length = 0;
  pendingFiles.length = 0;
  messagesEl.innerHTML = "";
  renderImagePreview();
  renderFilePreview();
  renderDecision({ mode: modeEl.value });
});

refreshHealth();
