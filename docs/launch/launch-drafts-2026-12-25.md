# AIWA v1.1.0 — Пакет черновиков публичного анонса (2026-12-25)

> **СТАТУС: ЧЕРНОВИКИ (УРОВЕНЬ B — НЕ ПУБЛИКОВАТЬ БЕЗ ЯВНОГО «ОК» ВЛАДЕЛЬЦА)**
>
> Все тексты ниже выверены по фактам (`lozhechkin/aiw@v1.1.0`, `https://aiwa.build`, `https://t.me/aiwacommunity`) и написаны с учётом голосовых правил владельца (`lozhechkin-writing` для русского, `lozhechkin-english-proofread` для английского). Без секретов, без внутренних имён проектов (AD-9/AD-10).
>
> **Медиа для прикрепления к постам (уже в R2 CDN и GitHub Releases `media-v1`):**
> - Вертикальный трейлер 9:16 (RU): `https://media.aiwa.build/v1/01-trailer-9x16.ru.mp4`
> - Вертикальный трейлер 9:16 (EN): `https://media.aiwa.build/v1/01-trailer-9x16.mp4`
> - Горизонтальный трейлер 16:9 (EN): `https://media.aiwa.build/v1/01-trailer-16x9.mp4`
> - Карточка превью (1200×630): `https://aiwa.build/assets/og-aiwa.png`

---

## 1. Telegram / LinkedIn (Русский · голос `lozhechkin-writing`)

# О праве собственности на собственную память (и почему я выложил AIWA в open source)

> **«Чужим умом не проживёшь, а чужой записной книжкой — и подавно.»**
> **Народная мудрость (ну, почти)**

Начну, как водится, издалека. За последние два года мы все пересели на AI-инструменты: Claude, ChatGPT, Codex, Gemini, Cursor, OpenCode, локальная Ollama — у кого какой зоопарк. Инструменты прекрасные, спору нет. Но есть одна смешная (и слегка раздражающая) деталь: почти вся наша рабочая память — решения, черновики, договорённости, контекст проектов — оказалась заперта внутри чужих веб-чатов.

Это как арендовать меблированную квартиру и записывать все важные мысли мелом прямо на обоях. Пока живёшь — удобно. Решил переехать, кончилась квота у провайдера или вышла модель в два раза умнее — и ты стоишь на лестничной клетке с пустыми руками и объясняешь новому агенту с нуля, кто ты, чем занимаешься и почему мы в прошлый вторник отказались от этой архитектуры.

А рядом с этим выросла вторая беда, которую я для себя называю **Token Tax** — «налог на токены». Одноразовые API-ключи, которые показываются один раз и протухают в самый неподходящий момент; бесконечное копирование секретов по десяти конфигам; вечный страх, что очередной агент случайно закоммитит `.env` или сольёт ключ в лог. Слишком много тупой и непродуктивной возни вокруг того, что должно просто работать.

Несколько месяцев я собирал для себя простое решение — и в итоге выложил его в open source под MIT. Называется **AIWA** (*AI Workspace AIWA*, рекурсивно в духе GNU, и просто «Айва» — потому что живое, а не очередное корпоративное AI-что-то-там).

Сразу оговорюсь, чем AIWA **не** является (потому что знакомые при первом разговоре сразу спрашивают: «Так это же OpenCode / Pi / Herdr / Hermes / JetBrains Air?»). Нет. AIWA — не новый агент, не очередная IDE и не облачный комбайн.

AIWA — это открытый слой рабочего пространства **под** теми агентами, которыми вы уже пользуетесь. Как рабочий стол, за который может сесть любой мастер.

Устроено всё до неприличия просто:
1. **Память — ваша, в обычных файлах Markdown + Git.** Четыре понятных файла (`AGENTS.md`, `PROJECT.md`, `TASKS.md`, `HANDOFF.md`) и нулевые зависимости (чистый Python 3.9+ stdlib). Никакой закрытой базы, никакой телеметрии, никакого SaaS lock-in.
2. **Нейросети — сменные двигатели.** Упёрлись в лимит Claude посреди задачи? Делаете `aiwa close`, получаете короткий проверяемый `HANDOFF.md` в Git и продолжаете ровно с того же места в Codex, Gemini, Cursor или локальной Ollama.
3. **Модульность по принципу Arduino / Lego.** Ядро ставится за две минуты и решает одну конкретную задачу — переносимую память. А дальше, если захочется, пристёгиваете только нужные модули: роутер локальных и облачных LLM, учёт подписок и TCO, Second Brain Wiki, аудит секретов и сроков жизни токенов (`vault check-expiry`) по схеме *Eliminate → Isolate (Agent-Blind Hub) → Audit*.

