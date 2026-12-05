# MiniLM text retrieval without runtime internet

Backend image ID: `sha256:ac99b0cb08800f77d899f29d35a657a8f2abab36e755a6802826334e97bf03e2`.

- The build used a local copy of the Chroma 0.6.3 MiniLM archive. Its SHA-256 was `913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3`. An invalid local archive was rejected before extraction.
- A network-disabled build step ran MiniLM as UID 10001 and produced a finite 384-dimensional vector. The image includes the model source notice and Apache 2.0 license text.
- The test container joined only the isolated application network. Using the application's `ChromaRetriever` and the internal gateway, it indexed four real text snippets, confirmed finite 384-dimensional vectors in Chroma and retrieved the expected English and Chinese fixture snippets. A public query omitted a private draft, its owner could retrieve it, and another account could not. Deletion passed.

See the [build output](minilm-build.log) and [retrieval smoke test](minilm-smoke.py). This small fixture checks deployment and access behavior. Chinese retrieval quality across real course content and model-generated answers remain unmeasured. The new image still requires a release scan.
