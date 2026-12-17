const app = document.querySelector("#app");
const delay = ms => new Promise(res => setTimeout(res, ms));

const COMMANDS = [
  "all",
  "help",
  "ask",
  "projects",
  "about me",
  "skills",
  "experience",
  "social",
  "social -a",
  "contact",
  "clear"
];

const history = [];
let historyIndex = -1;
let busy = false;

/* ------------------------------------------------------------- input flow -- */

app.addEventListener("keydown", async function (event) {
  const input = document.querySelector(".type input");
  if (!input) return;

  if (event.key === "Enter") {
    event.preventDefault();
    if (busy) return;
    busy = true;

    const value = input.value;
    if (value.trim()) {
      history.push(value);
      historyIndex = history.length;
    }

    removeInput();
    await handleCommand(value);
    new_line();
    busy = false;
    return;
  }

  // Arrow keys walk back through previous commands, like a real shell.
  if (event.key === "ArrowUp") {
    event.preventDefault();
    if (historyIndex > 0) {
      historyIndex -= 1;
      input.value = history[historyIndex];
    }
  } else if (event.key === "ArrowDown") {
    event.preventDefault();
    if (historyIndex < history.length - 1) {
      historyIndex += 1;
      input.value = history[historyIndex];
    } else {
      historyIndex = history.length;
      input.value = "";
    }
  } else if (event.key === "Tab") {
    event.preventDefault();
    const partial = input.value.trim().toLowerCase();
    if (partial) {
      const match = COMMANDS.find(c => c.startsWith(partial));
      if (match) input.value = match;
    }
  }
});

app.addEventListener("click", function () {
  const input = document.querySelector(".type input");
  if (input) input.focus();
});

/* --------------------------------------------------------------- terminal -- */

async function open_terminal() {
  createText("Welcome");
  await delay(600);
  createText("Starting the server...");
  await delay(1200);

  checkAssistant().then(ready => {
    if (ready) markAssistantReady();
  });

  createText("You can run several commands:");

  createCode("ask &lt;question&gt;", "Ask the AI assistant anything about Nikhil. It answers from his resume and project notes.");
  createCode("projects", "AI/ML and web projects, with live links.");
  createCode("about me", "Who he is and what he does.");
  createCode("all", "See all commands.");

  await delay(400);
  createText("<span class='hint'>Tip: you can also just type a question, no command needed. Try: <span class='blue'>what AI projects has Nikhil built?</span></span>");

  await delay(300);
  new_line();
}

function markAssistantReady() {
  const badge = document.querySelector("#assistant-status");
  if (badge) {
    badge.textContent = "assistant online";
    badge.classList.add("online");
  }
}

function new_line() {
  const p = document.createElement("p");
  const span1 = document.createElement("span");
  const span2 = document.createElement("span");
  p.setAttribute("class", "path");
  p.textContent = "# user";
  span1.textContent = " in";
  span2.textContent = " ~/nikhil-nirmal";
  p.appendChild(span1);
  p.appendChild(span2);
  app.appendChild(p);

  const div = document.createElement("div");
  div.setAttribute("class", "type");
  const i = document.createElement("i");
  i.setAttribute("class", "fas fa-angle-right icone");
  const input = document.createElement("input");
  input.setAttribute("aria-label", "Terminal input");
  input.setAttribute("autocomplete", "off");
  div.appendChild(i);
  div.appendChild(input);
  app.appendChild(div);
  input.focus();
  app.scrollTop = app.scrollHeight;
}

function removeInput() {
  const div = document.querySelector(".type");
  if (div) app.removeChild(div);
}

/* --------------------------------------------------------------- commands -- */

