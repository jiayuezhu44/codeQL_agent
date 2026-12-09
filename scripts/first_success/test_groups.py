"""Check parallel scheduling and per-group credential routing without Docker."""
import threading
import unittest
from pathlib import Path

from run import GROUP_KEY_ENVS, OUTPUT_ROOT, batch_path, group_tasks, resolve_group_keys, run_groups


def tasks():
    return [dict(dataset=dataset, method=method, task_id=task_id)
            for dataset, method in GROUP_KEY_ENVS for task_id in ('one', 'two', 'three')]


class GroupTests(unittest.TestCase):
    def test_five_groups_overlap_but_each_group_and_database_are_serial(self):
        barrier = threading.Barrier(5, timeout=5)
        lock = threading.Lock()
        active_groups, active_databases, seen = set(), set(), []
        peak = 0

        def callback(task, number, total):
            nonlocal peak
            group = (task['dataset'], task['method'])
            database = task['task_id'] if task['dataset'] == 'java' else None
            with lock:
                self.assertNotIn(group, active_groups)
                if database:
                    self.assertNotIn(database, active_databases)
                    active_databases.add(database)
                active_groups.add(group)
                peak = max(peak, len(active_groups))
            try:
                if number == 1:
                    barrier.wait()
                with lock:
                    seen.append((group, task['task_id']))
            finally:
                with lock:
                    active_groups.remove(group)
                    if database:
                        active_databases.remove(database)

        failures = run_groups(tasks(), callback, 5, threading.Event())
        self.assertEqual(failures, {})
        self.assertEqual(peak, 5)
        self.assertEqual(len(seen), 15)
        self.assertEqual(len(set(seen)), 15)

    def test_one_failed_group_does_not_stop_other_groups(self):
        seen = []
        lock = threading.Lock()

        def callback(task, number, total):
            if task['method'] == 'qlcoder':
                raise RuntimeError('simulated failed group')
            with lock:
                seen.append(task)

        failures = run_groups(tasks(), callback, 5, threading.Event())
        self.assertEqual(set(failures), {'java/qlcoder'})
        self.assertEqual(len(seen), 12)

    def test_group_keys_override_shared_key_without_prompting(self):
        env = {'MY_API_KEY': 'shared-test-value', 'FS_QLCODER_KEY': 'qlcoder-test-value'}
        keys = resolve_group_keys(tasks(), env, prompt=lambda _: self.fail('Unexpected prompt'))
        self.assertEqual(keys[('java', 'qlcoder')], 'qlcoder-test-value')
        self.assertEqual(keys[('java', 'ours_metaop')], 'shared-test-value')
        self.assertEqual(env['MY_API_KEY'], 'shared-test-value')

    def test_five_independent_keys_need_no_shared_key(self):
        env = {name: 'test-value-' + str(i) for i, name in enumerate(GROUP_KEY_ENVS.values())}
        keys = resolve_group_keys(tasks(), env, prompt=lambda _: self.fail('Unexpected prompt'))
        self.assertEqual(len(set(keys.values())), 5)
        self.assertEqual(set(keys), set(group_tasks(tasks())))

    def test_output_batches_stay_under_token_directory(self):
        self.assertEqual(batch_path(Path('sample-batch'), 'all'), (OUTPUT_ROOT / 'sample-batch').resolve())
        self.assertEqual(batch_path(None, 'all').parent, OUTPUT_ROOT.resolve())
        with self.assertRaises(ValueError):
            batch_path(Path('../outside-token'), 'all')
        with self.assertRaises(ValueError):
            batch_path(OUTPUT_ROOT.resolve(), 'all')


if __name__ == '__main__':
    unittest.main()
