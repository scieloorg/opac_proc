import secrets
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, call, patch
from uuid import uuid4

from bs4 import BeautifulSoup
from flask import Flask
from flask_login import LoginManager, UserMixin, login_user
from redis import Redis
from rq import Queue, SimpleWorker

from opac_proc.core import scilista
from opac_proc.web import config
from opac_proc.web.scilista import panel


class WorkflowTests(TestCase):
    def setUp(self):
        self.collection = "test-" + uuid4().hex
        self.redis = Redis(**config.REDIS_SETTINGS)
        self.queue = Queue("scilista-" + self.collection, connection=self.redis)
        self.items = [("collection", None, "c"), ("article", "article-a", "a")]
        for name, value in (("SCILISTA_ENABLED", True), ("OPAC_PROC_COLLECTION", self.collection)):
            p = patch.object(config, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.clean_keys)

    def clean_keys(self):
        _, job = scilista.current_run(self.redis, self.collection)
        if job:
            job.delete()
        self.queue.delete()
        self.redis.delete("scilista:latest:" + self.collection)

    def perform(self, fail_at=None):
        def process(stage, item):
            if (stage, item) == fail_at:
                raise ValueError("simulated failure")
        self.assertTrue(scilista.submit(self.redis, self.collection, "", "operator", "example issue"))
        with patch.object(scilista, "resolve", return_value=self.items) as resolve, \
             patch.object(scilista, "process_item", side_effect=process) as task:
            SimpleWorker([self.queue], connection=self.redis).work(burst=True)
        resolve.assert_called_once_with(self.collection, "example issue")
        return scilista.current_run(self.redis, self.collection)[1], task.call_args_list

    def test_full_batch_barriers(self):
        job, calls = self.perform()
        self.assertEqual(calls, [call(stage, item) for stage in ("extract", "transform", "load")
                                 for item in self.items])
        self.assertEqual(job.get_status(), "finished")
        self.assertEqual(job.meta["completed"], 2)
        # A stale POST must not start another job even after completion.
        self.assertFalse(scilista.submit(self.redis, self.collection, "", "operator", "example issue"))

    def test_transform_failure_blocks_all_loads(self):
        job, calls = self.perform(("transform", self.items[-1]))
        self.assertEqual(job.get_status(), "failed")
        self.assertEqual((job.meta["stage"], job.meta["completed"]), ("transform", 1))
        self.assertFalse(any(stage == "load" for (stage, _), _kwargs in calls))

    def test_extract_failure_blocks_transform(self):
        job, calls = self.perform(("extract", self.items[0]))
        self.assertEqual(job.get_status(), "failed")
        self.assertEqual(calls, [call("extract", self.items[0])])

    def test_two_simultaneous_clicks_create_one_job(self):
        barrier = Barrier(2)
        def click(_):
            barrier.wait(timeout=5)
            return scilista.submit(self.redis, self.collection, "", "operator", "example issue")
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(click, range(2))), [False, True])
        self.assertEqual(len(self.queue.job_ids), 1)
        self.assertFalse(scilista.submit(self.redis, self.collection, self.queue.job_ids[0],
                                         "operator", "another list"))


