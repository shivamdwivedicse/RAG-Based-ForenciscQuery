/* Interactive ForensicQuery experience. Evidence text is always added as text, never HTML. */

const elements = {
  form: document.getElementById("question-form"),
  input: document.getElementById("question-input"),
  askButton: document.getElementById("ask-button"),
  loading: document.getElementById("loading-state"),
  loadingStatus: document.getElementById("loading-status"),
  answerCard: document.getElementById("answer-card"),
  answerText: document.getElementById("answer-text"),
  confidence: document.getElementById("confidence-badge"),
  similarity: document.getElementById("similarity-value"),
  similarityTrack: document.getElementById("similarity-track"),
  similarityFill: document.getElementById("similarity-fill"),
  abstain: document.getElementById("abstain-state"),
  abstainDetail: document.getElementById("abstain-detail"),
  error: document.getElementById("error-state"),
  errorMessage: document.getElementById("error-message"),
  retry: document.getElementById("retry-button"),
  evidenceSection: document.getElementById("evidence-section"),
  evidenceList: document.getElementById("evidence-list"),
  evidenceCount: document.getElementById("evidence-count"),
  fileList: document.getElementById("file-list"),
  fileCount: document.getElementById("file-count"),
  totalChunks: document.getElementById("total-chunks"),
  caseId: document.getElementById("case-id"),
  caseKicker: document.getElementById("case-kicker"),
  caseStatus: document.getElementById("case-status"),
  caseLocation: document.getElementById("case-location"),
  caseDate: document.getElementById("case-date"),
  modeBadge: document.getElementById("mode-badge"),
  modeLabel: document.getElementById("mode-label"),
  searchSubtitle: document.getElementById("search-subtitle"),
  examples: document.getElementById("example-chips"),
  examplesRow: document.getElementById("examples-row"),
  customModeNote: document.getElementById("custom-mode-note"),
  history: document.getElementById("history-list"),
  clearHistory: document.getElementById("clear-history"),
  cacheToggle: document.getElementById("cache-toggle"),
  sidebarMessage: document.getElementById("sidebar-message"),
  welcome: document.getElementById("welcome-state"),
  mic: document.getElementById("mic-button"),
  copy: document.getElementById("copy-button"),
  download: document.getElementById("download-button"),
  uploadInput: document.getElementById("upload-input"),
  uploadDropzone: document.getElementById("upload-dropzone"),
  uploadFileList: document.getElementById("upload-file-list"),
  uploadProgress: document.getElementById("upload-progress"),
  uploadStatus: document.getElementById("upload-status"),
  resetDemo: document.getElementById("reset-demo"),
};

const LOADING_MESSAGES = [
  "Searching documents",
  "Ranking excerpts",
  "Verifying citations",
];
const HISTORY_KEY = "forensicquery-history";
const CACHE_SETTING_KEY = "forensicquery-use-cache";
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let lastQuestion = "";
let lastAnswer = null;
let loadingTimer = null;

