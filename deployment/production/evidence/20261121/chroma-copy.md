# Chroma index copy and rollback rehearsal

An isolated Compose project used an official Chroma 0.6.3 source volume and a separate destination volume for the rebuilt server. Both served application traffic through the internal gateway.

1. The official image indexed 1,100 generated records with vectors, documents and metadata. Count, record readback and filtered nearest-neighbor query passed.
2. After stopping the source stack, the copy operation mounted the old index read-only and copied it to the new volume. The rebuilt image ran as UID 10001 and passed the same read and query checks. An extra write brought the destination to 1,101 records.
3. Starting the base manifest again attached the original volume. Count returned to 1,100 and the same document, vector, metadata and query checks passed. A repeat index copy refused the nonempty destination.
4. The complete isolated stack started using the rebuilt server. Clean PostgreSQL migration, administrator bootstrap, proxy access to all six API health endpoints and the classroom assignment flow through review passed.

Source image ID: `sha256:e0e78dc7609a599b63c99753442c7d01b1d3d369ce0e3bf3e0540536fec4fa7a`.
Destination image ID: `sha256:2f38b23bb985aa747a04ef0301fb3587caeaf6b519dde34986c979dbcd757974`.

The rehearsal used explicit test vectors and local volumes. It does not cover MiniLM inference, a copy of production data, off-host recovery, or closure of the critical Chroma finding. See [the smoke probe](chroma-copy-smoke.py) and [deployment procedure](../../README.md#rehearse-the-rebuilt-chroma-image).
