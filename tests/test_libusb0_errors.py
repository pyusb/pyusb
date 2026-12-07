import errno
import os
import unittest
from ctypes import c_int
from unittest.mock import Mock, patch

from usb.backend import libusb0
from usb.core import USBError, USBTimeoutError


class Libusb0ErrorTest(unittest.TestCase):
    def test_no_error_uses_return_code(self):
        for message in (b'No error', b'NO ERROR', b'no error'):
            with self.subTest(message=message):
                library = Mock()
                library.usb_strerror.return_value = message
                with patch.object(libusb0, '_lib', library):
                    with self.assertRaises(USBError) as cm:
                        libusb0._check(-errno.EPIPE)
                self.assertEqual(cm.exception.strerror, os.strerror(errno.EPIPE))
                self.assertEqual(cm.exception.backend_error_code, -errno.EPIPE)

    def test_timeout_uses_return_code(self):
        library = Mock()
        library.usb_strerror.return_value = b'No error'
        with patch.object(libusb0, '_lib', library):
            with self.assertRaises(USBTimeoutError) as cm:
                libusb0._check(c_int(-errno.ETIMEDOUT))
        self.assertEqual(cm.exception.strerror, os.strerror(errno.ETIMEDOUT))
        self.assertEqual(cm.exception.errno, errno.ETIMEDOUT)
        self.assertEqual(cm.exception.backend_error_code, -errno.ETIMEDOUT)

    def test_native_error_message_preserved(self):
        library = Mock()
        library.usb_strerror.return_value = b'Native error'
        with patch.object(libusb0, '_lib', library):
            with self.assertRaises(USBError) as cm:
                libusb0._check(-errno.EIO)
        self.assertEqual(cm.exception.strerror, b'Native error')
        self.assertEqual(cm.exception.backend_error_code, -errno.EIO)

    def test_success_does_not_query_error(self):
        library = Mock()
        with patch.object(libusb0, '_lib', library):
            self.assertEqual(libusb0._check(0), 0)
            self.assertEqual(libusb0._check(c_int(5)), 5)
        library.usb_strerror.assert_not_called()


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(Libusb0ErrorTest)


if __name__ == '__main__':
    unittest.main()