function createElement(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function hidePreviousResults() {
  elements.answerCard.hidden = true;
  elements.abstain.hidden = true;
  elements.error.hidden = true;
  elements.evidenceSection.hidden = true;
}

function showError(message) {
  hidePreviousResults();
  elements.welcome.hidden = true;
  elements.errorMessage.textContent = message;
  elements.error.hidden = false;
}

async function fetchInfo() {
  try {
    const response = await fetch("/api/info");
    if (!response.ok) throw new Error("The case index is unavailable.");
    const info = await response.json();
    updateActiveMode(info);
    elements.totalChunks.textContent = info.total_chunks;
    elements.fileCount.textContent = info.files.length;
    elements.fileList.replaceChildren();

    for (const file of info.files) {
      const row = createElement("li", "file-row");
      const icon = createElement("span", `file-icon ${file.type === "csv" ? "csv" : ""}`, file.type.toUpperCase());
      icon.setAttribute("aria-hidden", "true");
      row.append(icon);
      row.append(createElement("span", "file-name", file.name));
      row.append(createElement("span", "file-chunks", `${file.chunks} ch`));
      elements.fileList.append(row);
    }
  } catch {
    elements.fileList.replaceChildren(
      createElement("li", "muted-list-item", "Could not load the evidence index.")
    );
    elements.sidebarMessage.textContent = "Check that the API server is running.";
  }
}

function updateActiveMode(info) {
  const isCustom = info.mode === "custom";
  elements.modeBadge.classList.toggle("custom-mode", isCustom);
  elements.modeLabel.textContent = isCustom ? "Custom documents" : `Demo case ${info.case_id}`;
  elements.caseKicker.textContent = isCustom ? "ACTIVE COLLECTION" : "ACTIVE CASE";
  elements.caseId.textContent = isCustom ? "Custom documents" : `Case ${info.case_id}`;
  document.querySelector(".case-subtitle").textContent = isCustom
    ? "User-provided files"
    : "Prototype equipment theft";
  elements.caseStatus.textContent = isCustom ? "CUSTOM" : "OPEN";
  elements.caseLocation.hidden = isCustom;
  elements.caseDate.hidden = isCustom;
  elements.searchSubtitle.textContent = isCustom
    ? "Ask anything about your documents."
    : "Ask a question about the case. Answers are grounded in the indexed record.";
  elements.examplesRow.hidden = isCustom;
  elements.customModeNote.hidden = !isCustom;
  elements.resetDemo.hidden = !isCustom;
}

async function fetchExamples() {
  try {
    const response = await fetch("/api/examples");
    if (!response.ok) throw new Error("Examples could not be loaded.");
    const data = await response.json();
    elements.examples.replaceChildren();
    for (const question of data.examples) {
      const chip = createElement("button", "example-chip", question);
      chip.type = "button";
      chip.addEventListener("click", () => {
        elements.input.value = question;
        askQuestion(question);
      });
      elements.examples.append(chip);
    }
  } catch {
    elements.examples.replaceChildren(
      createElement("span", "muted-list-item", "Examples are temporarily unavailable.")
    );
  }
}

function readHistory() {
  try {
    const stored = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    return Array.isArray(stored) ? stored.filter((item) => typeof item === "string").slice(0, 8) : [];
  } catch {
    return [];
  }
}

function saveHistory(question) {
  const history = readHistory().filter((item) => item.toLowerCase() !== question.toLowerCase());
  history.unshift(question);
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 8)));
  } catch {
    // Keep the current search usable when browser storage is disabled.
  }
  renderHistory();
}

function renderHistory() {
  const history = readHistory();
  elements.history.replaceChildren();
  if (!history.length) {
    elements.history.append(createElement("li", "muted-list-item", "Your questions will appear here."));
    return;
  }

  for (const question of history) {
    const row = createElement("li");
    const button = createElement("button", "history-button", question);
    button.type = "button";
    button.title = question;
    button.addEventListener("click", () => {
      elements.input.value = question;
      askQuestion(question);
    });
    row.append(button);
    elements.history.append(row);
  }
}

function setLoading(isLoading) {
  elements.loading.hidden = !isLoading;
  elements.askButton.disabled = isLoading;
  if (loadingTimer) {
    window.clearInterval(loadingTimer);
    loadingTimer = null;
  }
  if (isLoading) {
    let messageIndex = 0;
    elements.loadingStatus.textContent = LOADING_MESSAGES[messageIndex];
    loadingTimer = window.setInterval(() => {
      messageIndex = (messageIndex + 1) % LOADING_MESSAGES.length;
      elements.loadingStatus.textContent = LOADING_MESSAGES[messageIndex];
    }, 1100);
  }
}

async function askQuestion(question = elements.input.value) {
  const cleanQuestion = question.trim();
  if (!cleanQuestion) {
    elements.input.focus();
    elements.input.setAttribute("aria-invalid", "true");
    elements.input.placeholder = "Enter a question to investigate…";
    return;
  }
  elements.input.removeAttribute("aria-invalid");
  if (cleanQuestion.length > 500) {
    showError("Questions must be 500 characters or fewer.");
    return;
  }

  lastQuestion = cleanQuestion;
  elements.input.value = cleanQuestion;
  saveHistory(cleanQuestion);
  elements.welcome.hidden = true;
  hidePreviousResults();
  setLoading(true);

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: cleanQuestion,
        use_cache: elements.cacheToggle.checked,
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      const message = response.status < 500 && typeof data.detail === "string"
        ? data.detail
        : "The evidence service is temporarily unavailable. Please try again.";
      const requestError = new Error(message);
      requestError.isFriendly = true;
      throw requestError;
    }
    lastAnswer = data;
    await renderAnswer(data);
  } catch (error) {
    showError(error && error.isFriendly
      ? error.message
      : "The evidence service is temporarily unavailable. Please try again.");
  } finally {
    setLoading(false);
  }
}

