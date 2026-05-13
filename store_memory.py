from sentence_transformers import SentenceTransformer
import faiss
import pickle
import os
import numpy as np
import re

# 🔥 Load model ONCE
model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")


# -------- TEXT CLEANING --------
def clean_text(text):
    text = text.replace("\r", "\n")  # normalize newlines
    text = re.sub(r"\n\s*\n", "\n\n", text)  # keep paragraph gaps
    text = re.sub(r"[ \t]+", " ", text)  # clean spaces
    return text.strip()


# -------- PARAGRAPH + SMART CHUNKING --------
def split_text(text):
    paragraphs = text.split("\n\n")  # split by paragraphs
    chunks = []

    for para in paragraphs:
        para = para.strip()

        # ignore very small/noisy text
        if len(para) < 50:
            continue

        # if paragraph is small → keep as is
        if len(para) <= 500:
            chunks.append(para)

        # if paragraph is large → split into parts
        else:
            words = para.split()
            chunk_size = 120
            overlap = 30

            for i in range(0, len(words), chunk_size - overlap):
                chunk = " ".join(words[i:i + chunk_size])
                if chunk.strip():
                    chunks.append(chunk)

    return chunks


def store_project_memory(project_name, text_data):

    project_path = os.path.join("projects", project_name)
    os.makedirs(project_path, exist_ok=True)

    index_path = os.path.join(project_path, "memory.index")
    docs_path = os.path.join(project_path, "documents.pkl")

    # -------- CLEAN TEXT --------
    text_data = clean_text(text_data)

    # -------- SPLIT INTO CHUNKS --------
    chunks = split_text(text_data)

    if not chunks:
        return "No valid content to store."

    # -------- LOAD EXISTING --------
    if os.path.exists(index_path) and os.path.exists(docs_path):
        index = faiss.read_index(index_path)

        with open(docs_path, "rb") as f:
            documents = pickle.load(f)
    else:
        documents = []
        index = None

    # -------- REMOVE DUPLICATES --------
    unique_chunks = []
    for chunk in chunks:
        if chunk not in documents:
            documents.append(chunk)
            unique_chunks.append(chunk)

    if not unique_chunks:
        return "All data already exists."

    # -------- EMBEDDINGS --------
    embeddings = model.encode(unique_chunks)

    # -------- CREATE INDEX --------
    if index is None:
        dimension = embeddings.shape[1]
        index = faiss.IndexFlatL2(dimension)

    index.add(np.array(embeddings))

    # -------- SAVE --------
    faiss.write_index(index, index_path)

    with open(docs_path, "wb") as f:
        pickle.dump(documents, f)

    return f"✅ {len(unique_chunks)} chunks added successfully."