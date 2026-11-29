# Lectoria

**AI-powered literacy assessment and personalized learning activities for primary education.**

Developed by **Team AlpaCrew** during the **Build with Gemini UPC 2026 Hackathon**.

Lectoria is a functional educational MVP that helps primary school teachers transform multimodal literacy evidence into personalized learning activities through generative AI, scientific knowledge retrieval, and human-in-the-loop validation.

The platform is designed to support teachers, not replace their professional judgment.

---

## The Problem

Primary school teachers frequently work with different forms of evidence to understand their students' literacy development.

This evidence may include:

- Handwritten exercises.
- Reading recordings.
- Written responses.
- Classroom observations.
- Completed educational activities.

However, reviewing this information, identifying relevant learning difficulties, and preparing individualized educational materials can require significant manual effort.

Teachers need tools that help organize and interpret learning evidence while preserving their ability to make pedagogical decisions.

---

## Our Solution

Lectoria provides an AI-assisted workflow that transforms classroom evidence into actionable educational activities.

The platform combines multimodal AI, scientific research retrieval, and teacher validation to support personalized literacy development.

Rather than automatically assigning diagnoses or making definitive educational judgments, Lectoria allows teachers to review, correct, and confirm AI-generated observations before creating learning materials.

The resulting activities can be printed, completed by students, and submitted again as evidence for follow-up assessments.

<!-- Add the main product screenshot here. -->

---

## Product Demo

<!-- Add the demo video or recorded demonstration link here. -->

### Student Assessment

<!-- Add assessment interface screenshots here. -->

### AI-Generated Observations

<!-- Add observation review screenshots here. -->

### Teacher Validation

<!-- Add teacher confirmation interface screenshots here. -->

### Personalized Learning Worksheet

<!-- Add an example of the generated PDF here. -->

### Follow-up Assessment

<!-- Add learning follow-up screenshots here. -->

All public demonstrations should use fictional student information.

---

## Core Features

### Multimodal Evidence Processing

Teachers can submit different types of learning evidence:

- Text responses and observations.
- Images of handwritten activities.
- Audio recordings of reading exercises.
- Photographs of completed worksheets.

Gemini processes the submitted evidence and produces structured observations grounded in the provided materials.

### Human-in-the-Loop Validation

AI-generated observations are presented to the teacher for review.

Teachers can:

- Confirm relevant observations.
- Correct inaccurate interpretations.
- Reject unsupported findings.
- Add contextual information.

Only validated observations are used to generate personalized educational activities.

### Scientific Knowledge Retrieval

Lectoria incorporates a curated scientific knowledge base related to literacy development and educational strategies.

The system uses Retrieval-Augmented Generation (RAG) to retrieve relevant research from PostgreSQL and pgvector.

Retrieved information provides additional grounding for the educational activity generation process.

### AI-Powered Activity Generation

A LangChain-based agent generates personalized educational activities using:

- Confirmed assessment observations.
- Relevant scientific knowledge.
- Teacher-provided context.
- Educational requirements and generation constraints.

The generated activity is delivered as a printable A4 PDF worksheet.

### Learning Follow-up

Completed worksheets can be submitted as images to create new assessments linked to previous learning activities.

This establishes an iterative learning workflow in which teachers can review new evidence and adjust subsequent activities.

---

## How It Works

```mermaid
flowchart TD
    A[Teacher submits learning evidence] --> B[Multimodal analysis with Gemini]
    B --> C[Structured learning observations]
    C --> D{Teacher validation}
    D -->|Correct or review| C
    D -->|Confirm| E[Educational AI agent]
    E --> F[Scientific knowledge retrieval]
    F --> G[Personalized learning activity]
    G --> H[Printable PDF worksheet]
    H --> I[Student completes activity]
    I --> J[Teacher uploads new evidence]
    J --> K[Follow-up assessment]
    K --> C
```

The workflow intentionally places teacher validation between evidence analysis and educational activity generation.

If no verifiable observations are available, the workflow stops rather than generating unsupported learning materials.

---

## System Architecture

Lectoria uses a modular architecture that separates the user interface, backend application, AI workflows, database persistence, and document generation.

<!-- Add the complete system architecture diagram here. -->

### Frontend

Provides the teacher-facing interface for:

- Managing assessment workflows.
- Submitting multimodal evidence.
- Reviewing AI-generated observations.
- Confirming educational findings.
- Accessing generated worksheets.
- Submitting follow-up evidence.

### Backend

The FastAPI backend coordinates:

- API request handling.
- Evidence processing.
- Assessment lifecycle management.
- AI model interactions.
- Knowledge retrieval.
- Worksheet generation.
- Database persistence.
- Follow-up assessment relationships.

### AI Layer

The AI layer combines Gemini and LangChain to implement multimodal analysis and grounded educational content generation.

### Data Layer

PostgreSQL stores application data and assessment relationships.

The pgvector extension supports semantic retrieval from the curated scientific knowledge base.

