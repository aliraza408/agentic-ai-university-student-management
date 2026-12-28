"""The Weaviate collection that holds policy passages and their vectors."""

from contextlib import contextmanager
from dataclasses import asdict

import weaviate
from weaviate.classes.config import Configure, DataType, Property, VectorDistances
from weaviate.classes.data import DataObject
from weaviate.classes.init import Auth
from weaviate.classes.query import Filter, MetadataQuery
from weaviate.exceptions import WeaviateBaseError
from weaviate.util import generate_uuid5

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable
from app.rag.chunker import Chunk

_TEXT = ("document_code", "title", "version", "filename", "section", "text")


@contextmanager
def connect():
    settings = get_settings()
    try:
        client = weaviate.connect_to_local(
            host=settings.weaviate_host, port=settings.weaviate_http_port,
            grpc_port=settings.weaviate_grpc_port,
            auth_credentials=Auth.api_key(settings.weaviate_api_key) if settings.weaviate_api_key else None)
        try:
            yield client
        finally:
            client.close()
    except WeaviateBaseError as error:
        raise ServiceUnavailable("The policy knowledge base is not available right now") from error


def replace_all(client, name: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    """Rebuilds the collection, so removed or edited documents leave nothing behind."""
    client.collections.delete(name)
    collection = client.collections.create(
        name,
        properties=[Property(name=field, data_type=DataType.TEXT) for field in _TEXT]
        + [Property(name="page", data_type=DataType.INT), Property(name="index", data_type=DataType.INT),
           Property(name="picture", data_type=DataType.BOOL)],
        vector_config=Configure.Vectors.self_provided(
            vector_index_config=Configure.VectorIndex.hnsw(distance_metric=VectorDistances.COSINE)))
    result = collection.data.insert_many([
        DataObject(properties=asdict(chunk), vector=vector,
                   uuid=generate_uuid5(f"{chunk.filename}:{chunk.index}"))
        for chunk, vector in zip(chunks, vectors, strict=True)])
    if result.has_errors:
        raise ServiceUnavailable("Some policy passages could not be stored")


def nearest(client, name: str, vector: list[float], limit: int) -> list[tuple[Chunk, float]]:
    """The closest passages with their cosine similarity, best first."""
    if not client.collections.exists(name):
        raise ServiceUnavailable("The policy documents have not been ingested yet")
    response = client.collections.get(name).query.near_vector(
        near_vector=vector, limit=limit, return_metadata=MetadataQuery(distance=True))
    return [(Chunk(**item.properties), 1 - item.metadata.distance) for item in response.objects]


def hybrid(client, name: str, question: str, vector: list[float], alpha: float,
           limit: int) -> list[tuple[Chunk, float]]:
    """Passages ranked by meaning and by BM25 keyword match together, best first."""
    response = client.collections.get(name).query.hybrid(
        query=question, vector=vector, alpha=alpha, query_properties=["section", "text"],
        limit=limit, return_metadata=MetadataQuery(score=True))
    return [(Chunk(**item.properties), item.metadata.score) for item in response.objects]


def pictures_on_page(client, name: str, document_code: str, page: int) -> list[Chunk]:
    """What was read from the pictures and charts of one page, in reading order."""
    response = client.collections.get(name).query.fetch_objects(
        filters=Filter.all_of([Filter.by_property("document_code").equal(document_code),
                               Filter.by_property("page").equal(page),
                               Filter.by_property("picture").equal(True)]))
    return sorted((Chunk(**item.properties) for item in response.objects), key=lambda c: c.index)
