# NeonFlux Translator

LLM-powered translator app built with Streamlit.

## Features

- Translate input text with automatic language detection.
- Translate Word (`.docx`), Excel (`.xlsx`), and PowerPoint (`.pptx`) while preserving structure/formatting.
- Display detected source language for text and documents.
- Show file details (name, size, slides/sheets/dimensions where applicable).
- Progress bars for upload/preparation and translation stages.
- Download translated files directly from UI.
- Futuristic, responsive interface.

## Setup

1. Create and activate a Python environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Ensure Ollama is running locally.
4. Pull at least one model:
   ```bash
   ollama pull llama3.1:8b
   ```

## Run

```bash
streamlit run app.py
```

## Optional environment variables

- `OLLAMA_HOST` (default: `http://localhost:11434`)
- `OLLAMA_MODEL` (default: `llama3.1:8b`)