async function handleCommand(rawValue) {
  const raw = (rawValue || "").trim();
  const value = raw.toLowerCase();

  if (!raw) return;

  if (value === "all" || value === "help") {
    trueValue(raw);
    createCode("ask &lt;question&gt;", "Ask the AI assistant about Nikhil's work, skills or availability.");
    createCode("projects", "AI/ML and web projects, with live links.");
    createCode("about me", "Who he is and what he does.");
    createCode("skills", "Languages, frameworks and tools.");
    createCode("experience", "Work history, education and certifications.");
    createCode("social -a", "All his social networks.");
    createCode("contact", "How to get in touch.");
    createCode("clear", "Clean the terminal.");
    return;
  }

  if (value === "projects") {
    trueValue(raw);
    createText("<span class='hint'>AI, machine learning &amp; data</span>");
    createCode("1. RAG-Based Document Assistant", "End-to-end retrieval-augmented generation pipeline: loading, chunking, embedding, vector storage and grounded answers with citations. Exposed as a FastAPI REST API, and validated against a test set for relevance and faithfulness. <span class='stack'>Python · LangChain · FAISS · Azure OpenAI · FastAPI</span>");
    createCode("2. OCR Document Retrieval &amp; Q&amp;A Pipeline", "Searchable records from noisy scanned PDFs. Multi-PDF ingestion handling skewed scans and multi-column layouts, fuzzy name matching with Levenshtein distance, and semantic search over the extracted text. <span class='stack'>Python · Tesseract · MySQL · Embeddings · LangChain</span>");
    createCode("<a href='https://github.com/Nikhil-Nirmal/Hirelytics' target='_blank' rel='noopener' class='projectTitle'>3. Hirelytics</a>", "An ETL pipeline turning remote job postings into an analysis-ready dataset. Immutable timestamped snapshots, data profiling before transformation, HTML cleaning and field validation. <span class='stack'>Python · REST API · Pandas-ready CSV</span>");
    createCode("4. Portfolio RAG Assistant", "The assistant built into this terminal. Type <span class='blue'>ask</span> to try it. <span class='stack'>FastAPI · LangChain · FAISS · Gemini</span>");
    createCode("<a href='https://slipro.netlify.app/' target='_blank' rel='noopener' class='projectTitle'>5. Sign Language Interpreter (SLI)</a>", "Converts a live video feed of hand signs into text in real time, in the browser. <span class='stack'>TensorFlow.js</span>");

    createText("<span class='hint'>Web development</span>");
    createCode("<a href='https://zest-ui.netlify.app/' target='_blank' rel='noopener' class='projectTitle'>6. Zest UI</a>", "A CSS component library built from scratch — 12 components with its own docs site. Used as the component layer in ShoppyZone. <span class='stack'>CSS · JavaScript</span>");
    createCode("<a href='https://shoppyzone.netlify.app/' target='_blank' rel='noopener' class='projectTitle'>7. ShoppyZone</a>", "A single-page e-commerce clothing store, styled with his own Zest UI library. <span class='stack'>React.js</span>");
    createCode("<a href='https://tabfi.netlify.app/' target='_blank' rel='noopener' class='projectTitle'>8. Tabfi</a>", "A productive new-tab replacement, built in 48 hours at a neoG Camp hackathon. <span class='stack'>JavaScript</span>");
    createCode("<a href='https://maptylive.netlify.app/' target='_blank' rel='noopener' class='projectTitle'>9. Mapty</a>", "Tracks cycling and running workouts on an interactive map. <span class='stack'>JavaScript · Leaflet</span>");

    createText("<a href='https://github.com/Nikhil-Nirmal' target='_blank' rel='noopener' class='projectTitle'><i class='fab fa-github white'></i> All code on github.com/Nikhil-Nirmal</a>");
    return;
  }

  if (value === "about me" || value === "about" || value === "whoami") {
    trueValue(raw);
    createText("Hello, my name is Nikhil ;)");
    createText("Software developer building AI-powered applications — <span class='blue'>Python, FastAPI, LangChain and React</span> — with a focus on LLM APIs, RAG and tool calling.");
    createText("B.E. Computer Engineering, 2025. Previously a Python developer intern and a teaching assistant to 70+ students.");
    createText("<span class='hint'>Type <span class='blue'>ask</span> followed by a question to dig deeper.</span>");
    return;
  }

  if (value === "skills") {
    trueValue(raw);
    createCode("Generative AI", "LLM APIs (OpenAI, Azure OpenAI, Gemini), RAG, embeddings, vector databases (FAISS, Chroma), LangChain, LangGraph, prompt engineering, tool calling, LLM output evaluation.");
    createCode("Programming &amp; data", "Python, SQL (MySQL), Pandas, NumPy, Scikit-learn, Matplotlib, Firebase.");
    createCode("Web", "TypeScript, JavaScript, React.js, FastAPI, REST APIs, HTML, CSS, Tailwind.");
    createCode("Engineering", "Git, GitHub, Docker, CI/CD, Postman, testing and validation, technical documentation.");
    return;
  }

  if (value === "experience") {
    trueValue(raw);
    createCode("Python Developer Intern — Q Spyders, Ahmedabad", "Jul 2025 – Jun 2026. Python scripting and OOP modules, data cleaning and analysis with Pandas and NumPy.");
    createCode("Teaching Assistant — M. G. Institute of Technology", "2023 – 2024. Mentored 70+ students across OOP (Java), Advanced Java and Web Programming.");
    createCode("B.E. Computer Engineering — M. G. Institute of Technology, Navsari", "2021 – 2025. CGPA 8.27 / 10.");
    createCode("Certifications", "Microsoft Azure AI Fundamentals (AI-900) · Introduction to LangGraph (LangChain Academy) · HackerRank JavaScript (Intermediate &amp; Basic).");
    return;
  }

  if (value === "social" || value === "social -a") {
    trueValue(raw);
    createText("<a href='https://github.com/Nikhil-Nirmal' target='_blank' rel='noopener'><i class='fab fa-github white'></i> github.com/Nikhil-Nirmal</a>");
    createText("<a href='https://www.linkedin.com/in/nikhil-nirmal-1a6bb420b/' target='_blank' rel='noopener'><i class='fab fa-linkedin-in white'></i> linkedin.com/in/nikhil-nirmal</a>");
    createText("<a href='https://www.instagram.com/nikhil_nirmal__/' target='_blank' rel='noopener'><i class='fab fa-instagram white'></i> instagram.com/nikhil_nirmal__</a>");
    return;
  }

  if (value === "contact") {
    trueValue(raw);
    createText("<a href='mailto:nikhilnirmal783@gmail.com'><i class='fas fa-envelope white'></i> nikhilnirmal783@gmail.com</a>");
    createText("<a href='https://www.linkedin.com/in/nikhil-nirmal-1a6bb420b/' target='_blank' rel='noopener'><i class='fab fa-linkedin-in white'></i> linkedin.com/in/nikhil-nirmal</a>");
    createText("<span class='hint'>Based in Navsari, Gujarat, India.</span>");
    return;
  }

  if (value === "clear") {
    app.querySelectorAll("p, section").forEach(e => e.remove());
    return;
  }

  if (value === "ask") {
    trueValue(raw);
    createText("Ask the assistant a question about Nikhil. For example:");
    createCode("ask what AI projects has he built?", "");
    createCode("ask does he have RAG experience?", "");
    createCode("ask how do I contact him?", "");
    return;
  }

  if (value.startsWith("ask ")) {
    trueValue(raw);
    await runAssistant(raw.slice(4).trim());
    return;
  }

  // Not a known command. If it reads like a question, send it to the assistant
  // rather than failing — most visitors won't know the command names.
  if (looksLikeQuestion(raw)) {
    trueValue(raw);
    await runAssistant(raw);
    return;
  }

  falseValue(raw);
  createText(`command not found: ${escapeHtml(raw)}`);
  const suggestion = COMMANDS.find(c => c.startsWith(value.split(" ")[0]));
  if (suggestion) {
    createText(`<span class='hint'>Did you mean: <span class='blue'>${suggestion}</span>?</span>`);
  } else {
    createText("<span class='hint'>Type <span class='blue'>all</span> for commands, or just ask a question in plain English.</span>");
  }
}

