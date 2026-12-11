"""Exercise the same Git objects, static input admission and links the builder uses."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from portal import GitPreview, doc_link, markdown, reviewed_inputs, verify_page_links


class PublicSources(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_source_reads_committed_regular_blob(self):
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args]).decode().strip()
        git('init', '-q')
        (self.root / 'doc.md').write_bytes(b'committed')
        (self.root / 'link.md').symlink_to('doc.md')
        git('add', 'doc.md', 'link.md')
        git('-c','user.name=Fixture','-c','user.email=test@example.invalid','commit','-qm','Reviewed source')
        commit = git('rev-parse', 'HEAD')
        source = GitPreview(self.root, commit)
        (self.root / 'doc.md').write_bytes(b'not committed')
        self.assertEqual(source.read(commit, 'doc.md', 9), b'committed')
        for path in ('link.md', '../doc.md', 'absent.md', './doc.md'):
            with self.assertRaises(ValueError):
                source.read(commit, path)
        with self.assertRaises(ValueError):
            source.read(commit, 'doc.md', 8)
        with self.assertRaises(ValueError):
            source.read('0' * 40, 'doc.md')
        metadata = source.metadata()
        metadata.update(stars=1, forks=2, commits=3, contributors=4)
        file = self.root / 'metrics.json'
        file.write_text(json.dumps(metadata))
        self.assertEqual(metadata, source.metadata(file))
        metadata['commit_date'] = '2000-01-01T00:00:00Z'
        file.write_text(json.dumps(metadata))
        with self.assertRaises(ValueError):
            source.metadata(file)

    def test_approved_bytes_only(self):
        data = b'reviewed ordinary test input'
        (self.root / 'assets').mkdir()
        name = self.root / 'assets/test.txt'
        name.write_bytes(data)
        entry = {'assets/test.txt': (len(data),hashlib.sha256(data).hexdigest())}
        with patch('portal.PUBLIC_SITE_INPUTS', entry):
            result = reviewed_inputs(self.root)
            self.assertEqual(result[name.relative_to(self.root).as_posix()],data)
            name.write_bytes(data[::-1])
            with self.assertRaises(ValueError):
                reviewed_inputs(self.root)
            name.unlink()
            (self.root/'outside').write_bytes(data)
            name.symlink_to(self.root/'outside')
            with self.assertRaises(ValueError):
                reviewed_inputs(self.root)
            name.unlink()
            name.write_bytes(data)
            (self.root/'assets/extra.zip').write_bytes(b'PK\x03\x04nested')
            with self.assertRaises(ValueError):
                reviewed_inputs(self.root)
            self.assertEqual(result['assets/test.txt'], data)

    def test_local_links_and_fragments(self):
        a = self.root/'index.html'
        (self.root/'docs').mkdir()
        b = self.root/'docs/index.html'
        a.write_text('<a href="docs/#policy">Policy</a>')
        b.write_text('<h2 id="policy">Policy</h2>')
        verify_page_links(self.root)
        for bad in ('docs/missing', 'docs/#missing', '#policy'):
            a.write_text(f'<a href="{bad}">Policy</a>')
            with self.assertRaises(ValueError):
                verify_page_links(self.root)
        a.write_text('<h2 id="policy"></h2><h3 id="policy"></h3>')
        with self.assertRaises(ValueError):
            verify_page_links(self.root)

    def test_historical_list_anchors(self):
        src = '- <a id="old-report"></a>[Report](report.md)'
        body, _ = markdown(src, 'f'*40, {}, 'docs/example.md')
        self.assertIn('<li><a id="old-report"></a><a href=', body)
        table = '| Old index |\n|---|\n| <a id="former"></a><a id="ancient"></a>Report |'
        cell, _ = markdown(table, 'f'*40, {}, 'docs/index.md')
        self.assertIn('<td><a id="former"></a><a id="ancient"></a>Report</td>', cell)
        with self.assertRaises(ValueError):
            markdown(src + '\n' + src, 'f'*40, {}, 'docs/example.md')

    def test_policy_source_markup_and_local_fragment(self):
        license_comment = '<!-- SPDX-License-Identifier: GPL-2.0-only -->'
        text = license_comment + '\n# What We Distribute\n'
        body, _ = markdown(text,'f'*40,{},'LICENSES/README.md')
        self.assertIn(license_comment,body)
        self.assertIn('id="what-we-distribute"',body)
        self.assertEqual(doc_link('../LICENSES/README.md#what-we-distribute','f'*40,
            {'LICENSES/README.md':'/docs/read/software-policy/'},'docs/build.md'),
            '/docs/read/software-policy/#what-we-distribute')
