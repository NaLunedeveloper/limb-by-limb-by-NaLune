# Source archive

Upload `limb-by-limb-1.21.11-port.zip` into this folder without extracting it. Adding that exact file starts the GitHub Actions build for Minecraft 1.21.11 Fabric automatically.

The CI build corrects the old 1.21.11/26.1 version boundary in the uploaded source before compiling. This keeps 26.x rendering code out of the 1.21.11 Fabric build.
