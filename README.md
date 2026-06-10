# Repolyze

Repolyze is a repository analysis and summarization tool that clones Git repositories, extracts structural metadata, computes code hotspots, indexes symbols, and generates AI-powered repository summaries using local LLMs through Ollama.

## Features

* Clone and analyze Git repositories
* Index repository files and detect programming languages
* Compute Git activity metrics:

  * Commit count
  * Author count
  * Code churn
  * Last modification timestamp
* Extract Python symbols:

  * Classes
  * Functions
* Identify repository hotspots
* Generate contextual prompts for code understanding
* Produce repository-level summaries using local LLMs
* FastAPI-based API endpoints for repository exploration

---

## Architecture

```text
Git Repository
       │
       ▼
 Clone Repository
       │
       ▼
 File Indexing
       │
       ▼
 Git Statistics
       │
       ▼
 Symbol Extraction
       │
       ▼
 Repository Database
       │
       ▼
 Prompt Generation
       │
       ▼
 Ollama LLM
       │
       ▼
 Repository Summary
```

---

## Project Structure

```text
repolyze/
│
├── apps/
│   ├── indexer/
│   │   ├── db.py
│   │   ├── models.py
│   │   ├── repo.py
│   │   ├── filescan.py
│   │   ├── gitstats.py
│   │   ├── sym_python.py
│   │   └── indexer.py
│   │
│   └── mcp_server/
│       ├── app.py
│       ├── prompts.py
│       └── llm_backends.py
│
├── data/
├── .venv/
└── README.md
```

---

## Database Schema

### Runs

Stores repository analysis runs.

| Field      | Description           |
| ---------- | --------------------- |
| id         | Run identifier        |
| repo_url   | Repository URL        |
| status     | Processing status     |
| repo_dir   | Local repository path |
| commit_sha | Indexed commit        |

### Files

Stores indexed repository files.

| Field      | Description       |
| ---------- | ----------------- |
| path       | Relative path     |
| language   | Detected language |
| size_bytes | File size         |

### GitFileStats

Stores Git metadata.

| Field            | Description                 |
| ---------------- | --------------------------- |
| commits          | Number of commits           |
| authors          | Number of contributors      |
| churn            | Added + deleted lines       |
| last_modified_at | Last modification timestamp |

### Symbols

Stores extracted Python symbols.

| Field      | Description       |
| ---------- | ----------------- |
| name       | Symbol name       |
| kind       | Function or class |
| path       | Source file       |
| start_line | Starting line     |
| end_line   | Ending line       |

---

## Installation

### Create Virtual Environment

```bash
python -m venv .venv
```

### Activate

Windows:

```bash
.\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Running Ollama

Install Ollama and pull the model:

```bash
ollama pull llama3.2:1b
```

Verify:

```bash
ollama list
```

---

## Repository Analysis Workflow

### Initialize Database

```bash
python -m apps.indexer.indexer init-db
```

### Create Analysis Run

```bash
python -m apps.indexer.indexer create-run https://github.com/<owner>/<repo>.git
```

### Clone Repository

```bash
python -m apps.indexer.indexer clone-run <run_id>
```

### Index Files

```bash
python -m apps.indexer.indexer index-files <run_id>
```

### Compute Git Statistics

```bash
python -m apps.indexer.indexer git-stats <run_id>
```

### Extract Symbols

```bash
python -m apps.indexer.indexer extract-symbols <run_id>
```

---

## Running the API

```bash
python -m uvicorn apps.mcp_server.mcp_server.app:app --host 127.0.0.1 --port 7337 --reload
```

Swagger UI:

```text
http://127.0.0.1:7337/docs
```

---

## API Endpoints

### Repository Information

```http
GET /tools/runs
GET /tools/repo_overview
GET /tools/hotspots
GET /tools/symbols
GET /tools/snippet
GET /tools/prompt-text
GET /tools/prompt-bundle
```

### AI-Powered Analysis

```http
POST /tools/llm/explain-hotspot
POST /tools/llm/explain-repo
```

Example:

```json
{
  "run_id": 1,
  "top_files": 5,
  "model": "llama3.2:1b"
}
```

---

## Example Use Cases

* Repository onboarding
* Codebase exploration
* Technical due diligence
* Hotspot analysis
* Legacy code understanding
* AI-assisted architecture reviews
* Repository documentation generation

---

## Future Improvements

* Multi-language symbol extraction
* Embedding-based code search
* Incremental repository updates
* Dependency graph generation
* Architecture visualization
* Repository comparison
* RAG-based code understanding

---

## License

MIT License