class PanelTests(TestCase):
    def setUp(self):
        class Operator(UserMixin):
            id = "test-operator"
            active = True
        user = Operator()
        # Use the real panel template; avoid importing or executing production jobs.
        app = Flask("opac_proc.web")
        app.config.update(TESTING=True, SECRET_KEY=secrets.token_hex(),
                          SCILISTA_ENABLED=False, SCILISTA_OPERATORS={user.id},
                          OPAC_PROC_COLLECTION="example", REDIS_SETTINGS={})
        login = LoginManager(app)
        login.user_loader(lambda _: user)
        app.register_blueprint(panel)

        @app.get("/test-sign-in")
        def sign_in():
            login_user(user)
            return "ok"

        self.app = app
        self.client = app.test_client()
        self.client.get("/test-sign-in")

    def test_disabled_and_unauthorized(self):
        self.assertEqual(self.client.post("/scilista/start").status_code, 404)
        self.app.config.update(SCILISTA_ENABLED=True, SCILISTA_OPERATORS=set())
        self.assertEqual(self.client.post("/scilista/start").status_code, 403)
        self.assertEqual(self.app.test_client().get("/scilista/").status_code, 403)

    def test_post_requires_csrf(self):
        self.app.config["SCILISTA_ENABLED"] = True
        with patch("opac_proc.web.scilista.submit") as submit:
            self.assertEqual(self.client.post("/scilista/start").status_code, 400)
            submit.assert_not_called()

    def test_form_submits_server_side_snapshot(self):
        from jinja2 import ChoiceLoader, DictLoader
        self.app.jinja_loader = ChoiceLoader([DictLoader({
            "base.html": "{% block content %}{% endblock %}"}), self.app.jinja_loader])
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"example issue\n")
            f.flush()
            self.app.config.update(SCILISTA_ENABLED=True, SCILISTA_FILE=f.name)
            with patch("opac_proc.web.scilista.current_run", return_value=("", None)), \
                 patch("opac_proc.web.scilista.submit", return_value=True) as submit:
                page = self.client.get("/scilista/")
                form = BeautifulSoup(page.data, "html.parser").find("form")
                values = {el["name"]: el.get("value", "") for el in form.find_all("input")}
                result = self.client.post(form["action"], data=values)
                self.assertEqual(result.status_code, 303)
                self.assertEqual(submit.call_args.args[1:], ("example", "", "test-operator", "example issue\n"))

    def test_failed_batch_shows_progress_without_traceback(self):
        from jinja2 import ChoiceLoader, DictLoader
        self.app.jinja_loader = ChoiceLoader([DictLoader({
            "base.html": "{% block content %}{% endblock %}"}), self.app.jinja_loader])
        self.app.config["SCILISTA_ENABLED"] = True
        job = SimpleNamespace(id="sample", get_status=lambda: "failed",
                              meta={"stage": "transform", "completed": 1, "total": 2,
                                    "operator": "operator", "item": "sample-article"})
        with patch("opac_proc.web.scilista.current_run", return_value=("sample", job)):
            body = self.client.get("/scilista/").get_data(as_text=True)
        for text in ("Falhou", "Transformação", "1 / 2", "sample-article"):
            self.assertIn(text, body)


class SelectionTests(TestCase):
    def test_invalid_lists_stop_before_db_access(self):
        with patch("opac_proc.datastore.mongodb_connector.get_db_connection") as connect:
            for text in ("", "example", "one two three"):
                with self.assertRaises(ValueError):
                    scilista.resolve("example", text)
            connect.assert_not_called()

    def test_resolves_once_and_captures_all_load_identifiers(self):
        client = MagicMock()
        client.journals.return_value = [SimpleNamespace(acronym="j", scielo_issn="issn")]
        client.get_issue_code_from_label.return_value = "issue"
        client.documents.return_value = [SimpleNamespace(code="article")] * 2
        kinds = ("Collection", "Journal", "Issue", "Article")
        models = {k + "IdModel": MagicMock() for k in kinds}
        for k in kinds:
            models[k + "IdModel"].objects.get.return_value.uuid = k
        with patch("opac_proc.datastore.mongodb_connector.get_db_connection"), \
             patch("articlemeta.client.ThriftClient", return_value=client), \
             patch.multiple("opac_proc.datastore.identifiers_models", **models):
            batch = scilista.resolve("example", "j label\nj label\n")
        self.assertEqual(batch, [("collection", None, "Collection"), ("journal", "issn", "Journal"),
                                 ("issue", "issue", "Issue"), ("article", "article", "Article")])
        client.get_issue_code_from_label.assert_called_once_with("label", "issn", "example")
        client.documents.assert_called_once()
