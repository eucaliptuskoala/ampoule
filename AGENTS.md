# Agent Guidelines for Ampoule

This document defines core conventions, architectural rules, and coding preferences for AI assistants working in the **Ampoule** repository.

---

## 1. Project Context & Architecture

- **Domain:** Ephemeral sandbox isolation, resource containment, and container orchestration benchmarking for AI-generated untrusted code.
- **Origin:** Extracted from the sandbox execution layer of the *Architect* AI code-generation service (`Architect/ai/sandbox/`).
- **Core Pattern:** Strategy / Adapter pattern around the `SandboxManager` abstract base class (`create_session`, `execute`, `write_file`, `read_file`, `get_archive`, `destroy`, `close`). Every runtime (`DockerManager`, `HardenedDockerManager`, `K8sJobManager`) must satisfy the exact same contract tests.
- **Deterministic Benchmarking vs. Live AI:**
  - All latency, resource-limit, and chaos benchmarks MUST use deterministic static payloads in `workloads/` (never call live LLMs inside benchmark loops, as LLM variance and rate limits pollute measurements).
  - Live LangGraph integration (optional E2E demo) communicates strictly through the `SandboxManager` interface passed via `RunnableConfig` (`configurable.sb_manager`).

---

## 2. Dependency & Environment Management

- **Manager:** Always use [`uv`](https://docs.astral.sh/uv/) for Python dependencies and execution.
- **Virtual Environment:** Located at `.venv`.
- **Command Execution:**
  - Run scripts via `uv run python <script.py>`.
  - Run tests via `uv run pytest -W error::ResourceWarning -v`.
  - Run linter via `uv run ruff check .`.
  - Add packages via `uv add <package>` or `uv add --dev <package>`.
- **Never** use global `pip install`.

---

## 3. Code Preferences & Style

- **Strings:** Prefer single quotes (`'string'`) for Python and TypeScript strings unless multi-line or double quotes are required for JSON formatting.
- **Spacing:** Provide generous whitespace between logical code blocks and functions. Avoid squishing lines together.
- **Simplicity:** Keep runner implementations focused and readable. Avoid speculative multi-cloud abstractions or bloated frameworks.
- **Safety in Tests:** Any test that spawns containers or Kubernetes Jobs MUST guarantee cleanup in `try ... finally` blocks (even on assertion failure) so the developer machine and CI runners do not accumulate leaked containers.
- **Resource Warnings:** Treat `ResourceWarning` as an error in `pytest` (`-W error::ResourceWarning`) so unclosed Docker SDK clients or sockets are caught immediately.

---

## 4. Key References

- [docs/pdp.md](docs/pdp.md) — Personal Development Plan, research hypotheses, and 5-cycle roadmap.
- [README.md](README.md) — System architecture, chaos scenarios, and setup instructions.
- [docs/porting-from-architect.md](docs/porting-from-architect.md) — Reusable components from `Architect/ai/` and baseline vulnerabilities.