function renderSources(sources) {
  elements.evidenceList.replaceChildren();
  elements.evidenceCount.textContent = `${sources.length} ${sources.length === 1 ? "source" : "sources"}`;
  elements.evidenceSection.hidden = sources.length === 0;

  sources.forEach((source, index) => {
    const card = createElement("details", `source-card ${source.cited ? "cited" : "uncited"}`);
    card.id = `source-${source.label}`;
    card.style.animationDelay = `${index * 65}ms`;

    const summary = createElement("summary");
    summary.append(createElement("span", "source-label", `[${source.label}]`));
    const meta = createElement("span", "source-meta");
    meta.append(createElement("span", "source-filename", source.source_file));
    meta.append(createElement("span", "source-lines", `Lines ${source.line_start}–${source.line_end}`));
    summary.append(meta);
    summary.append(createElement("span", "source-tag", source.cited ? "CITED" : "REFERENCE"));

    const body = createElement("div", "source-body");
    const scoreRow = createElement("div", "source-score-row");
    scoreRow.append(createElement("span", "source-score-label", `SIMILARITY ${Number(source.score).toFixed(3)}`));
    const scoreTrack = createElement("div", "score-track");
    scoreTrack.setAttribute("aria-label", `Similarity ${Math.round(scorePercent(source.score))}%`);
    const scoreFill = createElement("span");
    scoreFill.style.width = `${scorePercent(source.score)}%`;
    scoreTrack.append(scoreFill);
    scoreRow.append(scoreTrack);
    body.append(scoreRow);
    const excerpt = createElement("p", "source-excerpt");
    excerpt.textContent = source.text;
    body.append(excerpt);

    card.append(summary, body);
    elements.evidenceList.append(card);
  });
}

function scorePercent(score) {
  return Math.max(0, Math.min(100, Number(score) * 100));
}

function scrollToSource(label) {
  const card = document.getElementById(`source-${label}`);
  if (!card) return;
  card.open = true;
  card.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "center" });
  card.classList.add("highlighted");
  window.setTimeout(() => card.classList.remove("highlighted"), 1800);
}

