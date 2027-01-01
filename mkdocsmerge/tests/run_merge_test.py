import os
import shutil
import tempfile
import unittest
from pathlib import Path

import mkdocsmerge.merge

from .utils import generate_website, make_simple_yaml


class TestRunMerge(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.owd = os.getcwd()
        os.chdir(self.tmpdir)

    def test_implicit_master_keeps_automatic_navigation(self):
        master = Path("Master")
        master.mkdir()
        config = master / "mkdocs.yml"
        config.write_text("site_name: Master\n# navigation is automatic\n")
        generate_website(self.tmpdir, "Child")

        data = mkdocsmerge.merge.run_merge("Master", ["Child"], True, lambda x: None)

        self.assertNotIn("nav", data)
        self.assertEqual(config.read_text(), "site_name: Master\n# navigation is automatic\n")
        self.assertTrue((master / "docs/child_website/index.md").is_file())

    def test_implicit_site_discovers_markdown_under_custom_docs_dir(self):
        generate_website(self.tmpdir, "Master")
        docs = Path("Child/manual")
        (docs / "guide").mkdir(parents=True)
        Path("Child/mkdocs.yml").write_text("site_name: Child Site\ndocs_dir: manual\n")
        (docs / "index.md").write_text("# Home")
        (docs / "guide/install.md").write_text("# Install")
        (docs / "image.png").write_bytes(b"")

        for _ in range(2):
            data = mkdocsmerge.merge.run_merge("Master", ["Child"], True, lambda x: None)
            self.assertEqual(data["nav"], [
                {"Home": "index.md"},
                {"Child Site": ["child_site/index.md", {"Guide": ["child_site/guide/install.md"]}]},
            ])
        self.assertTrue(Path("Master/docs/child_site/image.png").is_file())

    def test_legacy_pages_setting_is_still_rejected(self):
        generate_website(self.tmpdir, "Master")
        Path("Child").mkdir()
        Path("Child/mkdocs.yml").write_text("site_name: Child\npages: [index.md]\n")
        with self.assertRaisesRegex(ValueError, "pages"):
            mkdocsmerge.merge.run_merge("Master", ["Child"], True, lambda x: None)

    def test_run_merge(self):

        docs_dir_map = {"__master__": "master_docs", "Test": "test_docs"}

        site_names = ["__master__", "Foo", "Bar", "Test"]
        for site_name in site_names:
            docs_dir = docs_dir_map.get(site_name, None)
            yml = make_simple_yaml(site_name, docs_dir)
            generate_website(self.tmpdir, site_name, yml)

        merged_pages = mkdocsmerge.merge.run_merge(site_names[0], site_names[1:], True, lambda x: None)

        for site_name in site_names[1:]:
            index_path = os.path.join(site_name, docs_dir_map.get(site_name, "docs"), "index.md")
            self.assertTrue(os.path.exists(index_path))

            docs_dir_path = os.path.join(
                site_names[0],
                docs_dir_map.get(site_names[0], "docs"),
                "%s_website" % site_name.lower(),
            )
            self.assertTrue(os.path.exists(docs_dir_path))

        self.assertEqual(
            merged_pages,
            {
                "site_name": "__master__ Website",
                "nav": [
                    {"Home": "index.md"},
                    {"Foo Website": [{"Home": "foo_website/index.md"}]},
                    {"Bar Website": [{"Home": "bar_website/index.md"}]},
                    {"Test Website": [{"Home": "test_website/index.md"}]},
                ],
                "docs_dir": "master_docs",
            },
        )

    def tearDown(self):
        # Avoid leaving the temp directory open until program exit (bug in
        # Windows)
        os.chdir(self.owd)
        shutil.rmtree(self.tmpdir)
