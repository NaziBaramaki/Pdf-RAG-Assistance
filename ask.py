import os
import chromadb
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# embedding_function = SentenceTransformerEmbeddingFunction(
#     model_name="all-MiniLM-L6-v2"
# )

# CHROMA_PATH = "chroma_db"
#
# chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)

chroma_client = chromadb.PersistentClient(
    path="chroma_db"
)

# collection = chroma_client.get_or_create_collection(
#     name="growing_vegetables"
# )

# collection = chroma_client.get_collection(
#     name="growing_vegetables",
#     embedding_function=embedding_function
# )

collection = chroma_client.get_collection(
    name="growing_vegetables"
)

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

def ask_rag(user_query):

    results = collection.query(
        query_texts=[user_query],
        n_results=1
    )

    system_prompt = f"""
You are a helpful assistant.

Only answer using provided information.

Knowledge:
{results['documents']}
"""

    response = client.chat.completions.create(
        model="openrouter/free",
        messages=[
            {"role":"system","content":system_prompt},
            {"role":"user","content":user_query}
        ]
    )

    return response.choices[0].message.content
