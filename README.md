<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lore-lockup-dark.svg">
    <img src="docs/brand/lore-lockup.svg" alt="LORE" width="260">
  </picture>
</p>

<p align="center">
  <strong>Read the book. See the story.</strong><br>
  An e-book reader you can ask about the book, without spoilers.
</p>

<p align="center">
  <a href="https://github.com/Jatin-Roopchandani/LORE/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Jatin-Roopchandani/LORE/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue.svg">
  <a href="https://lore.jrvn.site"><img alt="Try it live" src="https://img.shields.io/badge/try%20it-lore.jrvn.site-f0a03c.svg"></a>
</p>

<p align="center">
  <a href="https://lore.jrvn.site">Live site</a> ·
  <a href="docs/guide.md">User guide</a> ·
  <a href="docs/how-it-works.md">How it works</a> ·
  <a href="https://lore.jrvn.site/blog">Blog</a> ·
  <a href="https://github.com/Jatin-Roopchandani/LORE/issues">Issues</a>
</p>

<p align="center">
  <img src="docs/images/read-and-ask.gif" alt="Reading A Study in Scarlet in LORE: a line is clicked, a question asked about it, and the answer arrives with citations beside the story's graph" width="900"><br>
  <sub>A real answer from <em>A Study in Scarlet</em>, sped up. On Gemini's free tier it took under two minutes.</sub>
</p>

LORE is an open-source reader for your own e-books. Read an EPUB or PDF in it,
on a computer or a phone. When you can't remember who someone is, click the line
and ask: LORE answers **from the text itself**, cites the passage behind every
sentence, and never looks past the chapter you're on.

Behind the answers is a **knowledge graph** of each book: its characters,
places, groups and events, and how they connect. You can explore that too.

## Features

### Read
- **A real reader, no AI key needed.** Turn pages or scroll, set the font, size and width, and see your page out of the whole book. On a phone, pages curl as you swipe.
- **Ask from the page.** Click a sentence or select a passage and ask about it, or just "What is this?". A citation in an answer opens the book at that passage.
- **Your library.** Covers, grid and list views, search, sorting, and filters by world, author, reading and processing.
- **KOReader sync.** Your place follows you between LORE and your e-reader, through KOReader's free server or your own (Kavita, Komga, Booklore, Calibre-Web Automated).
- **Free classics.** Search Project Gutenberg from the Add book dialog and start reading.

<p align="center">
  <img src="docs/images/library.png" alt="The Library: book covers with reading progress and processing state, beside filters for worlds, reading, processing, series and author" width="900">
</p>

### Ask
- **Answers you can check.** Every sentence cites its passage, and a second pass cuts what the book doesn't say.
- **Never a spoiler.** LORE asks how much you've read, then follows you from chapter to chapter. Answers, the graph, profiles and timelines all stop there: later chapters are never retrieved, so the model never sees them.
- **Across a series.** Put a series in one *world* and ask how a character changes from the first book to the fifth.
- **Deep dives.** Long, sectioned analyses with LORE's reading, the other side, and what the books leave open, all cited.

### Explore
- **The graph.** Click a character for their profile, story timeline and relationships, family included, each with the passage behind it. Click a link to see what connects two people, or find the path between any two.

### Your books, your model
- **Bring your own model.** Gemini (the free tier works), Claude or OpenAI, or one you run yourself. Embeddings run locally on Ollama by default.
- **You decide what is processed.** LORE tells you about how long a book will take before you start it. Prefer not to be asked? Turn on automatic processing.
- **Use it from Claude.** An MCP server lets claude.ai, Claude Desktop, Claude Code or any MCP client search your library and ask LORE questions.
- **Self-host it** for yourself and the people you add, or use the hosted site. Each reader's library is private.

<p align="center">
  <img src="docs/images/explore.png" alt="Explore: a character's profile, with the passages behind it, beside the graph of the story so far" width="900">
</p>

## Try it

