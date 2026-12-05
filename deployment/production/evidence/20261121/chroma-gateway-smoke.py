import socket
import urllib.error
import urllib.request

from services.agent_service.app.services.rag import ChromaRetriever

try:
    socket.getaddrinfo("chroma", 8000)
except socket.gaierror:
    print("PASS raw Chroma host is absent from the application network")
else:
    raise AssertionError("raw Chroma host resolved on the application network")

collection = ChromaRetriever().collection
assert collection.name == "education_resources"
collection.upsert(
    ids=["smoke"], documents=["smoke"], embeddings=[[1.0, 0.0]],
    metadatas=[{"subject": "Math"}],
)
assert collection.count() == 1
assert collection.get(ids=["smoke"])["documents"] == ["smoke"]
assert collection.query(
    query_embeddings=[[1.0, 0.0]], n_results=1, where={"subject": "Math"},
)["ids"] == [["smoke"]]
collection.delete(ids=["smoke"])
assert collection.count() == 0

root = "http://chroma-gateway:8000/api/v2/tenants/default_tenant/databases/default_database/collections"
checks = [
    ("POST", root),
    ("PUT", f"{root}/{collection.id}"),
    ("DELETE", f"{root}/{collection.name}"),
    ("GET", root),
]
for method, url in checks:
    data = b"{}" if method in ("POST", "PUT") else None
    request = urllib.request.Request(url, method=method, data=data)
    try:
        urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as error:
        assert error.code == 403, (method, error.code)
    else:
        raise AssertionError(f"administrative operation accepted: {method}")
print("PASS collection open, vector upsert/count/get/query/delete, administrative API denied")
