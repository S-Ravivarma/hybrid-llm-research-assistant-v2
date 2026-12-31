# Hybrid LLM Research Assistant

A full-stack AI research application built using Python, FastAPI, Streamlit, PostgreSQL, and LangChain. It supports AI research conversations, PDF question answering using Retrieval-Augmented Generation (RAG), cloud and local LLM integration, and voice interaction.

**Live Demo:** [Hybrid LLM Research Assistant](https://hybrid-research-app.graybeach-37c668db.centralindia.azurecontainerapps.io/)

## Architecture

```text
User / Browser
      |
  Streamlit UI
      |
  FastAPI Backend
      |
  +-----------+-----------+
  |           |           |
Gemini      Ollama    PostgreSQL
 Cloud      Local      Database
  |           |
  +-----------+
      |
  PDF RAG Pipeline
      |
Text Extraction
      |
Chunking
      |
Embeddings
      |
Similarity Retrieval
      |
Contextual AI Answer

Voice Input -> Faster-Whisper
Voice Output -> Browser Speech Synthesis


Key Features
- Hybrid LLM integration with Google Gemini and local Ollama.
- PDF question answering using Retrieval-Augmented Generation.
- Relevant PDF page citations.
- Persistent conversation history using PostgreSQL.
- Voice input using Faster-Whisper.
- Browser-based voice output.
- Local mode without Gemini fallback.
- Daily message usage limits.
- Document and conversation management.
Technology Stack
Component	Technology
Language	Python
Backend	FastAPI, Uvicorn
Frontend	Streamlit
LLM Framework	LangChain
Cloud LLM	Google Gemini
Local LLM	Ollama, Llama 3 8B
Database	PostgreSQL, Psycopg
PDF Processing	PyPDF
Embeddings	FastEmbed
Speech-to-Text	Faster-Whisper
Numerical Processing	NumPy
Containerization	Docker
Deployment	Azure Container Apps
Database Hosting	Neon PostgreSQL
RAG Workflow
1. Upload a PDF document.
2. Extract text using PyPDF.
3. Split extracted text into overlapping chunks.
4. Generate embeddings using FastEmbed.
5. Store document chunks and metadata in PostgreSQL.
6. Convert the user's question into an embedding.
7. Retrieve relevant chunks using similarity search.
8. Pass retrieved context to the selected LLM.
9. Generate an answer with relevant page references.
Run Locally
Requirements
- Python 3.12
- PostgreSQL
- Ollama (optional, for local LLM)
- Google Gemini API key (for cloud LLM)
1. Clone the repository
git clone https://github.com/S-Ravivarma/hybrid-llm-research-assistant-v2.git
cd hybrid-llm-research-assistant-v2


2. Create virtual environment
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1


3. Install dependencies
pip install -r requirements.txt


4. Configure environment variables
Create a .env file in the project root.
DATABASE_URL=your_postgresql_connection_string
GOOGLE_API_KEY=your_gemini_api_key

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:8b

GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODEL=gemini-3.8-flash

WHISPER_MODEL=small

MAX_MSGS_PER_SESSION_PER_DAY=20
MAX_MSGS_GLOBAL_PER_DAY=300


Replace the placeholder values with your own configuration. Never commit .env or API keys to GitHub.
5. Install local LLM (Optional)
ollama pull llama3:8b


6. Start the application
python run.py


Open:

http://localhost:8501

FastAPI documentation:

http://127.0.0.1:8000/docs
Docker Setup
docker compose up --build


Open http://localhost:8501.

For Ollama running on the host machine, configure:
OLLAMA_BASE_URL=http://host.docker.internal:11434


Deployment
The application is deployed using Azure Container Apps with Neon PostgreSQL.
- Streamlit frontend exposed through Azure ingress.
- FastAPI backend runs internally on port 8000.
- Streamlit runs on port 8501.
- Database and Gemini credentials are configured using Azure secrets.
- Hosted deployment uses Gemini; local Ollama is not configured there.
Live Demo: Open Application
Privacy and Security
- Local mode uses Ollama only, without Gemini fallback.
- Local conversation history is excluded from cloud requests.
- PDF chunks and conversations are stored in the configured PostgreSQL database.
- API credentials are kept outside source code.
- Environment files are excluded from the Docker build context.
- Backend validation and usage limits help control requests.
Important: Local LLM processing does not automatically mean all data is stored locally. If PostgreSQL is hosted remotely, document chunks and conversations are stored there.

The application currently does not include user authentication. Avoid storing confidential company documents in the public deployment.
Testing
The project has passed the following checks:
- 10 automated tests passed.
- Gemini cloud research chat.
- PDF upload, summarization, and page citations.
- PDF follow-up questions.
- Local Llama chat through Ollama.
- Local PDF RAG.
- Local and cloud context isolation.
- Docker image build and environment-file exclusion.
- Azure-hosted application functionality.
Run tests:
pip install -r requirements-dev.txt
$env:TEST_DATABASE_URL="your_empty_test_database_connection_string"
python -m pytest -v


Warning: Use an empty test database. Tests may drop existing test tables. Never use your production database for testing.
Current Limitations
- Scanned PDF OCR is not supported.
- Maximum PDF size: 15 MB.
- Maximum PDF pages: 100.
- Maximum documents per session: 5.
- Long-document summaries use selected sections.
- User authentication is not implemented.
- Local LLM performance depends on available hardware.
Future Improvements
- User authentication and access control.
- Improved document retrieval and reranking.
- OCR support for scanned PDFs.
- Additional LLM provider integrations.
- Production monitoring and observability.
- Improved scalability.
Author
Ravivarman S.

GitHub: S-Ravivarma