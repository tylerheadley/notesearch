"""Streamlit app for NoteSearch RAG chatbot."""
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.chat.claude_client import stream_response
from src.ingest.pipeline import get_index_stats, run as run_ingest
from src.retrieval.retriever import Retriever

st.set_page_config(
    page_title="NoteSearch",
    page_icon="📚",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_retriever():
    return Retriever()


def format_last_run(ts: float | None) -> str:
    if ts is None:
        return "Never"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


# --- Sidebar ---
with st.sidebar:
    st.title("📚 NoteSearch")
    st.markdown("*RAG chatbot over college notes*")
    st.divider()

    st.subheader("Filters")
    semester_options = ["All"] + [f"Semester{i}" for i in range(1, 9)]
    semester = st.selectbox("Semester", semester_options)

    course = st.text_input("Course code", placeholder="e.g. MATH157")

    n_sources = st.slider("Sources to retrieve", min_value=3, max_value=15, value=8)

    st.divider()
    st.subheader("Index Status")

    stats = get_index_stats()
    st.metric("Files indexed", stats["total_files"])
    st.metric("Total chunks", stats["total_chunks"])
    st.caption(f"Last run: {format_last_run(stats.get('last_run'))}")

    if stats["courses"]:
        with st.expander("Breakdown by course"):
            for course_code, count in sorted(stats["courses"].items()):
                st.text(f"{course_code}: {count} files")

    st.divider()
    if st.button("Re-index notes", use_container_width=True):
        progress_placeholder = st.empty()
        messages = []

        def progress_cb(msg):
            messages.append(msg)
            progress_placeholder.text("\n".join(messages[-5:]))

        with st.spinner("Indexing..."):
            counts = run_ingest(progress_callback=progress_cb)

        progress_placeholder.empty()
        st.success(
            f"Done! {counts['new']} new, {counts['updated']} updated, "
            f"{counts['deleted']} deleted, {counts['skipped']} skipped"
        )
        st.cache_resource.clear()
        st.rerun()


# --- Main chat area ---
st.title("Ask your notes")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and "sources" in msg:
            with st.expander("Sources"):
                for src in msg["sources"]:
                    meta = src["metadata"]
                    file_name = Path(meta.get("file_path", "")).name
                    course_code = meta.get("course", "")
                    page = meta.get("page_number", 0)
                    page_str = f", page {page}" if page else ""
                    st.markdown(f"- **{course_code}** — {file_name}{page_str}")

# Chat input
if query := st.chat_input("Ask a question about your notes..."):
    if stats["total_files"] == 0:
        st.warning("No notes indexed yet. Click 'Re-index notes' in the sidebar to get started.")
        st.stop()

    # Show user message
    st.session_state.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    # Retrieve
    retriever = get_retriever()
    course_filter = course.strip() if course.strip() else None
    semester_filter = semester if semester != "All" else None

    with st.spinner("Searching notes..."):
        chunks = retriever.retrieve(
            query=query,
            n_results=n_sources,
            course_filter=course_filter,
            semester_filter=semester_filter,
        )

    if not chunks:
        response_text = "I couldn't find any relevant notes for your question. Try broadening your filters or re-indexing."
        with st.chat_message("assistant"):
            st.markdown(response_text)
        st.session_state.messages.append({"role": "assistant", "content": response_text})
    else:
        # Stream response
        with st.chat_message("assistant"):
            response_placeholder = st.empty()
            full_response = ""

            for token in stream_response(query=query, chunks=chunks):
                full_response += token
                response_placeholder.markdown(full_response + "▌")

            response_placeholder.markdown(full_response)

            with st.expander("Sources"):
                for src in chunks:
                    meta = src["metadata"]
                    file_name = Path(meta.get("file_path", "")).name
                    course_code = meta.get("course", "")
                    page = meta.get("page_number", 0)
                    page_str = f", page {page}" if page else ""
                    st.markdown(f"- **{course_code}** — {file_name}{page_str}")

        st.session_state.messages.append({
            "role": "assistant",
            "content": full_response,
            "sources": chunks,
        })