function looksLikeQuestion(text) {
  if (text.includes("?")) return true;
  const words = text.split(/\s+/);
  if (words.length < 3) return false;
  const starters = ["what", "who", "how", "why", "when", "where", "which", "does", "do", "is", "are", "can", "has", "have", "tell", "show", "list", "explain"];
  return starters.includes(words[0].toLowerCase());
}

/* -------------------------------------------------------------- assistant -- */

async function runAssistant(question) {
  if (!question) {
    createText("<span class='hint'>Ask something, e.g. <span class='blue'>ask what has he built with LangChain?</span></span>");
    return;
  }

  const thinking = startThinking(app);
  const result = await askAssistant(question);
  thinking.stop();

  const p = document.createElement("p");
  p.className = result.ok ? "answer" : "answer warn";
  app.appendChild(p);

  if (result.ok) {
    await typeOut(p, result.answer);
    if (result.sources && result.sources.length) {
      const src = document.createElement("p");
      src.className = "sources";
      src.textContent = `sources: ${result.sources.join(", ")}`;
      app.appendChild(src);
    }
  } else {
    p.innerHTML = result.answer;
  }

  app.scrollTop = app.scrollHeight;
}

/* ----------------------------------------------------------------- render -- */

function trueValue(value) {
  const div = document.createElement("section");
  div.setAttribute("class", "type2");
  const i = document.createElement("i");
  i.setAttribute("class", "fas fa-angle-right icone");
  const message = document.createElement("h2");
  message.setAttribute("class", "sucess");
  message.textContent = value;
  div.appendChild(i);
  div.appendChild(message);
  app.appendChild(div);
  app.scrollTop = app.scrollHeight;
}

function falseValue(value) {
  const div = document.createElement("section");
  div.setAttribute("class", "type2");
  const i = document.createElement("i");
  i.setAttribute("class", "fas fa-angle-right icone error");
  const message = document.createElement("h2");
  message.setAttribute("class", "error");
  message.textContent = value;
  div.appendChild(i);
  div.appendChild(message);
  app.appendChild(div);
  app.scrollTop = app.scrollHeight;
}

function createText(text) {
  const p = document.createElement("p");
  p.innerHTML = text;
  app.appendChild(p);
  app.scrollTop = app.scrollHeight;
}

function createCode(code, text) {
  const p = document.createElement("p");
  p.setAttribute("class", "code");
  p.innerHTML = text
    ? `${code} <br/><span class='text'> ${text} </span>`
    : `${code}`;
  app.appendChild(p);
  app.scrollTop = app.scrollHeight;
}

open_terminal();
