import os
import tempfile
import time
from pathlib import Path

import streamlit as st

from document_translators import detect_document_language, get_file_details, translate_document
from translator_core import LLMTranslator


TARGET_LANGUAGES = {
    "English": "en",
    "Hindi": "hi",
    "Spanish": "es",
    "French": "fr",
    "German": "de",
    "Japanese": "ja",
    "Chinese (Simplified)": "zh",
    "Arabic": "ar",
    "Portuguese": "pt",
    "Tamil": "ta",
}


def inject_styles() -> None:
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700&family=Space+Grotesk:wght@400;500;600&display=swap');

            :root {
                --bg: #090b10;
                --panel: #111827;
                --panel-soft: #0f172a;
                --accent: #14f195;
                --accent2: #3ba8ff;
                --text: #e5f4ff;
                --muted: #93a4b8;
                --danger: #ff5f7a;
            }

            .stApp {
                background:
                    radial-gradient(circle at 10% 10%, rgba(59,168,255,0.15), transparent 30%),
                    radial-gradient(circle at 90% 20%, rgba(20,241,149,0.14), transparent 32%),
                    linear-gradient(145deg, #06070b 0%, #0b1120 50%, #0a0f1d 100%);
                color: var(--text);
                font-family: 'Space Grotesk', sans-serif;
            }

            h1, h2, h3 {
                font-family: 'Orbitron', sans-serif;
                letter-spacing: 0.03em;
            }

            .hero {
                border: 1px solid rgba(255,255,255,0.08);
                border-radius: 18px;
                padding: 20px;
                background: linear-gradient(135deg, rgba(17,24,39,0.88), rgba(8,15,28,0.88));
                box-shadow: 0 12px 40px rgba(0,0,0,0.35);
                animation: rise 700ms ease-out;
            }

            .card {
                border: 1px solid rgba(255,255,255,0.08);
                background: rgba(15, 23, 42, 0.88);
                border-radius: 14px;
                padding: 14px;
                margin-bottom: 10px;
                animation: rise 900ms ease-out;
            }

            .chip {
                display: inline-block;
                padding: 6px 10px;
                border-radius: 999px;
                border: 1px solid rgba(20,241,149,0.35);
                color: var(--accent);
                font-size: 0.85rem;
                margin-right: 8px;
            }

            @keyframes rise {
                from { transform: translateY(10px); opacity: 0; }
                to { transform: translateY(0); opacity: 1; }
            }

            @media (max-width: 900px) {
                .hero { padding: 14px; border-radius: 12px; }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def size_to_human(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.2f} KB"
    return f"{size_bytes / (1024 ** 2):.2f} MB"


def ensure_translator() -> LLMTranslator:
    # st.secrets can raise when no secrets file exists; fall back to environment variables.
    try:
        secret_host = st.secrets.get("OLLAMA_HOST")
    except Exception:
        secret_host = None

    try:
        secret_model = st.secrets.get("OLLAMA_MODEL")
    except Exception:
        secret_model = None

    host = secret_host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
    model = secret_model or os.getenv("OLLAMA_MODEL", "llama3.1:8b")

    return LLMTranslator(model=model, host=host)


def save_uploaded_with_progress(uploaded_file) -> str:
    suffix = Path(uploaded_file.name).suffix
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)

    raw = uploaded_file.getvalue()
    total = len(raw) or 1

    upload_bar = st.progress(0.0, text="Uploading and preparing file...")
    chunk_size = 512 * 1024

    written = 0
    for i in range(0, total, chunk_size):
        chunk = raw[i : i + chunk_size]
        temp_file.write(chunk)
        written += len(chunk)
        upload_bar.progress(min(written / total, 1.0), text=f"Uploading and preparing file... {written}/{total} bytes")

    temp_file.flush()
    temp_file.close()
    upload_bar.empty()
    return temp_file.name


def render_file_details(details) -> None:
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown(f"**File Name:** {details.name}")
    st.markdown(f"**Extension:** {details.extension}")
    st.markdown(f"**Size:** {size_to_human(details.size_bytes)}")

    if details.slides is not None:
        st.markdown(f"**Slides:** {details.slides}")
    if details.sheets is not None:
        st.markdown(f"**Sheets:** {details.sheets}")
    if details.rows is not None and details.columns is not None:
        st.markdown(f"**Approx Dimensions:** {details.rows} rows x {details.columns} columns")

    st.markdown("</div>", unsafe_allow_html=True)


def text_translator_ui(translator: LLMTranslator) -> None:
    st.subheader("Text Translator")

    col1, col2 = st.columns([2, 1])
    with col1:
        text = st.text_area("Enter text", height=220, placeholder="Type or paste text for translation...")
    with col2:
        target_label = st.selectbox("Translate to", list(TARGET_LANGUAGES.keys()), index=0)
        target_code = TARGET_LANGUAGES[target_label]

        if text.strip():
            detected = translator.detect_language(text)
            st.markdown(f"<span class='chip'>Detected: {translator.language_name(detected)} ({detected})</span>", unsafe_allow_html=True)

    if st.button("Translate Text", type="primary", use_container_width=True):
        if not text.strip():
            st.warning("Enter text before translation.")
            return

        progress = st.progress(0.0, text="Preparing translation...")
        for step in [0.15, 0.35, 0.55]:
            time.sleep(0.1)
            progress.progress(step, text="Sending content to LLM translator...")

        result = translator.translate_text(text, target_code)
        progress.progress(1.0, text="Translation completed.")

        st.success(
            f"Detected source language: {result.source_language_name} ({result.source_language_code}) -> "
            f"{result.target_language_name} ({result.target_language_code})"
        )
        st.text_area("Translated text", value=result.translated_text, height=220)
        progress.empty()


def document_translator_ui(translator: LLMTranslator) -> None:
    st.subheader("Document Translator")

    uploaded_file = st.file_uploader(
        "Upload a Word, Excel, or PowerPoint file",
        type=["docx", "xlsx", "pptx"],
        accept_multiple_files=False,
    )

    if not uploaded_file:
        return

    try:
        local_path = save_uploaded_with_progress(uploaded_file)
        details = get_file_details(local_path)
        render_file_details(details)

        detected_code = detect_document_language(local_path, translator)
        detected_name = translator.language_name(detected_code)
        st.markdown(
            f"<span class='chip'>Detected document language: {detected_name} ({detected_code})</span>",
            unsafe_allow_html=True,
        )

        target_label = st.selectbox("Target language", list(TARGET_LANGUAGES.keys()), key="doc_target")
        target_code = TARGET_LANGUAGES[target_label]

        if st.button("Translate Document", type="primary", use_container_width=True):
            progress_bar = st.progress(0.0, text="Starting translation...")

            output_suffix = Path(uploaded_file.name).suffix
            output_name = f"translated_{Path(uploaded_file.name).stem}{output_suffix}"
            output_path = os.path.join(tempfile.gettempdir(), output_name)

            def callback(value: float, message: str) -> None:
                progress_bar.progress(value, text=message)

            result = translate_document(
                file_path=local_path,
                output_path=output_path,
                translator=translator,
                target_language_code=target_code,
                progress_callback=callback,
            )

            progress_bar.progress(1.0, text="Document translation completed.")

            with open(output_path, "rb") as f:
                output_bytes = f.read()

            st.success(
                f"Translated from {translator.language_name(result['source_language_code'])} "
                f"to {translator.language_name(result['target_language_code'])}."
            )

            st.download_button(
                label="Download Translated File",
                data=output_bytes,
                file_name=output_name,
                mime="application/octet-stream",
                use_container_width=True,
            )

    except Exception as ex:
        st.error(f"Could not process file: {ex}")


def main() -> None:
    st.set_page_config(
        page_title="NeonFlux Translator",
        page_icon="🛰️",
        layout="wide",
    )
    inject_styles()

    st.markdown(
        """
        <div class='hero'>
            <h1>NeonFlux Translator</h1>
            <p>LLM-powered multilingual translation for text, Word, Excel, and PowerPoint while preserving document structure and formatting.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Configuration")
        st.caption("Using local Ollama for translation.")
        st.caption("Optional env vars: OLLAMA_HOST, OLLAMA_MODEL")
        st.caption("Example model pull: ollama pull llama3.1:8b")

    try:
        translator = ensure_translator()
    except Exception as ex:
        st.error(str(ex))
        st.info("After starting Ollama and pulling a model, reload the app.")
        return

    tab1, tab2 = st.tabs(["Translate Text", "Translate Documents"])

    with tab1:
        text_translator_ui(translator)

    with tab2:
        document_translator_ui(translator)


if __name__ == "__main__":
    main()
