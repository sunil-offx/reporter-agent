param(
    [ValidateSet("prepare", "prepare-make", "test", "run", "deploy-make", "all")]
    [string]$Target = "all"
)

$ErrorActionPreference = "Stop"

switch ($Target) {
    "prepare" {
        uv sync --extra dev
        uv run market-agent prepare-make
    }
    "prepare-make" {
        uv run market-agent prepare-make
    }
    "test" {
        uv run pytest -v
    }
    "run" {
        uv run market-agent run
    }
    "deploy-make" {
        uv run market-agent deploy-make
    }
    "all" {
        uv sync --extra dev
        uv run market-agent prepare-make
        uv run pytest -v
        uv run market-agent run
    }
}
