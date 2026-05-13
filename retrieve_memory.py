from sentence_transformers import SentenceTransformer
import faiss
import pickle
import numpy as np

# Load embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

# Load stored data
index = faiss.read_index("memory.index")
with open("documents.pkl", "rb") as f:
    documents = pickle.load(f)

# User query
query = "How does authentication work in the system?"

# Convert query to embedding
query_embedding = model.encode([query])

# Perform similarity search
D, I = index.search(np.array(query_embedding), k=1)

print("Retrieved information:")
print(documents[I[0][0]])