function sleep(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

async function typeText(container, text, delay = 25) {
  container.replaceChildren();
  const parts = text.split(/(\[S\d+\])/g);
  for (const part of parts) {
    if (!part) continue;
    const citation = part.match(/^\[(S\d+)\]$/);
    if (citation) {
      const button = createElement("button", "citation-pill", part);
      button.type = "button";
      button.setAttribute("aria-label", `Show source ${citation[1]}`);
      button.addEventListener("click", () => scrollToSource(citation[1]));
      container.append(button);
      continue;
    }

    const words = part.match(/\S+\s*/g) || [part];
    for (const word of words) {
      container.append(document.createTextNode(word));
      if (!prefersReducedMotion) await sleep(delay);
    }
  }
}

async function renderAnswer(result) {
  elements.loading.hidden = true;
  if (result.error) {
    showError("The evidence service is temporarily unavailable. Please try again.");
    return;
  }

  renderSources(Array.isArray(result.sources) ? result.sources : []);
  if (result.abstained) {
    elements.answerCard.hidden = true;
    elements.abstain.hidden = false;
    elements.abstainDetail.textContent = result.answer === "Insufficient evidence: the case documents do not contain information to answer this question."
      ? ""
      : result.answer;
    return;
  }

  elements.abstain.hidden = true;
  elements.answerCard.hidden = false;
  const confidence = typeof result.confidence === "string" ? result.confidence : "Low";
  elements.confidence.textContent = `${confidence} confidence`;
  elements.confidence.className = `confidence-badge ${confidence.toLowerCase()}`;
  const percentage = scorePercent(result.top_score);
  elements.similarity.textContent = `${Number(result.top_score).toFixed(3)} · ${Math.round(percentage)}%`;
  elements.similarityFill.style.width = "0%";
  elements.similarityTrack.setAttribute("aria-valuenow", String(Math.round(percentage)));
  window.requestAnimationFrame(() => { elements.similarityFill.style.width = `${percentage}%`; });
  await typeText(elements.answerText, result.answer || "");
}

function reportText() {
  if (!lastAnswer) return "";
  const citedSources = (lastAnswer.sources || []).filter((source) => source.cited);
  const lines = [
    "FORENSICQUERY — FICTIONAL CASE REPORT",
    "Case: FQ-2026-017",
    "",
    `Question: ${lastAnswer.question}`,
    "",
    `Answer: ${lastAnswer.answer}`,
    `Abstained: ${lastAnswer.abstained}`,
    `Confidence: ${lastAnswer.confidence || "None"}`,
    "",
    "Cited sources:",
    ...(citedSources.length
      ? citedSources.map((source) => `[${source.label}] ${source.source_file}, lines ${source.line_start}-${source.line_end}`)
      : ["No cited sources."]),
    "",
    "Retrieved excerpts are not proof of wrongdoing. All data is fictional.",
  ];
  return lines.join("\n");
}

async function copyAnswer() {
  if (!lastAnswer) return;
  try {
    await navigator.clipboard.writeText(lastAnswer.answer);
    elements.copy.textContent = "Copied";
    window.setTimeout(() => {
      elements.copy.replaceChildren(document.createTextNode("▢ Copy answer"));
    }, 1300);
  } catch {
    showError("Clipboard access is unavailable in this browser.");
  }
}

function downloadReport() {
  if (!lastAnswer) return;
  const blob = new Blob([reportText()], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = createElement("a");
  link.href = url;
  link.download = "forensicquery-report-FQ-2026-017.txt";
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function renderUploadedFileNames(files) {
  elements.uploadFileList.replaceChildren();
  for (const file of files) {
    const row = createElement("li", "upload-file-row");
    row.append(createElement("span", "", file.name));
    elements.uploadFileList.append(row);
  }
  elements.uploadFileList.hidden = files.length === 0;
}

function setUploadStatus(message, state = "") {
  elements.uploadStatus.textContent = message;
  elements.uploadStatus.className = `upload-status ${state}`.trim();
}

async function uploadDocuments(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  if (files.length > 10) {
    setUploadStatus("Choose no more than 10 files at a time.", "error");
    return;
  }
  const invalidFile = files.find((file) => !/\.(txt|csv)$/i.test(file.name));
  if (invalidFile) {
    setUploadStatus(`${invalidFile.name} is not a .txt or .csv file.`, "error");
    return;
  }
  const oversizedFile = files.find((file) => file.size > 1024 * 1024);
  if (oversizedFile) {
    setUploadStatus(`${oversizedFile.name} exceeds the 1 MB per-file limit.`, "error");
    return;
  }

  renderUploadedFileNames(files);
  setUploadStatus("Uploading and indexing your documents…", "indexing");
  elements.uploadProgress.hidden = false;
  elements.uploadDropzone.classList.add("uploading");
  elements.uploadDropzone.setAttribute("aria-busy", "true");
  elements.uploadInput.disabled = true;

  const formData = new FormData();
  for (const file of files) formData.append("files", file);

  try {
    const response = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Upload could not be completed.");
    }
    renderUploadedFileNames(data.files);
    setUploadStatus(
      `Indexed ${data.files.length} files into ${data.total_chunks} chunks. Custom documents are active.`,
      "success"
    );
    await fetchInfo();
  } catch (error) {
    setUploadStatus(
      error instanceof Error ? error.message : "Could not index these files. Please try again.",
      "error"
    );
  } finally {
    elements.uploadProgress.hidden = true;
    elements.uploadDropzone.classList.remove("uploading");
    elements.uploadDropzone.removeAttribute("aria-busy");
    elements.uploadInput.disabled = false;
    elements.uploadInput.value = "";
  }
}

async function resetToDemo() {
  elements.resetDemo.disabled = true;
  setUploadStatus("Restoring the demo case…", "indexing");
  try {
    const response = await fetch("/api/reset", { method: "POST" });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Could not reset the case.");
    }
    renderUploadedFileNames([]);
    await fetchInfo();
    setUploadStatus(
      `Demo case restored with ${data.total_chunks} evidence chunks.`,
      "success"
    );
  } catch (error) {
    setUploadStatus(
      error instanceof Error ? error.message : "Could not reset the demo case.",
      "error"
    );
  } finally {
    elements.resetDemo.disabled = false;
  }
}

function initCacheToggle() {
  try {
    const saved = localStorage.getItem(CACHE_SETTING_KEY);
    if (saved !== null) elements.cacheToggle.checked = saved === "true";
    elements.cacheToggle.addEventListener("change", () => {
      localStorage.setItem(CACHE_SETTING_KEY, String(elements.cacheToggle.checked));
    });
  } catch {
    // The browser's default checked state remains usable without local storage.
  }
}

function initVoiceInput() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) return;
  elements.mic.hidden = false;
  const recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  recognition.onstart = () => elements.mic.classList.add("listening");
  recognition.onend = () => elements.mic.classList.remove("listening");
  recognition.onerror = () => elements.sidebarMessage.textContent = "Voice input was not available.";
  recognition.onresult = (event) => {
    elements.input.value = event.results[0][0].transcript;
    elements.input.focus();
  };
  elements.mic.addEventListener("click", () => {
    try {
      recognition.start();
    } catch {
      elements.sidebarMessage.textContent = "Voice input is already listening.";
    }
  });
}

function initKeyboardShortcuts() {
  document.addEventListener("keydown", (event) => {
    const target = event.target;
    const typing = target instanceof HTMLElement
      && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
    if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault();
      elements.input.focus();
    }
  });
}

