# coding:utf-8

from flask_testing import TestCase
from opac_proc.web.webapp import create_app


class BaseTestCase(TestCase):

    def __init__(self, *args, **kwargs):
        super(BaseTestCase, self).__init__(*args, **kwargs)

    def create_app(self):
        return create_app(test_mode=True)
