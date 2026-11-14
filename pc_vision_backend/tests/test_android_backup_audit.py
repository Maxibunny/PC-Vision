"""Static privacy checks for Android resources (no Android SDK needed)."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

APP_MAIN = Path(__file__).resolve().parents[2] / 'pc-vision-android' / 'app' / 'src' / 'main'
ANDROID_NS = '{http://schemas.android.com/apk/res/android}'


class AndroidBackupPrivacyTests(unittest.TestCase):
    def test_manifest_disables_automatic_backups(self):
        app = ET.parse(APP_MAIN / 'AndroidManifest.xml').getroot().find('application')
        self.assertIsNotNone(app)
        self.assertEqual(app.attrib[ANDROID_NS + 'allowBackup'], 'false')

    def test_legacy_backup_excludes_user_files(self):
        root = ET.parse(APP_MAIN / 'res/xml/backup_rules.xml').getroot()
        self.assertEqual(root.tag, 'full-backup-content')
        excluded = {(e.attrib.get('domain'), e.attrib.get('path')) for e in root.findall('exclude')}
        for domain in ('file', 'sharedpref', 'database'):
            self.assertIn((domain, '.'), excluded)

    def test_android_12_excludes_cloud_and_device_transfer(self):
        root = ET.parse(APP_MAIN / 'res/xml/data_extraction_rules.xml').getroot()
        self.assertEqual(root.tag, 'data-extraction-rules')
        for section in ('cloud-backup', 'device-transfer'):
            rules = root.find(section)
            self.assertIsNotNone(rules)
            excluded = {(e.attrib.get('domain'), e.attrib.get('path')) for e in rules.findall('exclude')}
            for domain in ('file', 'sharedpref', 'database'):
                self.assertIn((domain, '.'), excluded)


if __name__ == '__main__':
    unittest.main()