function initTiltCards() {
  if (prefersReducedMotion || !window.matchMedia("(pointer: fine)").matches) return;
  document.querySelectorAll(".tilt-card").forEach((card) => {
    card.addEventListener("pointermove", (event) => {
      const bounds = card.getBoundingClientRect();
      const x = (event.clientX - bounds.left) / bounds.width - 0.5;
      const y = (event.clientY - bounds.top) / bounds.height - 0.5;
      card.style.setProperty("--tilt-x", `${-y * 2.2}deg`);
      card.style.setProperty("--tilt-y", `${x * 2.2}deg`);
    });
    card.addEventListener("pointerleave", () => {
      card.style.setProperty("--tilt-x", "0deg");
      card.style.setProperty("--tilt-y", "0deg");
    });
  });
}

function initParticles() {
  const canvas = document.getElementById("particle-canvas");
  const context = canvas.getContext("2d");
  if (!context) return;
  let width = 0;
  let height = 0;
  let particles = [];
  const mouse = { x: -1000, y: -1000 };

  function resize() {
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = width * pixelRatio;
    canvas.height = height * pixelRatio;
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    const count = Math.min(88, Math.floor((width * height) / 14500));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.18,
      vy: (Math.random() - 0.5) * 0.18,
      radius: Math.random() * 1.25 + 0.45,
    }));
    draw();
  }

  function draw() {
    context.clearRect(0, 0, width, height);
    for (let i = 0; i < particles.length; i += 1) {
      const particle = particles[i];
      if (!prefersReducedMotion) {
        particle.x += particle.vx;
        particle.y += particle.vy;
        const dx = mouse.x - particle.x;
        const dy = mouse.y - particle.y;
        const distance = Math.hypot(dx, dy);
        if (distance < 150 && distance > 0) {
          particle.vx -= (dx / distance) * 0.0025;
          particle.vy -= (dy / distance) * 0.0025;
        }
        particle.vx = Math.max(-0.25, Math.min(0.25, particle.vx));
        particle.vy = Math.max(-0.25, Math.min(0.25, particle.vy));
        if (particle.x < -5 || particle.x > width + 5) particle.vx *= -1;
        if (particle.y < -5 || particle.y > height + 5) particle.vy *= -1;
      }

      context.beginPath();
      context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
      context.fillStyle = "rgba(132, 220, 240, 0.42)";
      context.fill();

      for (let j = i + 1; j < particles.length; j += 1) {
        const other = particles[j];
        const distance = Math.hypot(particle.x - other.x, particle.y - other.y);
        if (distance < 118) {
          context.beginPath();
          context.moveTo(particle.x, particle.y);
          context.lineTo(other.x, other.y);
          context.strokeStyle = `rgba(99, 170, 207, ${(1 - distance / 118) * 0.11})`;
          context.lineWidth = 0.7;
          context.stroke();
        }
      }
    }
    if (!prefersReducedMotion) window.requestAnimationFrame(draw);
  }

  window.addEventListener("resize", resize);
  window.addEventListener("pointermove", (event) => {
    mouse.x = event.clientX;
    mouse.y = event.clientY;
  }, { passive: true });
  window.addEventListener("pointerleave", () => {
    mouse.x = -1000;
    mouse.y = -1000;
  });
  resize();
}

elements.form.addEventListener("submit", (event) => {
  event.preventDefault();
  askQuestion();
});
elements.retry.addEventListener("click", () => askQuestion(lastQuestion));
elements.copy.addEventListener("click", copyAnswer);
elements.download.addEventListener("click", downloadReport);
elements.clearHistory.addEventListener("click", () => {
  try {
    localStorage.removeItem(HISTORY_KEY);
  } catch {
    // The visible list is still cleared for this page session.
  }
  renderHistory();
});
elements.uploadInput.addEventListener("change", () => uploadDocuments(elements.uploadInput.files));
elements.uploadDropzone.addEventListener("dragover", (event) => {
  event.preventDefault();
  elements.uploadDropzone.classList.add("drag-over");
});
elements.uploadDropzone.addEventListener("dragleave", () => {
  elements.uploadDropzone.classList.remove("drag-over");
});
elements.uploadDropzone.addEventListener("drop", (event) => {
  event.preventDefault();
  elements.uploadDropzone.classList.remove("drag-over");
  uploadDocuments(event.dataTransfer.files);
});
elements.uploadDropzone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    elements.uploadInput.click();
  }
});
elements.resetDemo.addEventListener("click", resetToDemo);

initCacheToggle();
initVoiceInput();
initKeyboardShortcuts();
initTiltCards();
initParticles();
renderHistory();
fetchInfo();
fetchExamples();
