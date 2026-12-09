"""Export only provider routing, replacing embedded credentials with an env key."""
import argparse
import json
from pathlib import Path
import tomllib


def export_provider(source, output_dir, api_env='MY_API_KEY'):
    data = tomllib.loads(source.read_text(encoding='utf-8-sig'))
    selected = data.get('model_provider')
    providers = data.get('model_providers', {})
    if selected not in providers:
        raise ValueError('Configured model_provider has no matching custom provider definition')
    original = providers[selected]
    if not original.get('base_url'):
        raise ValueError('Custom provider base_url is missing')
    if api_env not in ('MY_API_KEY', 'OPENAI_API_KEY'):
        raise ValueError('Unsupported credential environment variable')
    # Do not export bearer tokens, user instructions, arbitrary headers, or MCPs.
    provider = {k: original[k] for k in ('name', 'base_url', 'wire_api') if k in original}
    provider.update(env_key=api_env, requires_openai_auth=False)
    lines = ['model_provider = "experiment_key"', '[model_providers.experiment_key]']
    lines += [key + ' = ' + json.dumps(value) for key, value in provider.items()]
    text = chr(10).join(lines) + chr(10)
    tomllib.loads(text)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir/'config.toml'
    with target.open('x', encoding='utf-8') as f:
        f.write(text)
    print(json.dumps(dict(source_provider=selected, runtime_provider='experiment_key',
                          credential_env=api_env, config_written=True)))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-config',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--api-env',choices=['MY_API_KEY','OPENAI_API_KEY'],default='MY_API_KEY')
    a=p.parse_args()
    export_provider(a.input_config,a.output_dir,a.api_env)