### Document Generation

ReportLab is used to generate printable educational worksheets.

PyMuPDF supports PDF-related processing and document validation.

---

## AI Architecture

Lectoria separates evidence interpretation from educational activity generation to maintain clearer responsibilities and stronger control over AI outputs.

### Stage 1 — Multimodal Evidence Analysis

Gemini analyzes the evidence provided by the teacher and generates structured observations.

The analysis is constrained to the submitted evidence and is not intended to produce clinical diagnoses.

### Stage 2 — Teacher Validation

The teacher reviews the observations before they become inputs for educational activity generation.

This stage introduces an explicit human decision boundary.

### Stage 3 — Agentic Knowledge Retrieval

A LangChain-based agent retrieves relevant scientific knowledge from the vector database.

Retrieved context is combined with validated observations to support educational activity generation.

### Stage 4 — Worksheet Generation

The generated educational content is converted into a printable PDF worksheet.

### Stage 5 — Follow-up Assessment

New student evidence is associated with previous assessments, allowing the teacher to continue the educational workflow.

<!-- Add the AI architecture or agent execution diagram here. -->

---

## Technology Stack

### Backend

| Technology | Purpose |
| --- | --- |
| Python | Primary backend programming language |
| FastAPI | REST API development |
| Pydantic v2 | Data validation and structured schemas |
| SQLAlchemy 2 | Database persistence |
| Uvicorn | ASGI application server |
| uv | Python dependency management |

### Artificial Intelligence

| Technology | Purpose |
| --- | --- |
| Google Gemini | Multimodal evidence analysis |
| LangChain | AI agent development and orchestration |
| LangChain create_agent | Agent execution and tool integration |
| Embeddings | Semantic representation of scientific knowledge |
| RAG | Grounded educational content generation |

### Data & Infrastructure

| Technology | Purpose |
| --- | --- |
| PostgreSQL 16 | Application data persistence |
| pgvector | Vector storage and semantic search |
| Docker | Containerized infrastructure |
| Docker Compose | Local database environment |

### Document Processing

| Technology | Purpose |
| --- | --- |
| ReportLab | PDF worksheet generation |
| PyMuPDF | PDF processing and validation |

### Engineering Tools

| Technology | Purpose |
| --- | --- |
| pytest | Automated testing |
| Ruff | Python code quality and linting |
| GitHub | Version control and collaboration |
| Codex | AI-assisted software development |

---

## Repository Structure

```text
lectoria/
├── .github/
├── backend/
│   ├── data/
│   │   └── knowledge/
│   ├── docs/
│   ├── migrations/
│   └── scripts/
├── frontend/
├── docs/
├── compose.yaml
├── AGENTS.md
├── LICENSE
└── README.md
```

### Main Components

- `backend/`: Backend application and AI workflows.
- `backend/data/knowledge/`: Curated scientific knowledge corpus.
- `backend/migrations/`: Database schema migrations.
- `backend/scripts/`: Supporting scripts, including knowledge ingestion.
- `backend/docs/`: Backend technical documentation.
- `frontend/`: Teacher-facing application.
- `docs/`: Shared contracts and project documentation.
- `AGENTS.md`: Repository-specific development guidance for coding agents.

---

## API Reference

The backend exposes REST endpoints for assessment and worksheet workflows.

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/v1/health` | Application health check |
| POST | `/api/v1/assessments` | Create a multimodal assessment |
| GET | `/api/v1/assessments/{id}` | Retrieve an assessment and its observations |
| POST | `/api/v1/assessments/{id}/confirm` | Confirm or correct assessment observations |
| POST | `/api/v1/assessments/{id}/worksheet` | Generate a personalized worksheet |
| GET | `/api/v1/worksheets/{id}/download` | Download the generated PDF |
| POST | `/api/v1/worksheets/{id}/submissions` | Submit completed learning evidence |

Interactive API documentation is available at:

http://127.0.0.1:8000/docs

<!-- Add Swagger UI screenshots here. -->

---

## Getting Started

### Prerequisites

- Docker and Docker Compose
- Python
- uv
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/AbelChocca/lectoria.git
cd lectoria
```

### 2. Start the Database

```bash
docker compose up -d db
```

### 3. Apply Database Migrations

```bash
docker compose exec -T db psql -U pasito -d pasito < backend/migrations/001_assessments.sql

docker compose exec -T db psql -U pasito -d pasito < backend/migrations/002_pedagogical_worksheets.sql

docker compose exec -T db psql -U pasito -d pasito < backend/migrations/003_worksheet_ownership.sql

docker compose exec -T db psql -U pasito -d pasito < backend/migrations/004_assessment_followup.sql
```

For an existing database, apply only pending migrations.

### 4. Install Backend Dependencies

```bash
cd backend
uv sync
```

### 5. Configure Environment Variables

Create the backend environment configuration:

```bash
cp .env.example .env
```

Configure the required variables:

