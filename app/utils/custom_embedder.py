"""Custom Embeddings for LangChain."""

import requests
from langchain_core.embeddings import Embeddings


class GatewayEmbeddings(Embeddings):
    """Custom Embeddings for LangChain."""

    def __init__(self, base_url, api_key, model):
        """Initialize GatewayEmbeddings."""
        self.base_url = base_url
        self.api_key = api_key
        self.model = model

    def embed_query(self, text):
        """Embed a single query."""
        return self._embed([text])[0]

    def embed_documents(self, texts):
        """Embed multiple documents."""
        return self._embed(texts)

    def _embed(self, texts):
        res = requests.post(
            f"{self.base_url}/embeddings",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "input": texts,  # 👈 array SIEMPRE
            },
        )
        res.raise_for_status()
        return [d["embedding"] for d in res.json()["data"]]
