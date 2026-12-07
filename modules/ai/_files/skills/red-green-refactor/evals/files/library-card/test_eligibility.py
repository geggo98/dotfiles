import unittest

from eligibility import Application, Person, is_eligible

ALICE = Person("Alice", "Example Street 1")
BOB = Person("Bob", "Example Street 1")


class EligibilityTest(unittest.TestCase):
    def test_single_card_is_eligible(self):
        self.assertTrue(is_eligible(Application("single", ALICE)))

    def test_family_card_with_second_person_is_eligible(self):
        self.assertTrue(is_eligible(Application("family", ALICE, BOB)))

    def test_family_card_without_second_person_is_rejected(self):
        self.assertFalse(is_eligible(Application("family", ALICE)))

    def test_unknown_card_type_is_rejected(self):
        self.assertFalse(is_eligible(Application("gold", ALICE)))


if __name__ == "__main__":
    unittest.main()
