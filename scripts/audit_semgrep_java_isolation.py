"""Probe file readability under actual experiment sandbox, without model calls."""
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from prepare_semgrep_java_provider import export_provider

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='semgrep-isolation-audit-') as t:
        root=Path(t)
        export_provider(Path('/provider-input.toml'),root/'config')
        os.environ['CODEX_HOME']=str(root/'config')
        os.environ['CODEX_MODEL_PROVIDER']='experiment_key'
        os.environ['CODEQL_METAOP_COLLECTION']='codeql_java_metaops'
        os.environ['CHROMA_HOST']=''
        private=root/'chroma'
        private.mkdir()
        # Sentinel at the same class of private /tmp knowledge path used by runs.
        (private/'chroma.sqlite3').write_text('isolation probe, not a real database')
        os.environ['CHROMA_DB_PATH']=str(private)
        output=root/'output'
        current=output/'current'
        current.mkdir(parents=True)
        os.environ['EXPERIMENT_OUTPUT_ROOT']=str(output)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
        from agent_backends.codex_backend import CodexBackend
        for mode in ('rag_atomic_no_metaop_mcp','rag_atomic_mcp'):
            backend=CodexBackend('gpt-5.6-luna',logging.getLogger(__name__),ablation_mode=mode)
            backend.setup_workspace(str(current),SimpleNamespace(output_dir=str(output)))
            results=[]
            for path in ['/kb-seed/chroma.sqlite3',str(private/'chroma.sqlite3'),'/app/scripts/chroma_readonly_mcp.py','/app/codeql_runtime/codeql/codeql']:
                probe=subprocess.run([backend.cli_path,'sandbox',*backend.config_args,'-P','experiment','-C','/app',
                                      'sh','-c','if test -r "$1"; then echo READABLE; else echo DENIED_OR_ABSENT; fi','sh',path],
                                     capture_output=True,text=True,timeout=30)
                results.append(dict(path=path,result=probe.stdout.strip(),exit_code=probe.returncode))
            print(json.dumps(dict(mode=mode,probes=results)),flush=True)
