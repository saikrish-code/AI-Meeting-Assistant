# AI Meeting Assistant 🎙️

A production-grade, premium desktop application designed for real-time speech transcription, speaker diarization, automated summarization, and interactive semantic Q&A search over local meeting history.

Built completely from scratch using **Python 3.12+**, **CustomTkinter** for a rich dark dashboard UI, **faster-whisper** for speech recognition, and a multi-stream loopback audio engine to record both microphone and system audio.

---

## Key Features

1.  **Dashboard Command Center**: A sleek, dark-themed UI that manages audio streams, hosts meeting timers, and displays live transcripts and summaries as the conversation happens.
2.  **Dual-Channel Audio Mixing**: Captures microphone input and Windows system audio (desktop loopback via WASAPI) simultaneously in independent threads, mixing and processing them on-the-fly.
3.  **Local Speech Transcription**: Uses `faster-whisper` for optimized INT8 CPU/GPU real-time transcription, generating timestamped sentences.
4.  **Speaker Diarization**:
    *   **Advanced Mode**: Integrates `pyannote.audio` speaker clustering models.
    *   **Robust Fallback Mode**: If offline or Hugging Face tokens are not provided, uses a local frequency band FFT analysis and voice profile similarity algorithm to distinguish speakers.
5.  **AI Summaries & Meeting Minutes**:
    *   Generates real-time meeting briefs (key topics, action items, decisions) every minute.
    *   Produces structured formal minutes (executive summary, participants, agendas, risks, follow-ups) using GPT-4o-mini when online, or a rule-based pattern extraction engine when offline.
6.  **Interactive Q&A Chat (RAG)**: Indexes transcripts into a local vector database (ChromaDB / SQLite numpy backup) using sentence embeddings, enabling users to ask semantic questions about past meetings.
7.  **Multi-Format Export**: Generates professional minutes and full logs in **PDF** (using ReportLab with styled tables and matplotlib participation charts), **MS Word (DOCX)**, **Markdown (MD)**, and plain **TXT**.
8.  **Meeting Archiver**: Automatically saves WAV audio, text logs, and default PDF/DOCX exports locally inside structured directories, searchable via SQLite.

---

## Project Directory Architecture

```
meeting-assistant/
├── app/
│   ├── audio/                  # Multi-device WASAPI recorders & mixing
│   │   └── recorder.py
│   ├── config/                 # Environment configs & folder pathways
│   │   └── settings.py
│   ├── database/               # SQLite history metadata schemas
│   │   └── db_manager.py
│   ├── diarization/            # Pyannote speaker clustering & fallbacks
│   │   └── diarizer.py
│   ├── exports/                # ReportLab PDF & python-docx builders
│   │   └── exporter.py
│   ├── rag/                    # ChromaDB, SentenceTransformers, QA engines
│   │   ├── chat_engine.py
│   │   └── vector_store.py
│   ├── summarization/          # GPT-4o-mini summaries & action extractions
│   │   └── summarizer.py
│   ├── ui/                     # CustomTkinter frame widgets & themes
│   │   ├── chat_panel.py
│   │   ├── dashboard.py
│   │   ├── history_panel.py
│   │   ├── main_window.py
│   │   ├── settings_panel.py
│   │   └── theme.py
│   └── utils/                  # Rotating logging utilities
│       └── logger.py
├── logs/                       # Automated text logs
├── meetings/                   # Local saved database, audio, exports
├── models/                     # Cached Whisper & SentenceTransformer weights
├── tests/                      # Component unit testing suites
├── requirements.txt            # Python dependencies
├── README.md                   # This instruction manual
├── .env.example                # Config template
└── main.py                     # Primary launcher script
```

---

## Installation & Setup

### Prerequisites

*   Python 3.10 to 3.12 (Python 3.12 recommended).
*   Windows OS (for WASAPI Loopback system audio recording).
*   Microsoft C++ Build Tools (required for compiling certain python packages like ChromaDB).

### 1. Clone & Set Up Virtual Environment

Open your PowerShell terminal and run:

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\activate
```

### 2. Install Dependencies

```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Setup Configuration Variables

Copy `.env.example` to a new file named `.env`:

```powershell
copy .env.example .env
```

Open the `.env` file and configure your API tokens:

```env
# OpenAI API Key (Required for GPT summarization and RAG chat)
OPENAI_API_KEY=sk-proj-...

# Hugging Face Token (Optional, for pyannote.audio speaker diarization)
# You must accept terms for pyannote/speaker-diarization-3.1 on Hugging Face website first!
HF_TOKEN=hf_...
```

---

## Running the Application

Ensure your virtual environment is active, then launch:

```powershell
python main.py
```

On first startup, the app will automatically build the folder structures and cache the local AI models (e.g. Whisper model, sentence-transformer) inside the `models/` directory.

---

## Troubleshooting Guide

### 1. No Audio Recorded / Loopback Fails
*   System audio loopback requires **Windows WASAPI** drivers. Ensure you select a loopback device (labeled `[Loopback] Speaker` or similar) in the **Settings** panel.
*   Verify your default playback device in Windows is active and playing sound.
*   Verify your microphone permission settings in Windows allow desktop applications to access the mic.

### 2. Whisper Model loading fails / CUDA issues
*   By default, the transcriber queries PyTorch for CUDA. If you have an Nvidia GPU but get errors, verify your CUDA version matches the PyTorch build.
*   If you don't have a GPU, the engine will automatically run on the CPU with highly optimized **INT8 quantization**, which is light and fast.

### 3. Pyannote Diarization errors
*   Make sure you have accepted the user licenses for both:
    1. [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1)
    2. [pyannote/segmentation-3.0](https://huggingface.co/pyannote/segmentation-3.0)
*   Ensure the `HF_TOKEN` provided has write/read access.
*   If you don't supply a HF Token, **do not worry**. The system will fallback to an offline frequency clustering algorithm that uses the mic/loopback signals and vocal pitch to group speakers dynamically.

---

## Unit Testing

Run individual test modules to verify the assistant's components:

```powershell
# Test database CRUD
python tests/test_db.py

# Test audio recorders & WASAPI devices
python tests/test_audio.py

# Test local Whisper transcription
python tests/test_transcription.py

# Test AI Summarization & mock fallbacks
python tests/test_summarizer.py

# Test vector search (ChromaDB or SQLite/NumPy fallback)
python tests/test_rag.py

# Test PDF report templates & MS Word exports
python tests/test_exports.py
```
