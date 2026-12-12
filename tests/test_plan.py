import contextlib, io, json, os, pathlib, sys, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import plan


class PlanTests(unittest.TestCase):
    def planned(self, environment, release=''):
        with tempfile.TemporaryDirectory() as directory:
            output = pathlib.Path(directory) / 'output'
            environment = {**environment, 'GITHUB_OUTPUT': str(output)}
            with patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(io.StringIO()):
                with patch.object(plan.nano, 'latest', return_value='v-test') as latest:
                    with patch.object(plan.sp, 'run', return_value=type('Result', (), {'stdout': release})()):
                        plan.main()
            result = dict(line.split('=', 1) for line in output.read_text().splitlines())
            return result, latest.call_args_list

    def test_incomplete_release_is_rebuilt(self):
        assets = [{'name': name} for name in ('app.apk', 'app-source.tar.gz', 'SHA256SUMS')]
        release = {'body': 'patches ' + plan.patch_hash(), 'assets': assets}
        self.assertEqual(self.planned({}, json.dumps(release))[0]['any'], '0')
        assets.pop()
        self.assertEqual(self.planned({}, json.dumps(release))[0]['any'], '1')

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

    def test_desktop_workflow_plans_windows_and_macos(self):
        result, calls = self.planned({'BUILD_TARGET': 'desktop', 'FORCE_BUILD': 'true', 'BUILD_LINUX_X64': 'false'})
        self.assertEqual([call.args for call in calls], [('desktop',)])
        self.assertEqual(list(json.loads(result['tags'])), ['desktop'])
        matrix = json.loads(result['matrix'])['include']
        platforms = [item['platform'] for item in matrix]
        self.assertEqual(platforms, ['windows-x64', 'macos-arm64', 'macos-x64'])
        self.assertEqual([item['source'] for item in matrix], ['1', '0', '0'])
        self.assertEqual(result['any'], '1')

    def test_desktop_workflow_filters_platform(self):
        result_win, _ = self.planned({
            'BUILD_TARGET': 'desktop', 'FORCE_BUILD': 'true',
            'BUILD_WINDOWS_X64': 'true', 'BUILD_MACOS_ARM64': 'false',
            'BUILD_MACOS_X64': 'false', 'BUILD_LINUX_X64': 'false'
        })
        matrix_win = json.loads(result_win['matrix'])['include']
        self.assertEqual([item['platform'] for item in matrix_win], ['windows-x64'])
        self.assertEqual(matrix_win[0]['source'], '1')

        result_mac_intel, _ = self.planned({
            'BUILD_TARGET': 'desktop', 'FORCE_BUILD': 'true',
            'BUILD_WINDOWS_X64': 'false', 'BUILD_MACOS_ARM64': 'false',
            'BUILD_MACOS_X64': 'true', 'BUILD_LINUX_X64': 'false'
        })
        matrix_mac_intel = json.loads(result_mac_intel['matrix'])['include']
        self.assertEqual([item['platform'] for item in matrix_mac_intel], ['macos-x64'])
        self.assertEqual(matrix_mac_intel[0]['os'], 'macos-15-intel')
        self.assertEqual(matrix_mac_intel[0]['source'], '1')


if __name__ == '__main__':
    unittest.main()
