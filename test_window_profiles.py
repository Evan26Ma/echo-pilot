import unittest

from core import Stop
import window_io
from window_profiles import CLOUD, LOCAL, get_profile


class WindowProfileTests(unittest.TestCase):
    def test_local_identity_is_exact(self):
        self.assertTrue(LOCAL.matches_title('鸣潮'))
        self.assertTrue(LOCAL.matches_class('UnrealWindow'))
        self.assertTrue(LOCAL.matches_program(r'C:\Games\client-win64-shipping.exe'))
        self.assertFalse(LOCAL.matches_title('云·鸣潮'))
        self.assertFalse(LOCAL.matches_program(r'C:\Program Files\Microsoft\Edge\msedge.exe'))

    def test_cloud_identity_requires_title_and_allowed_container(self):
        self.assertTrue(CLOUD.matches_title('云·鸣潮 - Microsoft Edge'))
        self.assertTrue(CLOUD.matches_class('Chrome_WidgetWin_1'))
        self.assertTrue(CLOUD.matches_program(r'C:\Program Files\Microsoft\Edge\msedge.exe'))
        self.assertFalse(CLOUD.matches_title('鸣潮'))
        self.assertFalse(CLOUD.matches_program(r'C:\Games\client-win64-shipping.exe'))
        self.assertFalse(CLOUD.allow_input)

    def test_unknown_profile_falls_back_only_for_internal_default(self):
        self.assertIs(get_profile(None), LOCAL)
        self.assertEqual(get_profile('cloud'), CLOUD)

    def test_cloud_window_cannot_be_armed(self):
        with self.assertRaisesRegex(Stop, '只读'):
            window_io.Window(True, lambda: None, target='cloud')


if __name__ == '__main__':
    unittest.main(verbosity=2)
