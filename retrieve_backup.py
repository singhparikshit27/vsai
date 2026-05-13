from sentence_transformers import SentenceTransformer
from transformers import pipeline
import faiss
import pickle
import numpy as np
import os
from config import GROQ_API_KEY

# 🔥 LOAD MODELS
embed_model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

generator = pipeline(
    "text2text-generation",
    model="google/flan-t5-large",
    device=-1
)


def generate_documentation(project_name, query, mode="RAG"):
    try:
        project_path = os.path.join("projects", project_name)
        index_path = os.path.join(project_path, "memory.index")
        docs_path = os.path.join(project_path, "documents.pkl")

        retrieved_context = ""

        # -------- RAG / SMART --------
        if mode in ["RAG", "SMART"]:
            if os.path.exists(index_path) and os.path.exists(docs_path):
                index = faiss.read_index(index_path)

                with open(docs_path, "rb") as f:
                    documents = pickle.load(f)

                if not documents:
                    return "⚠ No stored data."

                # 🔥 BETTER QUERY
                enhanced_query = f"Detailed explanation of: {query}"
                query_embedding = embed_model.encode([enhanced_query])

                # 🔥 STRONGER RETRIEVAL (MORE CONTEXT)
                D, I = index.search(np.array(query_embedding), k=12)

                valid_chunks = []
                for score, idx in zip(D[0], I[0]):
                    if idx < len(documents):
                        valid_chunks.append((score, documents[idx]))

                if not valid_chunks:
                    if mode == "RAG":
                        return "⚠ No relevant information found."
                else:
                    # 🔥 SORT BEST MATCHES
                    valid_chunks = sorted(valid_chunks, key=lambda x: x[0])[:5]

                    # 🔥 REMOVE DUPLICATES
                    seen = set()
                    unique_chunks = []
                    for _, chunk in valid_chunks:
                        if chunk not in seen:
                            unique_chunks.append(chunk)
                            seen.add(chunk)

                    # 🔥 COMBINE CONTEXT
                    retrieved_context = "\n\n".join(unique_chunks)

                    # 🔍 DEBUG (optional)
                    print("\n--- FINAL CONTEXT USED ---\n", retrieved_context[:500])

            elif mode == "RAG":
                return "⚠ No knowledge found."

        # -------- BALANCED PROMPT --------
        prompt = f"""
You are a professional technical writer.

Use ALL the context below to generate a complete explanation.

Context:
{retrieved_context}

Question:
{query}

Write a clean, well-structured paragraph explanation.

IMPORTANT:
- Use ALL context (not just one part)
- Combine information from multiple sections
- Expand naturally for clarity
- Do NOT repeat sentences
- Keep it professional and smooth
"""

        # -------- GENERATE --------
        result = generator(
            prompt,
            max_new_tokens=400,
            repetition_penalty=3.0,
            no_repeat_ngram_size=3,
            temperature=0.4,
            do_sample=False
        )

        output = result[0]["generated_text"].strip()

        return output

    except Exception as e:
        return f"❌ AI Error: {str(e)}"