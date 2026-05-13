from sentence_transformers import SentenceTransformer
from groq import Groq
import faiss
import pickle
import numpy as np
import os
from config import GROQ_API_KEY

# -------- LOAD MODELS --------
embed_model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
client = Groq(api_key=GROQ_API_KEY)
MODEL = "llama-3.3-70b-versatile"


def call_groq(prompt, system_prompt):
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=1024
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"❌ Groq Error: {str(e)}"


def generate_documentation(project_name, query, mode="RAG"):
    try:
        project_path = os.path.join("projects", project_name)
        index_path = os.path.join(project_path, "memory.index")
        docs_path = os.path.join(project_path, "documents.pkl")

        retrieved_context = ""

        # -------- RETRIEVE CONTEXT (RAG + SMART) --------
        if mode in ["RAG", "SMART"]:
            if os.path.exists(index_path) and os.path.exists(docs_path):
                index = faiss.read_index(index_path)

                with open(docs_path, "rb") as f:
                    documents = pickle.load(f)

                if not documents:
                    if mode == "RAG":
                        return "⚠ No stored data found. Please upload files first."
                    
                enhanced_query = f"Detailed explanation of: {query}"
                query_embedding = embed_model.encode([enhanced_query])

                D, I = index.search(np.array(query_embedding), k=8)

                seen = set()
                unique_chunks = []
                for score, idx in zip(D[0], I[0]):
                    if idx < len(documents):
                        chunk = documents[idx]
                        if chunk not in seen:
                            unique_chunks.append(chunk)
                            seen.add(chunk)

                retrieved_context = "\n\n".join(unique_chunks[:5])

            elif mode == "RAG":
                return "⚠ No knowledge base found. Please upload files first."

        # -------- RAG MODE --------
        if mode == "RAG":
            if not retrieved_context.strip():
                return "⚠ No relevant content found in uploaded files."

            system = """You are a strict technical documentation writer.
You ONLY use the provided context to generate documentation.
Do NOT add any outside knowledge.
If the context doesn't contain enough info, say so clearly.
Format output cleanly with sections where appropriate."""

            prompt = f"""Based STRICTLY on the following uploaded content, generate documentation for:

{query}

--- UPLOADED CONTENT ---
{retrieved_context}
--- END OF CONTENT ---

Generate clean, structured documentation using ONLY the above content."""

        # -------- AI MODE --------
        elif mode == "AI":
            system = """You are an expert technical documentation writer.
Generate clear, professional, well-structured documentation.
Use headings, sections, and examples where helpful.
Be concise but complete."""

            prompt = f"""Generate professional technical documentation for:

{query}

Include: Overview, Key Details, Usage/Examples, and any important notes."""

        # -------- SMART MODE --------
        else:
            if retrieved_context.strip():
                system = """You are an expert technical documentation writer.
You have been given context from uploaded files AND your own knowledge.
Prioritize the uploaded content but expand naturally with your expertise.
Generate well-structured, professional documentation."""

                prompt = f"""Generate documentation for: {query}

--- UPLOADED CONTEXT ---
{retrieved_context}
--- END CONTEXT ---

Use the above as your primary source. Expand with relevant technical knowledge where helpful."""

            else:
                # fallback to pure AI if no context
                system = """You are an expert technical documentation writer.
Generate clear, professional, well-structured documentation."""

                prompt = f"""Generate professional technical documentation for:

{query}

Include: Overview, Key Details, Usage/Examples, and important notes."""

        # -------- CALL GROQ --------
        return call_groq(prompt, system)

    except Exception as e:
        return f"❌ Error: {str(e)}"