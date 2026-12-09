# Linux CodeQL in Docker

Keep Windows CodeQL in the host checkout. Docker installs Linux executables
from a separate archive context and retains the project's existing QL packs.
This avoids mixing two versions of each query/library pack.

From the project root in PowerShell:

```powershell
New-Item -ItemType Directory -Force runtime/.runtime/codeql-linux
Copy-Item "$env:USERPROFILE/Downloads/codeql-bundle-linux64.tar.gz" runtime/.runtime/codeql-linux/codeql-bundle-linux64.tar.gz
docker compose build app
docker compose run --rm --no-deps -T app python scripts/check_linux_codeql.py
```

Only resume experiments when the check prints `PASS`. It runs a query against
the existing first selected-30 database without invoking any model. A version
command alone does not establish database or library compatibility.

The existing databases and Python library pack were produced with CLI 2.27.2.
Use the Linux bundle of the same version. The initial 2.22.2 archive failed
against these libraries. It has now been replaced with the user's 2.27.2
download. A real query compiled, ran, and decoded six call rows against the
existing pyramid database without rebuilding it. The Dockerfile checks the
expected CLI version during build so a mismatch fails early.

No Chroma collections or catalog embeddings need rebuilding for this change.
The archive is stored under ignored `runtime/.runtime`; it is not part of the normal
Docker project context. `build.additional_contexts.codeql_linux` supplies it
separately. Override `CODEQL_LINUX_CONTEXT` to select another archive directory.
