import errno
import unittest
from array import array
from ctypes import cast, c_void_p, memset, string_at
from unittest.mock import Mock, patch, sentinel

from usb.backend import libusb0
from usb.core import USBError, USBTimeoutError


class LibUSB0TransferTest(unittest.TestCase):
    def setUp(self):
        self.lib = Mock()
        self.lib.usb_strerror.return_value = b'USB error'
        library = patch.object(libusb0, '_lib', self.lib)
        library.start()
        self.addCleanup(library.stop)
        self.backend = libusb0._LibUSB()
        self.handle = sentinel.handle

    def transfers(self):
        for kind, native_kind in (('bulk', 'bulk'), ('intr', 'interrupt')):
            for direction in ('read', 'write'):
                yield kind, direction, getattr(
                    self.lib, 'usb_' + native_kind + '_' + direction), getattr(
                    self.backend, kind + '_' + direction)

    def test_success_and_byte_length(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                buff = array('H', [0x1200, 0x5678])
                address, count = buff.buffer_info()
                size = count * buff.itemsize
                ep = 0x81 if direction == 'read' else 0x01
                expected = buff.tobytes()

                def complete(handle, endpoint, data, length, timeout):
                    self.assertIs(handle, self.handle)
                    self.assertEqual((endpoint, length, timeout), (ep, size, 123))
                    self.assertEqual(cast(data, c_void_p).value, address)
                    if direction == 'read':
                        memset(data, 0x5a, length)
                    else:
                        self.assertEqual(string_at(data, length), expected)
                    return length

                native.side_effect = complete
                self.assertEqual(transfer(self.handle, ep, 2, buff, 123), size)
                if direction == 'read':
                    self.assertEqual(buff.tobytes(), b'\x5a' * size)

    def test_partial_and_zero_results(self):
        for kind, direction, native, transfer in self.transfers():
            for result in (2, 0):
                with self.subTest(kind=kind, direction=direction, result=result):
                    native.return_value = result
                    self.assertEqual(transfer(self.handle, 1, 0, array('B', [0]*4), 10), result)

    def test_timeout_raises(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                native.return_value = -errno.ETIMEDOUT
                with self.assertRaises(USBTimeoutError) as cm:
                    transfer(self.handle, 1, 0, array('B', [0]), 10)
                self.assertEqual(cm.exception.backend_error_code, -errno.ETIMEDOUT)

    def test_other_errors_raise(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                native.return_value = -errno.EPIPE
                with self.assertRaises(USBError) as cm:
                    transfer(self.handle, 1, 0, array('B', [0]*4), 10)
                self.assertEqual(cm.exception.backend_error_code, -errno.EPIPE)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(LibUSB0TransferTest)


if __name__ == '__main__':
    unittest.main()
