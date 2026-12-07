"""Hardware-independent regression tests for legacy interface grouping."""

import unittest

from usb.legacy import Configuration


class _Interface(list):
    def __init__(self, number, alternate):
        super().__init__()
        self.bInterfaceNumber = number
        self.bAlternateSetting = alternate
        self.iInterface = 0
        self.bInterfaceClass = 0
        self.bInterfaceSubClass = 0
        self.bInterfaceProtocol = 0


class _Configuration(list):
    iConfiguration = 0
    bMaxPower = 50
    bmAttributes = 0x80
    wTotalLength = 9
    bConfigurationValue = 1


class LegacyInterfaceGroupingTest(unittest.TestCase):
    def assert_groups(self, descriptors, expected):
        cfg = Configuration(_Configuration(
            _Interface(number, alternate) for number, alternate in descriptors))
        actual = [[(i.interfaceNumber, i.alternateSetting) for i in group]
                  for group in cfg.interfaces]
        self.assertEqual(actual, expected)

    def test_multiple_interfaces_same_alternate(self):
        self.assert_groups([(0, 0), (1, 0)], [[(0, 0)], [(1, 0)]])

    def test_multiple_alternates_per_interface(self):
        self.assert_groups([(0, 0), (0, 1), (1, 0), (1, 1)],
                           [[(0, 0), (0, 1)], [(1, 0), (1, 1)]])

    def test_nonconsecutive_interface_numbers(self):
        self.assert_groups([(4, 0), (2, 0), (4, 1)],
                           [[(2, 0)], [(4, 0), (4, 1)]])

    def test_empty_configuration(self):
        self.assert_groups([], [])


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        LegacyInterfaceGroupingTest)


if __name__ == '__main__':
    unittest.main()
