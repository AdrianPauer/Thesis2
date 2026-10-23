import json
from xml.parsers.expat import model
import chromadb
import argparse
import pickle
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer, AutoModelForCausalLM

DENSE_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "debunks"

def embed_data(model,debunks):
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    # recreate collection each run so re-ingesting doesn't duplicate entries
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(COLLECTION_NAME)

    ids, documents, metadatas = [], [], []
    for i, debunk in enumerate(debunks):
        if debunk is None:
            continue
        ids.append('debunk_' + str(i))
        documents.append(debunk)

    print(f"Embedding {len(documents)} posts ...")
    embeddings = model.encode(documents, show_progress_bar=True).tolist()

    print("Storing in Chroma ...")
    collection.add(ids=ids, embeddings=embeddings, documents=documents)

    print(f"Done. {collection.count()} records stored in '{COLLECTION_NAME}' at {CHROMA_PATH}")

if __name__ == "__main__":
    print(f"Loading model '{DENSE_MODEL_NAME}' ...")
    embed_model = SentenceTransformer(DENSE_MODEL_NAME)

    # load posts:
    input_path = '../analyzed_grouped.json'

    with open(input_path, "r", encoding="utf-8") as f:
        posts = json.load(f)
    posts = list(posts.values())
    debunks = [post['debunk_text'] for post in posts]

    # remove duplicate debunks
    unique_debunks = list(dict.fromkeys(debunks))
    embed_data(embed_model, unique_debunks)