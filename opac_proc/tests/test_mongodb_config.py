import os
import unittest
from unittest.mock import patch

from opac_proc.web.config import mongodb_settings


class MongoDBSettingsTestCase(unittest.TestCase):

    def test_uri_has_precedence_over_host_and_port(self):
        env = {
            'TEST_MONGODB_NAME': 'example',
            'TEST_MONGODB_URI': (
                'mongodb://node-a.invalid:27017,node-b.invalid:27017/example'
                '?replicaSet=rs0&authSource=admin'
            ),
            'TEST_MONGODB_HOST': 'ignored',
            'TEST_MONGODB_PORT': '27018',
        }
        with patch.dict(os.environ, env, clear=False):
            settings = mongodb_settings('TEST_MONGODB', 'default')

        self.assertEqual('example', settings['db'])
        self.assertEqual(env['TEST_MONGODB_URI'], settings['host'])
        self.assertNotIn('port', settings)

    def test_log_uri_selects_database_even_with_compose_default(self):
        env = {
            'OPAC_PROC_LOG_MONGODB_NAME': 'opac_proc_logs',
            'OPAC_PROC_LOG_MONGODB_URI': (
                'mongodb://test-user@node-a.invalid,node-b.invalid/example_logs?authSource=admin'
            ),
            'MONGODB_RS_USER': 'fallback',
            'MONGODB_RS_PASSWORD': 'fallback',
        }
        with patch.dict(os.environ, env, clear=True):
            settings = mongodb_settings('OPAC_PROC_LOG_MONGODB', 'default')
        self.assertEqual(settings['db'], 'example_logs')
        self.assertNotIn('username', settings)

    def test_legacy_uuid_representation_is_passed_to_flask_mongoengine(self):
        env = {'OPAC_PROC_MONGODB_URI': (
            'mongodb://mongo/example_jobs?uuidRepresentation=pythonLegacy'
        )}
        with patch.dict(os.environ, env, clear=True):
            settings = mongodb_settings('OPAC_PROC_MONGODB', 'opac_proc')
        self.assertEqual(settings['uuidRepresentation'], 'pythonLegacy')

    def test_legacy_host_and_port_remain_supported(self):
        env = {
            'TEST_MONGODB_NAME': 'legacy',
            'TEST_MONGODB_HOST': 'mongo',
            'TEST_MONGODB_PORT': '27019',
        }
        with patch.dict(os.environ, env, clear=True):
            settings = mongodb_settings('TEST_MONGODB', 'default')

        self.assertEqual(
            {'db': 'legacy', 'host': 'mongo', 'port': 27019}, settings
        )

    def test_replica_set_credentials_are_fallbacks(self):
        env = {
            'MONGODB_RS_USER': 'replica-user',
            'MONGODB_RS_PASSWORD': 'replica-password',
        }
        with patch.dict(os.environ, env, clear=True):
            settings = mongodb_settings('TEST_MONGODB', 'example')

        self.assertEqual('replica-user', settings['username'])
        self.assertEqual('replica-password', settings['password'])


if __name__ == '__main__':
    unittest.main()
