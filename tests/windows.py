"""Portable policy checks plus exercises on an actual Windows kernel."""
from pathlib import Path
import os
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app'))
import portable


class Policy(unittest.TestCase):
    def test_acl(self):
        user, admin, system = 'S-1-5-21-1', 'S-1-5-32-544', 'S-1-5-18'
        for owner in (user, admin, system):
            self.assertTrue(portable.private_acl(user, owner, [user, admin, system]))
            for other in ('S-1-1-0', 'S-1-5-32-545', 'S-1-5-21-2', None):
                self.assertFalse(portable.private_acl(user, owner, [user, other]))
                self.assertFalse(portable.private_acl(user, other, [user]))
        self.assertFalse(portable.private_acl(user, user, []))

    def test_names(self):
        for name in ['CON', 'nul.csv', 'con .xlsx', 'foo.', 'foo ', 'a:b', 'LPT²', 'com1.log', 'CONOUT$']:
            self.assertFalse(portable.win_component(name), name)
        for name in ["韩 文&%!()'한", 'computer', 'a.b', 'CONSOLE']:
            self.assertTrue(portable.win_component(name), name)

    def test_quote(self):
        self.assertEqual(portable.powershell(["D:\\路 径&%!()'\\python.exe", 'a$b', '']),
                         "& 'D:\\路 径&%!()''\\python.exe' 'a$b' ''")


if __name__ == '__main__':
    unittest.main()
