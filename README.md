# Fahiem — Intelligent Customer Support Assistant

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![AWS](https://img.shields.io/badge/AWS-ALB%20%7C%20EC2%20%7C%20S3-orange)
![Terraform](https://img.shields.io/badge/Terraform-IaC-purple)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20App-red)

**Fahiem (فهيم)** is an Arabic (Egyptian dialect) customer support assistant and ticket escalation portal powered by hybrid Retrieval-Augmented Generation (**RAG**) and Large Language Models (**LLM**), provisioned on **AWS** using **Terraform**.

## Table of Contents
- [Overview & Features](#overview--features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Local Setup Guide](#local-setup-guide)
- [Terraform & AWS Deployment](#terraform--aws-deployment)
- [Evaluation & Sample Queries](#evaluation--sample-queries)
- [Screenshots & Demo](#screenshots--demo)
- [Team & Roles](#team--roles)
- [Limitations & Future Work](#limitations--future-work)
- [License](#license)

## Overview & Features
- **Hybrid RAG Retrieval (`core/rag.py`):** Combines character n-gram TF-IDF lexical matching (`2-4` n-grams with Arabic text normalization) and dense semantic search via **FAISS** (`paraphrase-multilingual-MiniLM-L12-v2`). Chunk counts scale dynamically with `data/kb.json` (for example, around `296` chunks built from knowledge-base entries and paraphrases). Results are filtered by mode-specific thresholds (`_DEFAULT_MIN_SCORE`, configurable via `RAG_MIN_SCORE`).
- **Grounded LLM Generation (`core/llm.py`):** Calls **Groq** (`temperature=0.2`) under strict `SYSTEM_PROMPT` rules to answer solely from retrieved FAQ context, preserve service category boundaries (mobile internet, home internet, landline, billing/balance), avoid guessing prices or rules, and return a clear fallback when information is missing or ambiguous.
- **Customer Support & Escalation Portal:** Provides an interactive Arabic chat interface, knowledge-base analytics overview, feedback actions (`اتحلت مشكلتي ✓` / `لسه محتاج مساعدة`), and escalation to human support (`اطلب موظف خدمة العملاء`).
- **Infrastructure as Code (`Terraform`):** Provisions the AWS deployment stack (`22` resources), including networking, Application Load Balancer (**ALB**), **EC2** running `support-chat.service` on port `8501`, and **S3** for knowledge-base and index storage.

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
    S3[(S3 Bucket)] -. KB & index assets .-> EC2
```

> When `RAG_USE_S3=1`, the knowledge base and index assets are loaded from S3. With `RAG_USE_S3=0`, the app uses the local `data/kb.json` and a locally built index.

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
RAG_MIN_SCORE=0.45
RAG_USE_S3=0
S3_BUCKET_NAME=your_s3_bucket_name
```

> Optional: set `HF_TOKEN` for higher Hugging Face Hub download rate limits.
>
> **Important:** never commit your `.env` file. Make sure `.env` is listed in `.gitignore`.

### 3. Build the Index and Run Streamlit Locally
```bash
python -c "from core.rag import build_index; build_index()"
streamlit run app.py
```

## Terraform & AWS Deployment

> Prerequisite: configure your AWS credentials first (for example, `aws configure`).

### 1. Provision Infrastructure (22 Resources)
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

### 3. Sync Knowledge Base with S3 & Restart Service on EC2
Upload the updated knowledge-base data to your S3 bucket:

```bash
aws s3 cp data/kb.json s3://<your-s3-bucket-name>/data/kb.json
```

On the EC2 host, pull the latest changes, rebuild the index if needed, and restart `support-chat.service`:

```bash
git pull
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

## Screenshots & Demo

### Dashboard & Grounded Chat
The Arabic dashboard with the live chat panel, knowledge-base analytics (117 FAQs, 8 categories, 62 paraphrases), and source citations on every answer.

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
| Mohamed Magdy | AWS Infrastructure & Deployment (Terraform provisioning across 22 resources, ALB/EC2/S3 setup, service deployment) |
| Mostafa Azab | Evaluation & Documentation (`eval.rag_test` and project documentation) |

## Limitations & Future Work
- **Broad or multi-intent queries:** short or combined queries may score below retrieval thresholds or lack dedicated FAQ entries. Expanding `data/kb.json` and tuning `RAG_MIN_SCORE` on `eval.rag_test` improves coverage safely.
- **Portal persistence & auth:** add persistent ticket storage, authentication/role controls for support agents, and automated CI/CD deployment workflows in future versions.

## License
This project is provided for educational and demonstration purposes as part of the DEPI program. Add a `LICENSE` file if you intend to apply a specific open-source license.
