import contextlib, io, json, os, pathlib, sys, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import plan


class PlanTests(unittest.TestCase):
    def planned(self, environment):
        with tempfile.TemporaryDirectory() as directory:
            output = pathlib.Path(directory) / 'output'
            environment = {**environment, 'GITHUB_OUTPUT': str(output)}
            with patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(io.StringIO()):
                with patch.object(plan.nano, 'latest', return_value='v-test') as latest:
                    with patch.object(plan.sp, 'run', return_value=type('Result', (), {'stdout': ''})()):
                        plan.main()
            result = dict(line.split('=', 1) for line in output.read_text().splitlines())
            return result, latest.call_args_list

    def test_default_workflow_still_plans_only_android(self):
        result, calls = self.planned({})
        self.assertEqual([call.args for call in calls], [('android',)])
        self.assertEqual(list(json.loads(result['tags'])), ['android'])
        self.assertEqual(json.loads(result['matrix'])['include'][0]['abi'], 'arm64-v8a')

    def test_browser_workflow_plans_only_browser(self):
        result, calls = self.planned({'BUILD_TARGET': 'browser', 'FORCE_BUILD': 'true'})
        self.assertEqual([call.args for call in calls], [('browser',)])
        self.assertEqual(list(json.loads(result['tags'])), ['browser'])
        self.assertEqual(json.loads(result['matrix'])['include'][0]['target'], 'browser')
        self.assertEqual(result['any'], '1')


if __name__ == '__main__':
    unittest.main()