Понимаю, что про любой инструмент в интернете сегодня кричат «революция» (у меня самого на это слово лёгкая аллергия). Здесь никакой революции нет — просто здравый смысл, приземлённый в файлы, Git и открытый код. Работает у меня в бою каждый день; всё, что можно было отделить от личных контуров, вынесено наружу честно, с разметкой «работает сегодня» и «в плане».

Посмотреть демо, покрутить конструктор модулей и сравнение с другими инструментами можно здесь: https://aiwa.build
Исходники (`v1.1.0`, MIT): https://github.com/lozhechkin/aiw
Вопросы, критика и идеи, какие модули выносить следующими — в открытой группе сообщества: https://t.me/aiwacommunity

*(К посту прикрепить вертикальный 60-секундный трейлер `01-trailer-9x16.ru.mp4`.)*

Память должна переживать провайдеров. Попробуйте — и расскажите, где жмёт.

---

## 2. LinkedIn (English · voice `lozhechkin-english-proofread`)

I just open-sourced **AIWA** (*AI Workspace AIWA*, `v1.1.0`, MIT) — the plain Markdown + Git workspace layer I use daily underneath all my AI agents.

The problem it solves is simple. Most of us now bounce between Claude Code, Codex, Gemini, Cursor, OpenCode, and local Ollama. The models keep getting better, yet our project memory, decisions, and handoffs stay trapped inside closed chat silos. Hit a quota limit mid-task, or decide to switch models next month, and you start from scratch.

The second annoyance is what I call the **Token Tax** — one-time API keys that expire without warning, manual setup across unfamiliar dashboards, and the constant risk of an agent reading or leaking `.env` secrets.

AIWA is not another coding agent, IDE, or SaaS wrapper. It is the open, vendor-neutral workspace layer underneath the tools you already run:

1. **Plain Markdown + Git core (zero dependencies, Python 3.9+ stdlib):** `AGENTS.md`, `PROJECT.md`, `TASKS.md`, and `HANDOFF.md`. When Model A hits a cap, run `aiwa close` and resume cleanly in Model B without copying chat logs.
2. **Modular Lego extensions (start with one problem):** Add only what you need — a declarative LLM router (`$0` local Ollama + subscriptions), TCO / subscription tracking, a Second Brain Wiki with fail-closed sensitivity slices, and a `vault-and-secrets-guard` module (`vault check-expiry` + Agent-Blind Hub pattern).
3. **Zero telemetry and zero lock-in:** Your files stay on your hardware and in your own Git repos.

Live demo, honest ecosystem comparison (OpenCode, Pi/OMP, Herdr, Hermes, JetBrains Air, Cursor), and 1-prompt agent install: https://aiwa.build
GitHub (`v1.1.0`, MIT): https://github.com/lozhechkin/aiw

*(Attach vertical trailer `01-trailer-9x16.mp4` or wide trailer `01-trailer-16x9.mp4`.)*

If you run more than one AI tool daily, I would love to hear how you handle cross-model handoffs and token sprawl. What breaks first in your setup?

---

## 3. Hacker News — Show HN (English · direct technical tone)

**Title:** `Show HN: AIWA – Plain Markdown + Git workspace layer underneath your AI agents`
**URL:** `https://aiwa.build` (or `https://github.com/lozhechkin/aiw`)

**First comment (author note):**

Hi HN,

I built AIWA (AI Workspace AIWA, MIT, pure Python 3.9+ stdlib, zero third-party dependencies) because I got tired of two things while working across Claude Code, Codex, Gemini, Cursor, OpenCode, and local Ollama:

1. **Context lock-in:** Decisions, specs, and project state lived inside vendor chat histories. Every time I hit a session quota or wanted a different model for review vs. implementation, I had to re-explain the project.
2. **The "Token Tax":** Chasing expiring one-time API tokens across dashboards and worrying about agents touching `.env` files.

AIWA is intentionally **not** a coding agent, IDE, or hosted memory server. It is a thin, plain-text workspace layer underneath whatever agent you already use:

- **Core (`aiwa` CLI, zero deps):** Scaffolds a portable tree (`AGENTS.md`, `PROJECT.md`, `TASKS.md`, `HANDOFF.md`) with `aiwa setup`, `aiwa close`, `aiwa start`, `aiwa doctor`, and `aiwa check`. Handoffs are short, diffable Markdown checkpoints in Git, not scraped chat transcripts.
- **Optional modules (`modules/`):** Declarative LLM router (`$0` local Ollama + cloud subscriptions with fail-closed sensitivity levels), source-cited AI pricing/TCO registry, Second Brain Wiki with sensitivity slicing (`public` / `personal` / `confidential` / `secret`), and `vault-and-secrets-guard` (`.env`/Git audit + `vault check-expiry` metadata tracker + Agent-Blind Hub pattern so agents trigger deploys/actions without ever seeing raw credentials).

