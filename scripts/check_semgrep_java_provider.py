"""Validate provider routing and existing Codex sandbox probes without an API call."""
import argparse
import logging
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import tomllib
from prepare_semgrep_java_provider import export_provider


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-config',type=Path,required=True)
    p.add_argument('--api-env',choices=['MY_API_KEY','OPENAI_API_KEY'],default='MY_API_KEY')
    a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix='semgrep-provider-check-') as temp:
        root=Path(temp)
        config=root/'config'
        export_provider(a.input_config,config,a.api_env)
        os.environ['CODEX_HOME']=str(config)
        os.environ['CODEX_MODEL_PROVIDER']='experiment_key'
        os.environ['CODEQL_METAOP_COLLECTION']='codeql_java_metaops'
        os.environ['CHROMA_HOST']=''
        output=root/'output'
        current=output/'current'
        current.mkdir(parents=True)
        os.environ['EXPERIMENT_OUTPUT_ROOT']=str(output)
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
        from agent_backends.codex_backend import CodexBackend
        task=SimpleNamespace(output_dir=str(output))
        for mode in ['rag_atomic_no_metaop_mcp','rag_atomic_mcp']:
            backend=CodexBackend('gpt-5.6-luna',logging.getLogger(__name__),ablation_mode=mode)
            backend.setup_workspace(str(current),task)
            print(mode+': provider routing and runtime/output isolation passed (no model request)',flush=True)


if __name__=='__main__':
    main()
