import os
import stat
import subprocess
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

ENTRYPOINT = Path(__file__).resolve().parents[3] / 'docker-entrypoint.sh'


class DockerEntrypointTests(SimpleTestCase):
    """The entrypoint reads the GUNICORN_* settings from the process environment, before Django loads
    posterform.env. A GUNICORN_BIND line in the env file would be ignored, and gunicorn would listen on
    every interface while trusting the Shib-Remote-User header, so the entrypoint refuses to start."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.env_file = self.dir / 'posterform.env'
        # A stub gunicorn that prints its arguments, so `web` can be run without the app.
        bin_dir = self.dir / 'bin'
        bin_dir.mkdir()
        stub = bin_dir / 'gunicorn'
        stub.write_text('#!/bin/sh\necho "gunicorn $*"\n')
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
        self.path = f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'

    def run_entrypoint(self, *args, **extra_env):
        env = {'PATH': self.path, 'POSTERFORM_ENV_FILE': str(self.env_file), **extra_env}
        return subprocess.run(['sh', str(ENTRYPOINT), *args], env=env, capture_output=True, text=True)

    def test_refuses_gunicorn_settings_in_the_env_file(self):
        self.env_file.write_text("SECRET_KEY='x'\nGUNICORN_BIND=127.0.0.1:8000\n")

        for command in (['web'], ['migrate'], ['true']):
            with self.subTest(command=command):
                result = self.run_entrypoint(*command)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn('GUNICORN_BIND', result.stderr)
                self.assertNotIn('gunicorn --bind', result.stdout)

    def test_refuses_exported_and_indented_gunicorn_settings(self):
        for line in ('export GUNICORN_WORKERS=2', '  GUNICORN_TIMEOUT=60'):
            with self.subTest(line=line):
                self.env_file.write_text(line + '\n')

                result = self.run_entrypoint('true')

                self.assertNotEqual(result.returncode, 0)

    def test_allows_commented_out_gunicorn_settings(self):
        self.env_file.write_text("# GUNICORN_BIND belongs in the container environment\nSECRET_KEY='x'\n")

        result = self.run_entrypoint('true')

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_runs_without_an_env_file(self):
        result = self.run_entrypoint('true')

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_web_binds_to_gunicorn_bind_from_the_container_environment(self):
        self.env_file.write_text("SECRET_KEY='x'\n")

        result = self.run_entrypoint('web', GUNICORN_BIND='127.0.0.1:8000')

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--bind 127.0.0.1:8000', result.stdout)