We also put together a direct comparison page (`/faq/`) explaining how AIWA pairs with (rather than replaces) OpenCode, Pi/OMP, Herdr, Hermes, Cline Memory Bank, Basic Memory, and JetBrains Air.

Site & interactive demo: https://aiwa.build
Repo (`v1.1.0`, MIT): https://github.com/lozhechkin/aiw

Happy to answer questions on the design trade-offs (especially why plain Markdown + Git beat vector DBs for my daily workflow, and where it falls short).

---

## 4. Reddit Drafts

### 4a. `r/LocalLLaMA`

**Title:** `I open-sourced AIWA (MIT, zero-dep Python): plain Markdown + Git memory layer + local Ollama/cloud routing so you can swap models mid-task`

**Body:**

Sharing a toolkit I have been running daily and just cleaned up for open source (`v1.1.0`, MIT): **AIWA** (AI Workspace AIWA).

I run local Qwen/Ollama models for drafts, batch triage, and private notes, and frontier cloud models (Claude/Codex/Gemini) when I need heavy lifting. The annoying part was always moving project context cleanly between local and cloud sessions without leaking private files or maintaining a vector DB daemon.

What AIWA actually is (pure Python 3.9+ stdlib, zero external dependencies):
- **Portable core:** `AGENTS.md`, `PROJECT.md`, `TASKS.md`, `HANDOFF.md` in plain Markdown + Git. When you switch from a cloud model to local Ollama (or vice versa), `aiwa close` writes a concise handoff checkpoint and the next model picks up from `HANDOFF.md`.
- **`modules/llm-router`:** Declarative YAML pool combining `$0` local Ollama endpoints with cloud subscriptions and fail-closed sensitivity routing (`secret` and `confidential` stay strictly local).
- **`modules/second-brain-wiki`:** Plain-text personal wiki with `wiki_tool.py slice --max-sensitivity personal` so cloud agents only see what they are allowed to see.
- **`modules/vault-and-secrets-guard`:** Read-only `.env`/Git secret scanner + `vault check-expiry` to track expiring API tokens without exposing values to agents.

No telemetry, no SaaS account, no Docker required for core. Works alongside OpenCode, Claude Code, Codex, Cursor, or raw Ollama.

Site & interactive stack builder: https://aiwa.build
GitHub (`v1.1.0`): https://github.com/lozhechkin/aiw

Curious how others here split work between local Ollama and frontier APIs without losing track of project state.

---

### 4b. `r/ClaudeAI`

**Title:** `Built an open-source Markdown + Git handoff layer (MIT, zero deps) so hitting Claude's session cap doesn't derail a task`

**Body:**

Like many people here, I use Claude Code as my primary driver, and the most disruptive moment is hitting a session limit halfway through a complex task — or wanting a second pair of eyes from Codex, Gemini, or local Ollama without copy-pasting half a chat thread.

I open-sourced the lightweight workspace convention + zero-dependency Python CLI I built for this: **AIWA** (`v1.1.0`, MIT).

How it works in practice:
- Every project keeps 4 plain Markdown files in Git (`AGENTS.md`, `PROJECT.md`, `TASKS.md`, `HANDOFF.md`).
- When a session wraps or hits a cap, `aiwa close` writes a structured, diffable `HANDOFF.md` (decisions made, files touched, exact next step, open questions).
- Open another tool (Codex, Gemini, Cursor, OpenCode, or a fresh Claude session later), point it at the repo, and it resumes immediately from `HANDOFF.md` + `TASKS.md`.
- Optional modules include a `.env`/Git secrets guard + expiring-token tracker (`vault check-expiry`) to cut down on what I call the "Token Tax" when juggling multiple AI tools.

It is not a Claude replacement or wrapper — it is just the plain-text desk underneath your existing tools. Zero telemetry, MIT licensed.

Interactive 4-step handoff walkthrough + FAQ: https://aiwa.build
GitHub: https://github.com/lozhechkin/aiw

*(Optional: attach 60s vertical trailer `01-trailer-9x16.mp4`.)*

---

## Чек-лист перед публикацией (остаётся на владельце, уровень B)

- [ ] Проверить и при желании подправить формулировки в постах 1–4.
- [ ] Подтвердить, какую ссылку вести главной на Show HN (`https://aiwa.build` vs `https://github.com/lozhechkin/aiw`).
- [ ] Прикрепить `01-trailer-9x16.ru.mp4` (для RU Telegram/LinkedIn) и `01-trailer-9x16.mp4` / `01-trailer-16x9.mp4` (для EN LinkedIn).
- [ ] Опубликовать вручную после финального «ок» — агент в соцсети ничего не постит автономно.
