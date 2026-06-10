#!/bin/bash
# Post-merge setup for the proof-carrying Floquet QEC research artifact.
# Idempotent, non-interactive: sync the uv-managed Python deps (numpy, z3-solver)
# so merged tasks run against the resolved environment. Plain `uv sync` reconciles
# the lockfile if a merged task added/changed a dependency in pyproject.toml.
set -euo pipefail

uv sync
