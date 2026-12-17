/* Portfolio RAG assistant - browser client.
 *
 * Talks to the FastAPI backend in /backend. Keeps no API key: the key lives on the
 * server only.
 */

/* ------------------------------------------------------------------ config -- */

/* After deploying the backend, put its URL here (no trailing slash).
 * e.g. "https://nikhil-portfolio-rag.onrender.com"                              */
const DEPLOYED_API_BASE = "";

const IS_LOCAL = ["localhost", "127.0.0.1", ""].includes(window.location.hostname);

/* Locally the FastAPI app serves this page too, so same-origin works. */
const API_BASE = IS_LOCAL ? "" : DEPLOYED_API_BASE;

const COLD_START_AFTER_MS = 6000;
const REQUEST_TIMEOUT_MS = 90000;

/* ------------------------------------------------------------------- state -- */

const ChatState = {
  available: null, // null = unknown, true/false once checked
  mode: null,
};

/* ------------------------------------------------------------------- utils -- */

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

/* ------------------------------------------------------------------ health -- */

async function checkAssistant() {
  if (!API_BASE && !IS_LOCAL) {
    ChatState.available = false;
    return false;
  }
  try {
    const res = await fetch(`${API_BASE}/api/health`, { method: "GET" });
    if (!res.ok) throw new Error(String(res.status));
    const data = await res.json();
    ChatState.available = true;
    ChatState.mode = data.mode;
    return true;
  } catch (err) {
    ChatState.available = false;
    return false;
  }
}

/* --------------------------------------------------------------------- ask -- */

/**
 * Ask the assistant a question.
 * @returns {Promise<{ok: boolean, answer: string, sources: string[], elapsed_ms: number}>}
 */
async function askAssistant(question) {
  if (!API_BASE && !IS_LOCAL) {
    return {
      ok: false,
      answer:
        "The assistant backend isn't connected yet. Meanwhile, type <span class='blue'>projects</span> to browse Nikhil's work, or email nikhilnirmal783@gmail.com.",
      sources: [],
    };
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: controller.signal,
    });

    if (!res.ok) {
      /* 429 covers two different things - this visitor asking too fast, and the
         provider's daily quota being gone - so use the server's own wording. */
      let detail = `The assistant returned an error (${res.status}).`;
      try {
        const body = await res.json();
        if (body && body.detail) detail = body.detail;
      } catch (_) {
        /* keep the generic message */
      }
      return { ok: false, answer: detail, sources: [] };
    }

    const data = await res.json();
    return {
      ok: true,
      answer: data.answer,
      sources: data.sources || [],
      elapsed_ms: data.elapsed_ms,
      mode: data.mode,
    };
  } catch (err) {
    const aborted = err && err.name === "AbortError";
    return {
      ok: false,
      answer: aborted
        ? "The assistant took too long to respond. The free-tier server may be waking up — try once more."
        : "Couldn't reach the assistant. It's hosted on a free tier that sleeps when idle. Try again in a moment, or email nikhilnirmal783@gmail.com.",
      sources: [],
    };
  } finally {
    clearTimeout(timeout);
  }
}

/* ------------------------------------------------------- thinking indicator -- */

/**
 * Render an animated "thinking" line and return a handle to stop/replace it.
 */
function startThinking(container) {
  const p = document.createElement("p");
  p.className = "thinking";
  p.innerHTML = "<span class='thinking-label'>thinking</span><span class='dots'></span>";
  container.appendChild(p);
  container.scrollTop = container.scrollHeight;

  const dots = p.querySelector(".dots");
  const startedAt = Date.now();
  let tick = 0;
  let relabelled = false;
  const interval = setInterval(() => {
    tick += 1;
    dots.textContent = ".".repeat(tick % 4);
    /* Elapsed time, not a tick count: a background tab throttles timers, and exact
       equality on tick * interval silently never matches if a frame is dropped. */
    if (!relabelled && Date.now() - startedAt >= COLD_START_AFTER_MS) {
      relabelled = true;
      p.querySelector(".thinking-label").textContent = "still working";
    }
  }, 400);

  return {
    stop() {
      clearInterval(interval);
      p.remove();
    },
  };
}

/* --------------------------------------------------------- typing animation -- */

async function typeOut(element, text, speed = 12) {
  const container = element.closest("#app") || element.parentElement;
  for (let i = 0; i < text.length; i += 1) {
    element.textContent += text[i];
    if (i % 3 === 0) {
      if (container) container.scrollTop = container.scrollHeight;
      await new Promise((res) => setTimeout(res, speed));
    }
  }
}
