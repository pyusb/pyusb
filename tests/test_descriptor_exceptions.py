import unittest
from unittest.mock import patch

import usb.core


class DescriptorExceptionTest(unittest.TestCase):
    def test_getattr_missing_attribute(self):
        self.assertIs(usb.core._try_getattr(object(), 'missing'),
                      usb.core._sentinel)

    def test_getattr_propagates_base_exceptions(self):
        for error in (KeyboardInterrupt, SystemExit, GeneratorExit):
            with self.subTest(error=error):
                class Descriptor:
                    @property
                    def value(self):
                        raise error()

                with self.assertRaises(error):
                    usb.core._try_getattr(Descriptor(), 'value')

    def test_get_string_usb_error_fallback(self):
        with patch('usb.core.util.get_string',
                   side_effect=usb.core.USBError('test error')):
            self.assertEqual(usb.core._try_get_string(None, 1),
                             'Error Accessing String')

    def test_get_string_propagates_base_exceptions(self):
        for error in (KeyboardInterrupt, SystemExit, GeneratorExit):
            with self.subTest(error=error):
                with patch('usb.core.util.get_string', side_effect=error):
                    with self.assertRaises(error):
                        usb.core._try_get_string(None, 1)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        DescriptorExceptionTest)
