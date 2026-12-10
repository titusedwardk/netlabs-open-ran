# IMS deployment

Follow Chapter 9 of the build manual. The renderer copies these manifests and
regenerates `10-configmaps.yaml` using `gen-configmaps.py` and the sources in
`src/`. Set the site values before rendering. Source provenance is in
`src/UPSTREAM_COMMIT` and the upstream licence is in
`src/LICENSE.docker_open5gs`.

The cluster pulls the public IMS images identified in `IMAGE_DIGESTS.txt`.
The IMS subscriber helper reads a private file supplied by the operator.
Use the public test identities in `book/lab.env` for an isolated lab.