The fastest way is the hosted site at **[lore.jrvn.site](https://lore.jrvn.site)**.
It's free and open to everyone: sign in with Google, GitHub or a link sent to
your email, add a book and start reading, or try the sample book, *A Study in
Scarlet*, already processed.

When you want to ask about a book, press **Set it up**. You connect a model once
(a free Gemini key works, and the app walks you through it), see about how long
the book will take, and keep reading while it runs.

## Run it yourself

With Docker, for you and the people you add:

```bash
curl -fsSLO https://raw.githubusercontent.com/Jatin-Roopchandani/LORE/main/docker-compose.yml
docker compose up -d
docker compose logs lore | grep "setup code"   # a one-time code
# open http://localhost:8080, enter the code and create the admin account
```

Choose the AI model on the admin page: Gemini, Claude or OpenAI with your key,
or a model you run yourself (llama.cpp's llama-server, vLLM, LM Studio,
Ollama). Each person you add gets their own private library. The
[self-hosting guide](docs/self-hosting.md) covers requirements, a local model
step by step, adding people, upgrades, backups, HTTPS and troubleshooting.

### From source

For development, or a single-user install with no Docker.

**Prerequisites:** [Python 3.12+](https://www.python.org/downloads/),
[uv](https://docs.astral.sh/uv/getting-started/installation/),
[Node.js 18+](https://nodejs.org/) and [Ollama](https://ollama.com/download).

```bash
# 1. The local embedding model (keep Ollama running)
ollama pull nomic-embed-text

# 2. Install
git clone https://github.com/Jatin-Roopchandani/LORE.git
cd LORE
uv sync

# 3. Build the web app (once)
cd web && npm install && npm run build && cd ..

# 4. Start it
uv run lore ui
```

Open **http://127.0.0.1:8766**, press **Add book**, choose an EPUB or PDF you own
and start reading. **Set it up** connects Gemini, Claude, OpenAI or a local model
and processes the book; a novel takes a while on Gemini's free tier.

Prefer the command line? `lore ingest`, `lore process` and `lore ask` do the
same, and `lore doctor` checks the setup; see the [user guide](docs/guide.md).

No cloud key? Run every step on your own model (llama-server, vLLM, LM Studio or
Ollama): see [Running fully local](docs/guide.md#running-fully-local).

## Use it from Claude

LORE runs an MCP server, so Claude can search your library and ask LORE
questions with your reading position applied:

- **Hosted site:** in claude.ai, open Settings → Connectors → *Add custom connector* and paste `https://lore.jrvn.site/mcp`.
- **Self-hosted:** run `uv run lore mcp` (stdio) or `uv run lore mcp --http`.

Step by step: [Use your ebook library in Claude](https://lore.jrvn.site/blog/use-your-ebook-library-in-claude) and the [user guide](docs/guide.md#ask-lore-from-an-mcp-client).

## How it works

```
book (EPUB/PDF) → chapters & passages → LLM extraction → entity resolution
               → Kuzu graph + LanceDB vectors + story beats

question → story map of what you've read → the answer, and the sections that show it
         → claims, each quoting a passage → check every claim → cited prose
```

The story map is every story beat up to your chapter, in story order. One call
reads it, decides the answer and plans the sections; each is then written from
its own passages. If that can't be done, LORE falls back to searching the graph
and the passages directly.

Reading progress becomes a per-book chapter cap applied as a prefilter on every
vector search, graph query and profile, so later chapters are never retrieved.
Behaviour changes ship behind switches, each judged by blind paired evals on
held-out questions. The full pipeline, models and design decisions are in
[How LORE works](docs/how-it-works.md).

**Stack:** Python, FastAPI, Kuzu (graph), LanceDB (vectors), SQLite and
Postgres, Ollama (embeddings), React and TypeScript. The hosted site runs on
Docker Compose behind a Cloudflare Tunnel ([deploy/](deploy/)).

## Project status

LORE is young. It works end to end on full novels and series, and the
test suite (4,800+ server tests, 1,000+ web tests) runs on every push. Known
limits: answers are only as good as the extraction, long series take a while to
process, books must be EPUB or PDF without DRM, and the reader hasn't been tested
on iPhone or iPad yet.

## Contributing

Bug reports, ideas and pull requests are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md) for setting up a development environment and
running the tests. To report a security issue, please follow
[SECURITY.md](SECURITY.md) rather than opening a public issue.

## License

[MIT](LICENSE) © Jatin Roopchandani
