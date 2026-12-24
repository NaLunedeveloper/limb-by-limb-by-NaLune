# Limb by Limb — NaLune port

**Target:** Minecraft 1.21.11 · Fabric

Upload `limb-by-limb-1.21.11-port.zip` into the [`source/`](source/) folder. This starts the GitHub Actions workflow, which extracts the source archive, runs `:1.21.11-fabric:build`, verifies that a mod JAR was produced, and publishes it as a downloadable workflow artifact.

The build is not complete until the source archive has been added and the Actions run succeeds.

The source project is licensed under LGPL-3.0-only; see the included license files in the source archive.