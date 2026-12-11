# Fahiem — Intelligent Customer Support Assistant

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![AWS](https://img.shields.io/badge/AWS-ALB%20%7C%20EC2%20%7C%20S3-orange)
![Terraform](https://img.shields.io/badge/Terraform-IaC-purple)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20App-red)

**Fahiem (فهيم)** is an Arabic (Egyptian dialect) customer support assistant and ticket escalation portal powered by hybrid Retrieval-Augmented Generation (**RAG**) and Large Language Models (**LLM**), provisioned on **AWS** using **Terraform**.

<p align="center">
  <img src="docs/screenshots/01-dashboard.png" alt="Fahiem dashboard and grounded chat" width="860">
</p>

## Table of Contents
- [Overview & Features](#overview--features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Local Setup Guide](#local-setup-guide)
- [Terraform & AWS Deployment](#terraform--aws-deployment)
- [Evaluation & Sample Queries](#evaluation--sample-queries)
- [Knowledge Base, Index and Evaluation Figures](#knowledge-base-index-and-evaluation-figures)
- [Screenshots & Demo](#screenshots--demo)
- [Team & Roles](#team--roles)
- [Limitations & Future Work](#limitations--future-work)
- [License](#license)

## Overview & Features
- **Hybrid RAG Retrieval (`core/rag.py`):** Combines character n-gram TF-IDF lexical matching (`2-4` n-grams with Arabic text normalization) and dense semantic search via **FAISS** (`paraphrase-multilingual-MiniLM-L12-v2`). Chunk counts scale dynamically with `data/kb.json`: the current knowledge base (120 records, 394 paraphrase variants) produces `634` chunks, two per record (question with answer, and the question alone) plus one per paraphrase. Results are filtered by mode-specific thresholds (`_DEFAULT_MIN_SCORE`, configurable via `RAG_MIN_SCORE`).
- **Grounded LLM Generation (`core/llm.py`):** Calls **Groq** (`temperature=0.2`) under strict `SYSTEM_PROMPT` rules to answer solely from retrieved FAQ context, preserve service category boundaries (mobile internet, home internet, landline, billing/balance), avoid guessing prices or rules, and return a clear fallback when information is missing or ambiguous.
- **Customer Support & Escalation Portal:** Provides an interactive Arabic chat interface, knowledge-base analytics overview, feedback actions (`اتحلت مشكلتي ✓` / `لسه محتاج مساعدة`), and escalation to human support (`اطلب موظف خدمة العملاء`).
- **Infrastructure as Code (`Terraform`):** Provisions the AWS deployment stack, including networking (VPC, public and private subnets, NAT gateway), an Application Load Balancer (**ALB**), **EC2** running `support-chat.service` on port `8501`, and **S3** for the index and ticket storage.

## Architecture

```mermaid
flowchart LR
    U[Customer / Agent] --> ALB[AWS Application Load Balancer]
    ALB --> EC2[EC2 Instance - Port 8501<br/>support-chat.service + Streamlit]
    EC2 --> RAG[Hybrid RAG<br/>TF-IDF + FAISS]
    RAG --> KB[(KB / Index<br/>data/kb.json & Local Index)]
    EC2 --> LLM[Groq LLM<br/>Strict Context Prompt]
    LLM --> EC2
    EC2 --> U
    S3[(S3 Bucket)] -. built index & tickets .-> EC2
```

> The knowledge base is always read from `data/kb.json` in the repository, never from S3. `RAG_USE_S3` only covers the built index: with `RAG_USE_S3=1` and no local index yet, the app downloads `index/meta.json` and `index/faiss.index` from S3; the index is rebuilt locally whenever `kb.json` changes. With `RAG_USE_S3=0` nothing is read from or written to S3.

## Tech Stack
- **Runtime & Language:** Python 3.10+
- **Frontend & App Layer:** Streamlit
- **Retrieval & ML:** scikit-learn (TF-IDF), faiss-cpu / faiss, sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`), numpy
- **LLM Provider:** Groq API
- **Cloud & IaC:** Terraform, AWS ALB, AWS EC2, AWS S3

## Local Setup Guide

### 1. Clone and Create Virtual Environment
```bash
git clone https://github.com/MalakMohamed05/Fahiem.git
cd Fahiem
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate
```

Install dependencies:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure Environment Variables (`.env`)
Create a `.env` file in the repository root and set your configuration values:

```env
GROQ_API_KEY=your_groq_api_key_here
RAG_MODE=lexical
RAG_MIN_SCORE=0.39
RAG_USE_S3=0
S3_BUCKET=your_s3_bucket_name
AGENT_PASSWORD=your_agent_password
```

> These are the values the shipped system was evaluated with (`RAG_MODE=lexical`, `RAG_MIN_SCORE=0.39`). Keep them to reproduce the numbers in the evaluation section.
>
> `S3_BUCKET` is read by `core/s3.py` as `AWS_S3_BUCKET` or `S3_BUCKET`. With `RAG_USE_S3=0` nothing is read from or written to S3, so the bucket name can stay a placeholder locally.

> Optional: set `HF_TOKEN` for higher Hugging Face Hub download rate limits.
>
> **Important:** never commit your `.env` file. Make sure `.env` is listed in `.gitignore`.

### 3. Build the Index and Run Streamlit Locally
```bash
python -c "from core.rag import build_index; build_index()"
streamlit run app/chat.py
```

> The agent dashboard is the second Streamlit page, `app/pages/agent.py`. It appears in the sidebar and asks for `AGENT_PASSWORD`.

## Terraform & AWS Deployment

> Prerequisite: configure your AWS credentials first (for example, `aws configure`).
>
> The app needs `GROQ_API_KEY` at runtime. `terraform/terraform.tfvars.example` carries it inside `extra_env`; put the real key there, so `user_data.sh.tpl` writes it into the instance's `.env` on first boot.

### 1. Provision Infrastructure
Configure the required Terraform variables (such as AWS region, instance type, network/security settings, and bucket naming via `terraform.tfvars` or `-var` flags), then run:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

### 2. Retrieve the ALB DNS Name After Apply
```bash
terraform output
```

Open the ALB DNS URL returned by the Terraform outputs in your browser to access the live deployment.

### 3. Update the Knowledge Base & Restart the Service on EC2
The knowledge base ships in the repository at `data/kb.json`, and that local file is what the app loads at runtime. S3 holds the built index and the ticket store, and the app writes those itself (`index/meta.json`, `index/faiss.index`, `tickets/`).

So when `data/kb.json` changes, pull the code on the host, rebuild the index so it matches, and restart the service:

```bash
cd /home/ubuntu/support-chat
source /home/ubuntu/venv/bin/activate
git pull
python -c "from core.rag import build_index; build_index()"
sudo systemctl restart support-chat.service
sudo systemctl status support-chat.service --no-pager
```

### 4. Tear Down Resources
When finished with the environment, destroy the provisioned resources to avoid ongoing cloud charges:

```bash
terraform destroy
```

## Evaluation & Sample Queries

**Retrieval Tuning (`eval.rag_test`):** Default thresholds (hybrid=`0.45`, lexical=`0.35`, dense=`0.60`) were evaluated against test queries and can be adjusted via `RAG_MIN_SCORE`, using `eval.rag_test` metrics (such as Hit@k / retrieval relevance) to balance precision and recall.

**Grounded Arabic Examples:**
- **Direct FAQ query:** `إزاي أعرف رصيدي؟` → returns the documented balance inquiry code and instructions from the knowledge base.
- **Broad / uncovered query:** broad combined queries (e.g. `الفواتير والرصيد`) or unsupported troubleshooting/pricing questions either score below the threshold or trigger a safe fallback (`معنديش رد واضح للمعلومة دي في قاعدة المعرفة...`) rather than a fabricated answer.

## Knowledge Base, Index and Evaluation Figures

| Figure | Value | Where it comes from |
|---|---|---|
| FAQ records | 120 | `data/kb.json` |
| Categories | 8 | `data/kb.json` |
| Paraphrase variants | 394 | the `paraphrases` lists in `data/kb.json` |
| Retrieval chunks | 634 | `build_index()`: 2 chunks per record plus 1 per paraphrase |
| Embedding model (dense path) | `paraphrase-multilingual-MiniLM-L12-v2` | `core/rag.py` |
| Default thresholds per mode | hybrid 0.45, lexical 0.35, dense 0.60 | `core/rag.py`, overridable with `RAG_MIN_SCORE` |
| Configuration evaluated end to end | `RAG_MODE=lexical`, `RAG_MIN_SCORE=0.39` | `eval/final_eval.py` run, 2026-12-11 |
| LLM | `openai/gpt-oss-120b` on Groq, temperature 0.2 | `core/llm.py` |

Check the knowledge-base counts yourself:

```
python -c "import json; d=json.load(open('data/kb.json', encoding='utf-8')); print(len(d), sum(len(r.get('paraphrases') or []) for r in d))"
```

`index/meta.json` caches the chunk text, so rebuild the index once after any change to `data/kb.json` or to the chunk builder:

```
python -c "from core.rag import build_index; build_index()"
```

`data/validate_faq.py` reprints the record and category counts straight from `data/kb.json` (`120` records, `8` categories), so the figures above can be checked without trusting this table.

### Evaluation

- `eval/rag_test.py`: retrieval only. Compares lexical, dense and hybrid, and sweeps the threshold.
- `eval/final_eval.py`: 52 end-to-end cases, 40 in-FAQ (each tied to the record id that should answer it) and 12 out-of-FAQ, all run through the real `core/llm.py::answer()` path.
- `tests/` holds the early LLM checks (`tests/test_llm.py`, `tests/test_error_handling.py`). They call the real model, so they need a live `GROQ_API_KEY` in `.env`; without one they error, which is expected and not a broken build.
- How to run it from the repository root:

```bash
# Retrieval only. No API key, no model calls, finishes in about a second.
python eval/final_eval.py --no-llm

# Full end-to-end run: all 52 questions through core/llm.py::answer().
# Default spacing is 20 s per question, so the run takes about 25 minutes
# on the Groq free tier. Lower --sleep if the rate limit allows it.
python eval/final_eval.py --sleep 20
```

Each run writes a JSON file and a Markdown report into `eval/results/`. If a run is interrupted, `--resume` picks up from the last results file, and `--limit` / `--start` evaluate a slice.

- Last full run, 2026-12-11, `RAG_MODE=lexical`, `RAG_MIN_SCORE=0.39`, temperature 0.2, one sample per question. `eval/final_eval.py` writes that run's report as a Markdown file next to its JSON; the copy from that run ships beside the repository rather than inside it.

| Metric | Result |
|---|---|
| hit@3 on the 40 in-FAQ questions | 40/40 |
| hit@1 on the 40 in-FAQ questions | 35/40 (88%) |
| Out-of-FAQ refused | 12/12 |
| Answers grounded in the retrieved record | 37/40 (92%) |
| Answers kept inside the FAQ scope | 37/40 (92%) |
| Final decision correct, all 52 questions | 49/52 (94%) |
| Technical errors (API, JSON, validation) | 0 |
| Rate-limit retries | 0 |
| Mean retrieval time | 2 ms |
| Mean reply time | 0.8 s (p95 1.5 s) |
| Tokens | 85,682 prompt + 11,142 completion = 96,824 |

Every one of the 12 out-of-FAQ questions is refused during retrieval, before any model call: the retrieval threshold catches 11 of them, and the competitor-name pre-filter in `core/rag.py` catches the twelfth, a competitor line-price question that used to score 0.56 and reach the model. The 12/12 refusal rate therefore describes the whole pipeline, not the model alone.

The three numbers that are not perfect are honest limits, not regressions: 35/40 hit@1 means the right record is first for 88% of questions and somewhere in the top three for all of them; 37/40 grounded and 37/40 in-scope mean three answers ended with no validated source, because the ids the model cited were not in the retrieved set; 49/52 correct decisions is the end-to-end figure the user actually experiences.

## Screenshots & Demo

### Dashboard & Grounded Chat
The Arabic dashboard with the live chat panel, knowledge-base analytics (120 records, 8 categories, 394 paraphrases), and source citations under each grounded answer.

![Fahiem Dashboard](docs/screenshots/01-dashboard.png)

### Chat Flow: Answer → Resolved / Escalated
Left: a grounded answer with its FAQ source and feedback buttons (`اتحلت مشكلتي ✓` / `لسه محتاج مساعدة`). Middle: the resolved state. Right: escalation to human support with a tracked ticket (`قيد الانتظار`).

![Chat Flow](docs/screenshots/02-chat-flow.png)

### Support Agent Portal
Agents can filter tickets by status, review the full conversation history, write a reply, save it, and close the ticket.

![Agent Portal](docs/screenshots/03-agent-portal.png)

## Team & Roles

Developed as a 7-member DEPI team project:

| Member | Role |
|---|---|
| Malak Mohamed | FAQ Data (`data/kb.json` curation and Arabic paraphrases) |
| Doha Abdallah | Customer Chat UI |
| Gannh Gamal | Tickets & Agent Dashboard |
| Elaria Bahy | RAG Retrieval (`core/rag.py`, hybrid TF-IDF + FAISS indexing and scoring) |
| Fatma Ali | LLM Component & Escalation Rules (`core/llm.py`, prompting, guardrails, escalation logic) |
| Mohamed Magdy | AWS Infrastructure & Deployment (Terraform provisioning of the full AWS stack: VPC, subnets, ALB, EC2, S3, and service deployment) |
| Mostafa Osama | Evaluation & Documentation (`eval.rag_test` and project documentation) |

## Limitations & Future Work
- **Broad or multi-intent queries:** short or combined queries may score below retrieval thresholds or lack dedicated FAQ entries. Expanding `data/kb.json` and tuning `RAG_MIN_SCORE` on `eval.rag_test` improves coverage safely.
- **Competitor questions:** a pre-filter refuses questions that name another operator (Vodafone, Etisalat, Orange) and returns the standard fallback. It also catches a legitimate question like moving a line over from another operator, so adding transfer FAQs to `data/kb.json` is the next step there.
- **Portal auth:** the agent dashboard is protected by a single shared password (`AGENT_PASSWORD`), not per-agent accounts or roles. Per-user authentication, role controls and an audit trail are future work. Tickets themselves already persist, in S3 when `RAG_USE_S3=1` and in local JSON files otherwise.
- **Deployment:** infrastructure is provisioned with Terraform, but application updates are still a manual `git pull` plus a service restart; automated CI/CD is future work.

## License
This project is provided for educational and demonstration purposes as part of the DEPI program. Add a `LICENSE` file if you intend to apply a specific open-source license.
