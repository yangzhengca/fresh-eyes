import unittest

from greeting import greet


class GreetingTest(unittest.TestCase):
    def test_public_greeting(self):
        self.assertEqual(greet("Ada"), "Hello, Ada!")