```env
GOOGLE_API_KEY=your_google_api_key
DATABASE_URL=your_database_connection_string
```

Never commit real credentials or private environment files.

### 6. Ingest the Scientific Knowledge Base

```bash
uv run python scripts/ingest_knowledge.py
```

Knowledge ingestion consumes embedding API quota.

For additional information, see the [Scientific RAG documentation](backend/docs/scientific-rag.md).

### 7. Start the Backend

```bash
uv run uvicorn lectoria.main:app --reload --log-level info
```

The backend will be available at:

http://127.0.0.1:8000

---

## Testing & Code Quality

The backend includes automated tests that use fake dependencies to validate application behavior without requiring live Gemini API calls or a PostgreSQL connection.

Run linting:

```bash
cd backend
uv run ruff check .
```

Run automated tests:

```bash
uv run pytest
```

This approach improves development feedback and reduces unnecessary external API usage during testing.

---

## Responsible AI & Privacy

Lectoria is designed as an educational support tool with explicit limitations.

### Human Oversight

Teachers retain control over the interpretation of learning evidence and the generation of educational activities.

### Evidence Grounding

AI-generated observations should be supported by the provided student evidence.

The system is designed to avoid generating worksheets when no verifiable observations are available.

### Scientific Grounding

Educational recommendations are supported by a curated scientific knowledge base retrieved through RAG.

Retrieval improves grounding but does not guarantee that generated content is always correct.

### No Clinical Diagnosis

Lectoria does not provide:

- Medical or psychological diagnoses.
- Clinical probabilities.
- Definitive classifications of learning disorders.
- Automated decisions about a student's educational future.

### Student Privacy

Private evidence, generated worksheets, and credentials must not be stored in public version control.

Public demonstrations should use fictional student records and synthetic educational evidence.

Additional privacy, security, and institutional requirements would need to be addressed before production adoption in real educational environments.

---

## Engineering Challenges

### Multimodal Processing

Combining text, images, and audio into a consistent assessment workflow.

### Structured AI Outputs

Transforming model-generated observations into structured data that can be validated, persisted, and reviewed.

### Human-in-the-Loop Workflows

Introducing explicit validation states to ensure teachers remain responsible for educational decisions.

### Grounded Content Generation

Combining teacher-confirmed observations with retrieved scientific knowledge to generate relevant learning activities.

### Assessment Traceability

Maintaining relationships between original assessments, generated worksheets, and follow-up evidence.

### Rapid Product Development

Building an end-to-end functional MVP under hackathon time constraints while coordinating backend, frontend, AI, and product requirements.

---

## Development Approach

Lectoria was developed collaboratively during the Build with Gemini UPC 2026 Hackathon.

The team used AI-assisted engineering workflows to accelerate implementation while maintaining explicit technical requirements and shared application contracts.

Development practices included:

- Collaborative version control.
- Backend and frontend responsibility separation.
- API contract definition.
- Modular implementation.
- Repository-specific coding agent instructions.
- Automated backend testing.
- Iterative integration and validation.

The experience demonstrated how coding agents can accelerate software development when combined with clear engineering decisions, domain understanding, and human review.

---

## My Contribution

**Abel Chocca — Backend & Applied AI Development**

My contributions focused on backend development and the integration of AI capabilities into the educational assessment workflow.

Areas of contribution included:

- Backend application architecture.
- REST API development.
- Multimodal evidence analysis with Gemini.
- AI agent integration with LangChain.
- Scientific knowledge retrieval using RAG.
- PostgreSQL and pgvector integration.
- Human-in-the-loop assessment workflows.
- PDF worksheet generation and follow-up assessments.
- Backend integration and testing.

The project was developed collaboratively with Team AlpaCrew, with responsibilities distributed across different areas of the product.

---

## Project Status

**Functional hackathon MVP.**

Lectoria demonstrates an end-to-end educational workflow, from multimodal evidence submission to personalized learning activities and follow-up assessments.

Potential future improvements include:

- Expanded scientific knowledge coverage.
- Formal evaluation with education professionals.
- Improved teacher-facing analytics.
- Stronger authentication and authorization.
- Production-ready evidence storage.
- Enhanced privacy and data protection mechanisms.
- AI output evaluation and observability.
- Cloud deployment and operational monitoring.

The current version is a functional prototype, not a clinically validated or production-ready educational assessment system.

---

## Hackathon

**Build with Gemini UPC 2026**

- Team: AlpaCrew
- Track: Education
- Location: Lima, Peru
- Event: November 27–28, 2026

<!-- Add team or hackathon photographs here. -->

---

## Contributors

Developed collaboratively by **Team AlpaCrew**.

<!-- Add team members, responsibilities, and GitHub profiles here. -->

---

## Contact

**Abel Chocca**

[GitHub](https://github.com/AbelChocca) ·
[LinkedIn](https://www.linkedin.com/in/abel-chocca/) ·
[Email](mailto:abel.chocca.dev@gmail.com)
