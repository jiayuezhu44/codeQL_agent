"""Container-side measurement adapter. Original checkouts are not edited."""
import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import traceback
from types import SimpleNamespace

from common import Journal, parse_codex_usage, save


class TokenBudgetReached(Exception):
    pass


def setup_qlcoder_uvx():
    """Use the same cached chroma-mcp executable as the PPT baseline launcher."""
    executable = Path('/uv-cache/archive-v0/Oacm1qRMofAy7ohF/bin/chroma-mcp')
    if not executable.is_file():
        raise FileNotFoundError('Historical QLCoder chroma-mcp cache missing: ' + str(executable))
    original = shutil.which('uvx')
    directory = Path('/tmp/first-success-bin')
    directory.mkdir(exist_ok=True)
    wrapper = directory / 'uvx'
    wrapper.write_text('#!/usr/bin/env python3\nimport os,sys\n'
        'if len(sys.argv)>1 and sys.argv[1]=="chroma-mcp":\n'
        ' os.execv(' + repr(str(executable)) + ',[' + repr(str(executable)) + ',*sys.argv[2:]])\n'
        'os.execv(' + repr(original) + ',[' + repr(original) + ',*sys.argv[1:]])\n', encoding='utf-8')
    wrapper.chmod(0o755)
    os.environ['PATH'] = str(directory) + ':' + os.environ['PATH']


def route_qlcoder_provider(agent):
    original_config = agent.backend._write_codex_config

    def write_config(*a, **kw):
        original_config(*a, **kw)
        dest = Path(os.environ['HOME']) / '.codex/config.toml'
        provider = Path('/provider/config.toml').read_text(encoding='utf-8')
        old = dest.read_text(encoding='utf-8')
        first, rest = provider.split('\n', 1)
        dest.write_text(first + '\n' + old + '\n' + rest, encoding='utf-8')
        import tomllib
        parsed = tomllib.loads(dest.read_text(encoding='utf-8'))
        assert parsed['model_provider'] == 'experiment_key'

    agent.backend._write_codex_config = write_config


