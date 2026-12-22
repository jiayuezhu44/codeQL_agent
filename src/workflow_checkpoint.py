"""Atomic phase-boundary checkpoints; never restore implicit agent history."""
import hashlib
import json
import os
from pathlib import Path
import uuid
import time


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def experiment_identity(task, backend, use_cache):
    fields = ("rule_id", "language", "description", "source_dir", "database_path",
              "annotations_path", "cases", "max_iteration", "task_manifest_sha256")
    return {
        "task": {name: getattr(task, name, None) for name in fields},
        "model": backend.model, "mode": backend.ablation_mode,
        "provider": os.environ.get("PI_PROVIDER", ""),
        "thinking": os.environ.get("PI_THINKING_LEVEL", "medium"),
        "tool_mode": os.environ.get("PI_TOOL_MODE", "files"),
        "catalog_mode": os.environ.get("PI_CATALOG_MODE", "compact"),
        "compile_mcp": backend.use_codeql_compile_mcp, "cache": use_cache,
        "knowledge": backend._prompt_settings(task),
        "compaction": os.environ.get("PI_COMPACTION_MODE", "off") != "off",
        "compaction_mode": os.environ.get("PI_COMPACTION_MODE", "off"),
        **({'planning_only': True} if os.getenv('PI_PHASE2_ONLY') == '1' else {}),
        **({"phase2_strategy": os.environ['PI_PHASE2_STRATEGY'],
            "batch_cases": os.environ.get('PI_BATCH_CASES', '20'),
            "phase2_input_tokens": os.environ.get('PI_PHASE2_INPUT_TOKENS', '70000'),
            "batch_tokens": os.environ.get('PI_BATCH_TOKENS', '50000')}
           if os.environ.get('PI_PHASE2_STRATEGY', 'inherit') != 'inherit' else {}),
        "compaction_sha256": file_hash(Path(__file__).resolve().parents[1] / "tools/pi-agent/compaction.ts"),
        "feedback_compaction_sha256": file_hash(Path(__file__).resolve().parent / "agent_backends/pi_compaction.py"),
        "compaction_version": 2, "retry": False, "provider_retries": 0,
        "cache_warming": "off", "session_policy": "fresh_per_phase",
        "sandbox": os.environ.get("PI_SANDBOX", "off"),
        "max_turns": int(os.environ.get("PI_MAX_TURNS", "50")),
        "phase_timeout": float(os.environ.get("PI_TIMEOUT_SECONDS", "900")),
        "run_timeout": float(os.environ.get("PI_RUN_TIMEOUT_SECONDS", "7200")),
        "models_sha256": file_hash(Path(os.environ.get("PI_AGENT_DIR", ".pi-runner")) / "models.json"),
    }


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


class WorkflowCheckpoint:
    def __init__(self, directory, identity, resume=False):
        self.path = Path(directory) / "workflow_checkpoint.json"
        self.directory = Path(directory)
        if resume:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            if self.data.get("identity") != identity:
                raise ValueError("Resume rejected: task/model/mode/configuration differs from checkpoint")
            for name, digest in self.data.get("artifacts", {}).items():
                if file_hash(self.directory / name) != digest:
                    raise ValueError(f"Resume rejected: missing or changed checkpoint artifact {name}")
        else:
            if self.path.exists():
                raise ValueError("New run cannot overwrite an existing checkpoint")
            self.data = dict(schema_version=1, run_id=uuid.uuid4().hex, identity=identity,
                             completed_iteration=0, planning_complete=False, elapsed_seconds=0,
                             status="running", artifacts={})
            self.save()

    def save(self, **updates):
        self.data.update(updates)
        atomic_json(self.path, self.data)

    def boundary(self, iteration, elapsed, success=False):
        # Hash only durable inputs required to reconstruct the next stage.
        names = ["analysis_plan.txt", "ast_nodes.csv"]
        for i in range(1, iteration + 1):
            names += [f"feedback_iter_{i}.txt", f"plan_iter_{i}.txt"]
        names += [p.name for p in self.directory.glob("*-query-iter-*.ql")]
        artifacts = {name: file_hash(self.directory / name) for name in names
                     if (self.directory / name).is_file()}
        self.save(planning_complete=True, completed_iteration=iteration,
                  elapsed_seconds=elapsed, artifacts=artifacts,
                  active_since=time.time(),
                  status="succeeded" if success else "running")
