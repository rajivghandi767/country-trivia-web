# 🌍 Country Trivia Web 🗺️

A full-stack, AI-enhanced web application that tests your knowledge of world geography, built with Django, React, and Google Generative AI.

**Live Site**: [**trivia.rajivwallace.com**](https://trivia.rajivwallace.com)

---

## 📜 Table of Contents

- [📖 About The Project](#-about-the-project)
- [✨ Features](#-features)
- [🔧 Tech Stack](#-tech-stack)
- [🧠 Engineering Challenges & System Design](#-engineering-challenges--system-design)
- [🚀 Deployment & Infrastructure](#-deployment--infrastructure-production)
- [💻 Local Replication](#-local-replication)
- [🎮 How to Play](#-how-to-play)
- [📄 License](#-license)
- [📬 Contact](#-lets-connect)

---

## 📖 About The Project

As an avid traveler and geography enthusiast, I built **Country Trivia Web** as the web-based evolution of my original [Country Trivia CLI project](https://github.com/rajivghandi767/country-trivia-cli). It is designed to challenge users' geography skills by asking them to match countries to their capitals and vice versa.

To elevate the application beyond a simple CRUD app, I integrated **Google's Generative AI (Gemini)**. The AI implementation provides intelligent, context-aware answer grading and powers scheduled offline batch generation of fun facts and multiple-choice quizzes stored in PostgreSQL.

This project demonstrates my self-taught journey into software engineering—highlighting my ability to integrate third-party LLMs into a traditional REST architecture, build a Redis-backed Smart Server / Dumb Client game engine, architect efficient caching strategies, and deploy a robust full-stack application.

---

## ✨ Features

- **Classic Game Modes**: Test knowledge in "Guess the Capital" or "Guess the Country" modes.
- **Dynamic AI Content Generation**: The backend prompts the LLM to generate unique "Did you know?" facts, ensuring no two playthroughs are exactly the same.
- **Pre-Generated AI Quizzes**: Samples 10 multiple-choice questions per run from PostgreSQL pools populated nightly by `trivia-scheduler` across Formula 1, English Premier League, and Caribbean History.
- **State Management & Persistence (Smart Server / Dumb Client)**: The backend (`TriviaSessionEngine` behind `/api/session/`, `/api/session/start/`, `/api/session/answer/`, `/api/session/next/`, and `/api/session/menu/`) persists active game state, question decks, scores, high scores, and accuracy metrics (`status_state`, `is_game_over`, `accuracy_percentage`, `total_count`) in Redis via `HttpOnly` Django sessions with CSRF protection. The React frontend renders server-provided state with zero client-side game logic or `localStorage` scoring, seamlessly surviving page refreshes while deduplicating cross-component portfolio metadata requests (`usePortfolioData`).

---

## 🔧 Tech Stack

### **Backend**

- 🐍 Python 3.14 (Strict Static Typing via `mypy`, `django-stubs`, & `djangorestframework-stubs`)
- 🚀 Django & Django REST Framework
- 🤖 Google GenAI SDK (`google-genai` / Gemini API)
- ⚡ uv (Deterministic Package & Dependency Management)

### **Frontend**

- ⚛️ React 19
- 🔵 TypeScript (Strict Type-Checked ESLint & Vitest)
- 🍃 Tailwind CSS v4 & Vite


### **Database & Infrastructure**

- 🐘 PostgreSQL & Redis (Isolated Database Network)
- 🐳 Docker & Docker Compose
- 🤖 GitHub Actions (CI/CD)
- 🔐 HashiCorp Vault (Secrets Management)
- 🌐 Nginx Proxy Manager (Reverse Proxy) & Cloudflare
- 📈 Prometheus, Grafana, & Alertmanager

---

## 🧠 Engineering Challenges & System Design

Building this application required solving several interesting technical challenges, specifically around optimizing AI usage to ensure a snappy user experience while minimizing API costs:

- **Three-Tiered Grading Architecture**: To balance speed, API cost, and accuracy, I engineered a hybrid grading system that escalates in computational complexity only when necessary.
  - _Tier 1 (Normalized Heuristic)_: User input is first evaluated against a normalized set of acceptable answers (handling capitalization and whitespace). This provides instant, zero-cost, $O(1)$ response times for obviously correct answers.
  - _Tier 2 (Fuzzy String Matching)_: If an exact match fails, the system applies an algorithmic fuzzy matching layer (e.g., evaluating Levenshtein distance). This catches minor typos and misspellings locally, entirely bypassing network overhead.
  - _Tier 3 (AI Semantic Fallback)_: If the answer fails the local heuristic and fuzzy checks, it is routed to the Gemini LLM. The AI acts as a semantic judge, parsing edge cases like native language names or partial geographic matches.

- **Data Integrity, Endpoint Security & Answer-Key Masking (Smart Server / Dumb Client)**: Implementing logic to handle edge cases in geography data (e.g., countries with multiple capitals, recently renamed nations) to ensure the database remains accurately synced with the AI's knowledge base. During active gameplay, `TriviaSessionEngine` keeps full question decks and answer keys strictly server-side in Redis—sending only the active prompt to the browser and revealing answers, feedback, and fun facts atomically on `POST /api/session/answer/`. Standalone `/api/trivia/` payloads also mask target answer fields (`capital` by default, or `name` in country mode). Issue reporting (`POST /api/report-issue/`) is locked down with DRF `ScopedRateThrottle` (`20/hour`) and strict `1000`-character length validation.


### Performance & Scaling

Integrating Large Language Models (LLMs) like Gemini AI into a real-time web application introduces immense latency (5-10s per request) and variable API costs. To achieve a zero-latency user experience, this app implements **Multi-Tiered Heuristics & Materialized Pre-Computation**:

1. **Background Materialization:** The `generate_fun_facts` and `generate_quiz_questions` commands run asynchronously via the in-app `trivia-scheduler` service (`python manage.py run_scheduler`) at off-peak hours (`02:30 AM` `America/New_York`), completely decoupling slow AI generation from the user's web request lifecycle. Gemini calls use SDK exponential-backoff retries (`HttpRetryOptions` — bounded for interactive web requests, more patient for nightly batches) to absorb transient `503` capacity spikes, and quiz pool rotation executes atomically *after* generation succeeds so API errors or duplicates never shrink the question pool.
2. **Deterministic & Fuzzy Graders:** User answers are first evaluated using `O(1)` lookup maps (cached in Redis with a 24-hour TTL) and Levenshtein distance algorithms (RapidFuzz), instantly grading 95% of answers without touching the AI.
3. **Memoized LLM Fallback:** When semantic edge cases necessitate an actual AI evaluation, the validated grading result is cached in Redis for 30 days (`AI_GRADING_CACHE_TTL`) keyed by an MD5 hash of the normalized `(country_name, user_answer)` pair. Identical future guesses bypass the API entirely, capping financial costs and guaranteeing sub-second grading without accumulating unbounded entries.

---

## 🚀 Deployment & Infrastructure (Production)

This project is continuously deployed to my [Home Lab](https://github.com/rajivghandi767/homelab-iac) environment running on a Raspberry Pi 4B, sitting behind a heavily segmented Ubiquiti network.

- **Zero-Trust Network Routing**: Incoming public traffic is proxied through Cloudflare to a UXG-Fiber Gateway, terminating at Nginx Proxy Manager within a strict Homelab VLAN. This prevents lateral access to other subnets.
> [!NOTE]
> **CI/CD Evolution:** This project is deployed using a decentralized **GitHub Actions** edge runner, having migrated from a legacy Jenkins/JVM monolith to optimize compute overhead and security. 
> The legacy Groovy pipelines have been preserved for historical context in the [`archive/jenkins-pipeline`](https://github.com/rajivghandi767/country-trivia-web/tree/archive/jenkins-pipeline) branch.

- **Consolidated Edge Nginx Container**: In production, a multi-stage `trivia-nginx` image compiles and serves the static React SPA directly from `/usr/share/nginx/html` while reverse-proxying `/api/` and `/health/` to `trivia-backend` over HTTP/1.1 keepalive connections—eliminating redundant inner Nginx hops on the Raspberry Pi 4B.
- **Automated Event-Driven CI/CD & In-App AI Scheduler**: GitHub Actions watches the `main` branch. Upon commit, `Test Suite` runs backend unit tests, `mypy .` static type checking, `Dockerfile.prod` + `gunicorn --check-config` verification, and frontend `npm ci` + `eslint` + `tsc -b && vite build` + `vitest` checks, then builds and pushes Docker images to GitHub Container Registry and immediately deploys to the Raspberry Pi via host-serialized (`flock`) rolling restarts (`deploy.yml`). Separately, the containerized in-app `trivia-scheduler` service runs `generate_fun_facts` and `generate_quiz_questions` daily at **`02:30 AM` (`America/New_York`)** inside the production Docker stack, dispatching ✅ success / 🚨 failure embeds directly to `#data-pipeline` (`DISCORD_DATAPIPES_WEBHOOK_URL`) while player bug reports route to `#bug-reports` (`DISCORD_BUG_WEBHOOK_URL`).

- **Secure Secrets & Data Tiering**: API keys (like the Gemini API key) and database credentials are dynamically injected at runtime via HashiCorp Vault. The PostgreSQL database operates on a completely isolated `database` Docker network, ensuring the data layer is fully abstracted from public ingress.
- **Observability**: Real-time application metrics and container health are continuously scraped by Prometheus and visualized on customized Grafana dashboards.

---

## 💻 Local Replication

This section details how to replicate this environment locally. Everything is fully plug-and-play for local development without the need to manually modify `docker-compose.yml` configurations or supply external API keys.

**Note on Gemini API:** A Gemini API key is **not required** for local development. The local seed data scripts handle populating the database with enough mock/cached data for development and testing purposes.

> ⚠️ **Architecture Note:** To ensure strict parity with the production environment and eliminate local dependency issues, this project is exclusively containerized. Please ensure you have Docker installed before proceeding.

### Prerequisites

- 🐳 Docker & Docker Compose

### Getting Started

Local `docker-compose.yml` and `Dockerfile` configurations are already set to build directly from the source code folder for local development rather than pulling registry images. The `docker-compose.yml` is hardcoded to use `.env.example`, so absolutely no environment configuration is required.

**Spin up the stack:**
```bash
docker compose up -d --build
```
*Note: The database migrations and seed data scripts are automatically executed during container startup! This includes bypassing the need for a live Gemini API key.*

**Accessing Local Services:**
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`

---

## 🎮 How to Play

1. Navigate to the application in your browser.
2. Select a game mode: "Guess the Capital", "Guess the Country", or generate an "AI Quiz".
3. Submit your answers and let the tiered system evaluate your accuracy.
4. Learn something new from the generated fun facts!

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

---

## 📬 Let's Connect

**Rajiv Wallace**  
*Self-taught Software Engineer based in NYC (originally from Dominica 🇩🇲). Aviation nerd, Formula One fan, Chelsea FC supporter, and passionate about robust Backend Development and bare-metal DevOps.*

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/rajiv-wallace)
[![Email](https://img.shields.io/badge/Email-EA4335?style=flat-square&logo=gmail&logoColor=white)](mailto:dev@rajivwallace.com)
[![Portfolio](https://img.shields.io/badge/Portfolio-000000?style=flat-square&logo=dev.to&logoColor=white)](https://rajivwallace.com)