def load_adapter(root):
    spec = importlib.util.spec_from_file_location('ppt_autochecker_adapter', root / 'scripts/ours_python30.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def preflight(args):
    """Import and inspect runtime dependencies without making model requests."""
    root = Path('/root/code_check' if args.method == 'autochecker_metaop' else '/app')
    sys.path[:0] = [str(root / 'src'), str(root)]
    if args.method == 'autochecker_metaop':
        adapter = load_adapter(root)
        adapter.validate()
        import generator_codeql_uniform as generator
        from config import get_chroma_client
        import retriever.retriever_codeql_uniform as retrieval
        client = get_chroma_client()
        collections = list(retrieval._PYTHON_DOC_COLLECTIONS) + ['python_codeql_metaops']
        if not Path(os.environ['AUTOCHECKER_EMBEDDING_MODEL']).is_dir():
            raise RuntimeError('Missing AutoChecker BGE embedding model')
        print('Native compiler retries:', generator.max_compiler_trys)
    elif args.method == 'qlcoder':
        import ql_agent
        from config import get_chroma_client
        client = get_chroma_client()
        collections = ['nist_cve_cache', 'cve_ast_cache', 'codeql_ql_reference']
        if not Path('/opt/codeql-lsp-mcp/dist/index.js').is_file():
            raise RuntimeError('Missing QLCoder LSP runtime')
        agent = ql_agent.QLAgentIterative(working_dir='/app', agent_type='codex',
                                        model=args.model, ablation_mode='full')
        route_qlcoder_provider(agent)
        agent.backend.setup_workspace('/results', SimpleNamespace())
    else:
        from src.ql_agent import QLAgentIterative
        from src.config import get_chroma_client
        client = get_chroma_client()
        if args.dataset == 'java':
            sys.path.insert(0, '/app/scripts')
            from check_java_knowledge import check_java_knowledge
            check_java_knowledge(args.method == 'ours_metaop')
            collections = ['nist_cve_cache', 'cwe_data']
        else:
            collections = ['codeql_language_guides', 'codeql_ql_reference',
                           'codeql_python_stdlib', 'codeql_local_queries',
                           'codeql_ql_metaop_catalog', 'codeql_python_metaops']
    counts = {name: client.get_collection(name).count() for name in collections}
    if not all(counts.values()):
        raise RuntimeError('Empty knowledge collections: ' + str(counts))
    cli = os.environ.get('CODEQL_PATH') or shutil.which('codeql')
    if not cli or not Path(cli).is_file():
        raise RuntimeError('CodeQL runtime missing')
    if args.method != 'autochecker_metaop' and not shutil.which('codex'):
        raise RuntimeError('Codex executable missing')
    if args.method.startswith('ours_'):
        from src.ql_agent import QLAgentIterative
        mode = 'rag_atomic_no_metaop_mcp' if args.method == 'ours_no_metaop' else 'rag_atomic_mcp'
        agent = QLAgentIterative(working_dir='/app', agent_type='codex', model=args.model,
                                ablation_mode=mode, use_codeql_compile_mcp=True)
        directory = Path('/results/sandbox-probe')
        directory.mkdir(exist_ok=True)
        if args.dataset == 'java':
            from src.adapter_QLCoder import make_task
            task = make_task('/qlcoder', args.task_id, '/results', args.model, args.max_rounds)
        else:
            task = SimpleNamespace(output_dir='/results', language='python', rule_id=args.task_id)
        agent.backend.setup_workspace(str(directory), task)
    print(json.dumps(dict(preflight='ok', method=args.method, counts=counts)), flush=True)


def instrument_agent(agent, journal):
    original_execute = agent.backend.execute_prompt

    async def execute(prompt, env, cwd, phase_name):
        try:
            result = await original_execute(prompt, env, cwd, phase_name)
        except Exception:
            journal.usage(phase_name, parse_codex_usage(''))
            raise
        usage = parse_codex_usage(result.get('stdout', ''))
        if result.get('returncode') != 0:
            # A killed/failed turn can have unreported billable tokens.
            usage['usage_complete'] = False
        journal.usage(phase_name, usage)
        # Fix this experiment's metrics as well as the normalized event log.
        result['api_usage'] = dict(total_input_tokens=usage['input_tokens'],
            total_output_tokens=usage['output_tokens'], total_cache_read_tokens=0,
            total_cache_creation_tokens=0, total_reasoning_tokens=usage['reasoning_output_tokens'],
            total_cost_usd=0, sessions_count=usage['usage_frames'],
            cached_input_tokens=usage['cached_input_tokens'], usage_complete=usage['usage_complete'])
        return result

    agent.backend.execute_prompt = execute
    original_test = agent._test_iteration_query

    async def test(context_result, task, output_dir, iteration):
        result = await original_test(context_result, task, output_dir, iteration)
        successful = agent._is_iteration_successful(result)
        journal.candidate(iteration, successful, query_path=result.query_path,
                          compilation_successful=result.compilation_successful,
                          evaluation_error=result.error)
        return result

    agent._test_iteration_query = test


async def run_agent(args, journal):
    sys.path[:0] = ['/app/src', '/app']
    mode = 'rag_atomic_no_metaop_mcp' if args.method == 'ours_no_metaop' else 'rag_atomic_mcp'
    if args.method == 'qlcoder':
        # Import in the same top-level mode as the original CLI.
        import ql_agent
        from data_types import VulnAnalysisTask
        from config import AST_CACHE, NVD_CACHE
        agent = ql_agent.QLAgentIterative(working_dir='/app', agent_type='codex',
                                        model=args.model, ablation_mode='full')
        route_qlcoder_provider(agent)
        base = Path('/app/cves') / args.task_id
        task = VulnAnalysisTask(cve_id=args.task_id,
            vuln_db_path=str(base / (args.task_id + '-vul')),
            fixed_db_path=str(base / (args.task_id + '-fix')),
            fix_commit_diff=(base / (args.task_id + '.diff')).read_text(encoding='utf-8'),
            output_dir='/results/native', working_dir=None, max_iteration=args.max_rounds,
            model=args.model, ast_cache=AST_CACHE, nvd_cache=NVD_CACHE)
        instrument_agent(agent, journal)
        result = await agent.run_iterative_analysis(task, use_cache=True)
    elif args.dataset == 'java':
        from src.adapter_QLCoder import make_task
        from src.ql_agent_QLCoder import QLAgentQLCoder
        agent = QLAgentQLCoder(working_dir='/app', agent_type='codex', model=args.model,
                             ablation_mode=mode, use_codeql_compile_mcp=True)
        task = make_task('/qlcoder', args.task_id, '/results/native', args.model, args.max_rounds)
        instrument_agent(agent, journal)
        result = await agent.run_iterative_analysis(task, use_cache=False)
    else:
        from src.ql_agent import QLAgentIterativeCLI
        cli = QLAgentIterativeCLI(working_dir='/app', agent_type='codex', model=args.model,
                                 ablation_mode=mode, use_codeql_compile_mcp=True)
        instrument_agent(cli.agent, journal)
        success = await cli.analyze_task(
            '/app/datasets/ha_selected_30/prepared/' + args.task_id + '/task.json',
            output_dir='/results/native', max_iteration=args.max_rounds,
            cache_phase_output=False, model=args.model,
            resume_results_dir=args.continue_results,
            resume_after_iteration=args.continue_after)
        result = dict(success=success)
    save('/results/native_result.json', {k: v for k, v in result.items()
                                        if k not in ('phase3_iterations', 'phase1_output', 'phase2_output')})
    err = result.get('error')
    if err and str(err).startswith('Max iterations'):
        err = None
    return journal.finish(error=err, native_success=result.get('success', False))


def run_autochecker(args, journal):
    root = Path('/root/code_check')
    sys.path[:0] = [str(root / 'src'), str(root)]
    adapter = load_adapter(root)
    import llm_interface.llm_provider as provider
    original_retryable = provider._is_retryable

    def retryable(exc):
        # Failed streaming requests may already be billed even when their final
        # usage event is lost. Keep the trajectory, flag its cost as incomplete.
        journal.usage('autochecker_failed_request', parse_codex_usage(''))
        return original_retryable(exc)

    provider._is_retryable = retryable
    original_init = adapter.Evaluator.__init__
    original_locations = adapter.Evaluator.locations
    active = {}

    class FirstSuccess(Exception):
        pass

    def resume_checker_augmentation(instance, generator):
        """Resume one interrupted per-sample augmentation without resetting its round budget."""
        stable_path = Path(args.resume_stable_checker)
        working_path = Path(args.resume_working_checker)
        for path in (stable_path, working_path):
            if not path.is_file():
                raise FileNotFoundError('Missing AutoChecker recovery query: ' + str(path))

        shutil.copy2(stable_path, instance.query_path)
        cur = generator.Checker_CodeQL(instance._get_checker_code(), [])
        passed, failed, _ = instance._run_all(cur)
        cur.set_passed_cases(passed)
        current_case = next(
            (case for case in instance.all_test_cases
             if Path(case.get_case_path()).name == args.resume_case_name),
            None,
        )
        if current_case is None:
            raise RuntimeError(
                f'Recovery case {args.resume_case_name!r} is missing from the task'
            )
        first_round = args.resume_next_round
        if current_case not in failed:
            # The best saved stable Checker can already fix the sample whose
            # request was interrupted. Continue with a sample that still fails;
            # the interrupted working query was never accepted into the stable
            # Checker and must not replace it in this branch.
            if not failed:
                instance.rule.add_checker(cur)
                return instance.rule.get_checkers()
            current_case = failed[0]
            first_round = 1
        else:
            shutil.copy2(working_path, instance.query_path)

        def attempt_case(case, first_round):
            rnd = first_round
            while rnd <= args.resume_full_rounds:
                code, _ = instance._gen_case_with_checker(case, cur)
                if not code:
                    return False
                instance._save_checker_code(code)
                _, stdout, stderr, compiler_ok = generator.compiler_code_ql(instance.query_path)
                try_count = 1
                while not compiler_ok:
                    if try_count > generator.max_compiler_trys:
                        break
                    ql = instance._get_checker_code()
                    steps, api_s, doc_s, op_s = instance._analyze_compiler_error(
                        str(stdout + stderr), ql)
                    repair_q = generator.get_prompt_for_Codeql('repair_compiler_error_code').format(
                        query_code=ql, compiler_error_info=str(stdout + stderr),
                        repair_steps=steps, api_suggest_string=api_s,
                        doc_suggest_string=doc_s, query_op_suggest_string=op_s)
                    new_code = instance._llm_code(
                        'repair_compiler_error_code', repair_q, 'aug-repair')
                    if new_code:
                        instance._save_checker_code(new_code)
                    _, stdout, stderr, compiler_ok = generator.compiler_code_ql(instance.query_path)
                    try_count += 1
                if compiler_ok:
                    out = os.path.join(
                        os.path.dirname(case.get_case_path()),
                        f'{instance.rule.get_rule_name()}_output.csv')
                    db = generator.case_path_to_database_path(case.get_case_path())
                    _, wc = generator.run_code_ql_with_query(instance.query_path, db, out)
                    case_ok = (wc == 0) if case.get_flag() else (wc > 0)
                    if case_ok:
                        return True
                rnd += 1
            return False

        def accept_case():
            updated = instance._get_checker_code()
            cur.set_checker_code(updated)
            passed_now, _, _ = instance._run_all(cur)
            cur.set_passed_cases(passed_now)
            instance.rule.add_checker(generator.Checker_CodeQL(updated, passed_now))

        if attempt_case(current_case, first_round):
            accept_case()
        else:
            instance.skipped_test_cases.append(current_case)

        while True:
            cur.set_checker_code(instance._get_checker_code())
            passed, failed, all_ok = instance._run_all(cur)
            cur.set_passed_cases(passed)
            if all_ok or not failed:
                break
            advanced = False
            for case in failed[:]:
                if case in instance.skipped_test_cases:
                    continue
                if attempt_case(case, 1):
                    accept_case()
                    advanced = True
                    break
                instance.skipped_test_cases.append(case)
            if not advanced and all(case in instance.skipped_test_cases for case in failed):
                break
        return instance.rule.get_checkers()

    def evaluator_init(self, *a, **kw):
        original_init(self, *a, **kw)
        import generator_codeql_uniform as generator
        cls = generator.CodeQLGeneratorUniform
        init = cls.__init__
        track = cls._track_usage
        generate = cls.generate_checker

        def gen_init(instance, *aa, **kk):
            init(instance, *aa, **kk)
            active['agent'] = instance
            if args.continue_results:
                source = Path(args.continue_results)
                if not source.is_file():
                    raise FileNotFoundError('Missing continuation Checker: ' + str(source))
                shutil.copy2(source, instance.query_path)

        def track_usage(instance, callback):
            track(instance, callback)
            raw = generator.calculate_deepseek_cost(callback)
            inp, out = int(raw['prompt_tokens']), int(raw['completion_tokens'])
            journal.usage('autochecker_llm', dict(input_tokens=inp, output_tokens=out,
                total_tokens=inp + out, cached_input_tokens=int(raw.get('cached_tokens', 0)),
                reasoning_output_tokens=int(raw.get('reasoning_tokens', 0)),
                usage_complete=inp + out > 0, usage_source='response_callback'))
            if args.token_cap is not None and journal.totals()['observed_total_tokens'] >= args.token_cap:
                raise TokenBudgetReached(
                    f'Task cumulative Token cap reached: {args.token_cap}'
                )

        def generate_checker(instance):
            try:
                if args.resume_next_round is not None:
                    return resume_checker_augmentation(instance, generator)
                if args.continue_results:
                    current = generator.Checker_CodeQL(instance._get_checker_code(), [])
                    instance.rule.add_checker(current)
                    instance.skipped_test_cases = []
                    instance._checker_augmentation(current)
                    return instance.rule.get_checkers()
                return generate(instance)
            except FirstSuccess:
                # Return through the original adapter so its final evaluation and
                # summary are still written, without another model call.
                return [generator.Checker_CodeQL(instance._get_checker_code(), instance.all_test_cases)]

        cls.__init__, cls._track_usage, cls.generate_checker = gen_init, track_usage, generate_checker

    def locations(self, query):
        digest = hashlib.sha256(Path(query).read_bytes()).hexdigest()
        fresh = digest not in self.cache
        alerts = original_locations(self, query)
        recorded = set()
        for item in journal.candidates:
            saved = item.get('query_path')
            if saved and Path(saved).is_file():
                recorded.add(hashlib.sha256(Path(saved).read_bytes()).hexdigest())
        if fresh and digest not in recorded and 'agent' in active:
            matrix = dict(TP=0, FP=0, FN=0, TN=0)
            for sample in self.samples.values():
                pred = adapter.matches(sample, alerts)
                matrix[('TP' if pred else 'FN') if sample['label'] else ('FP' if pred else 'TN')] += 1
            success = matrix['FP'] == matrix['FN'] == 0
            candidate = journal.output / ('candidate_%03d.ql' % (len(journal.candidates) + 1))
            shutil.copy2(query, candidate)
            journal.candidate(None, success, candidate_index=len(journal.candidates) + 1,
                              query_path=str(candidate), confusion_matrix=matrix,
                              compilation_successful=True)
            if success:
                raise FirstSuccess()
        return alerts

    adapter.Evaluator.__init__ = evaluator_init
    adapter.Evaluator.locations = locations
    output = ('/results/native_continuation_%d_%d' % (args.continue_after + 1, args.max_rounds)
              if args.continue_results else '/results/native')
    if args.resume_next_round is not None:
        base_output = output
        suffix = 1
        while Path(output).exists():
            output = base_output + '_resume%d' % suffix
            suffix += 1
    native_rounds = (args.resume_full_rounds if args.resume_next_round is not None
                     else args.max_rounds - args.continue_after
                     if args.continue_results else args.max_rounds)
    try:
        adapter.run(SimpleNamespace(model=args.model, with_metaops=True,
            validate_result_format=True, max_round=native_rounds, rows=[args.row],
            output=output))
    except TokenBudgetReached as exc:
        save('/results/token_budget_reached.json', dict(
            cap=args.token_cap, observed_total_tokens=journal.totals()['observed_total_tokens'],
            message=str(exc)))
        return journal.finish(error=None, native_success=False)
    native = json.loads((Path(output) / 'summary.json').read_text(encoding='utf-8'))[0]
    error = native.get('error')
    if error == 'RuntimeError: Initial checker generation failed':
        error = None  # Native generation budget exhausted, not an infrastructure fault.
    return journal.finish(error=error, native_success=native.get('success', False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', choices=['python', 'java'], required=True)
    p.add_argument('--method', required=True)
    p.add_argument('--task-id', default='preflight')
    p.add_argument('--row', type=int)
    p.add_argument('--max-rounds', type=int, default=15)
    p.add_argument('--model', default='gpt-5.6-luna')
    p.add_argument('--preflight', action='store_true')
    p.add_argument('--continue-results')
    p.add_argument('--continue-after', type=int, default=0)
    p.add_argument('--resume-stable-checker')
    p.add_argument('--resume-working-checker')
    p.add_argument('--resume-case-name')
    p.add_argument('--resume-next-round', type=int)
    p.add_argument('--resume-full-rounds', type=int)
    p.add_argument('--token-cap', type=int)
    args = p.parse_args()
    if args.method == 'qlcoder':
        setup_qlcoder_uvx()
    if args.preflight:
        preflight(args)
        return 0
    journal = Journal('/results', args.task_id, args.method, args.max_rounds,
                      'per_sample_native' if args.method == 'autochecker_metaop' else 'outer_attempt',
                      resume=bool(args.continue_results))
    try:
        result = run_autochecker(args, journal) if args.method == 'autochecker_metaop' else asyncio.run(run_agent(args, journal))
    except Exception as exc:
        traceback.print_exc()
        result = journal.finish(error=type(exc).__name__ + ': ' + str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result['status'] in ('success', 'exhausted') else 2


if __name__ == '__main__':
    raise SystemExit(main())
