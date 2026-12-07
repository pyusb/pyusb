import unittest
from array import array
from ctypes import cast, POINTER, c_int, string_at
from types import SimpleNamespace
from unittest.mock import Mock, patch

from usb.core import USBError, USBTimeoutError
from usb.backend import libusb1


class LibUSB1TransferTest(unittest.TestCase):
    def setUp(self):
        self.lib = Mock()
        self.lib.libusb_init.return_value = 0
        self.backend = libusb1._LibUSB(self.lib)
        self.handle = SimpleNamespace(handle=object())
        self.addCleanup(self.backend.finalize)
        strerror = patch.object(libusb1, '_strerror', return_value='USB error')
        strerror.start()
        self.addCleanup(strerror.stop)

    def transfers(self):
        for kind in ('bulk', 'intr'):
            native = (self.lib.libusb_bulk_transfer if kind == 'bulk'
                      else self.lib.libusb_interrupt_transfer)
            for direction in ('read', 'write'):
                yield kind, direction, native, getattr(
                    self.backend, kind + '_' + direction)

    def test_success_and_byte_length(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                buff = array('H', [0x1234, 0x5678])
                size = len(buff) * buff.itemsize
                ep = 0x81 if direction == 'read' else 0x01
                expected = buff.tobytes()

                def complete(handle, endpoint, data, length, transferred, timeout):
                    self.assertIs(handle, self.handle.handle)
                    self.assertEqual((endpoint, length, timeout), (ep, size, 123))
                    if direction == 'read':
                        for i in range(length):
                            data[i] = 0x5a
                    else:
                        self.assertEqual(string_at(data, length), expected)
                    cast(transferred, POINTER(c_int))[0] = length
                    return 0

                native.side_effect = complete
                self.assertEqual(transfer(self.handle, ep, 2, buff, 123), size)
                if direction == 'read':
                    self.assertEqual(buff.tobytes(), b'\x5a' * size)

    def test_partial_timeout_returns_transferred_bytes(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                def partial(*args):
                    cast(args[4], POINTER(c_int))[0] = 2
                    return libusb1.LIBUSB_ERROR_TIMEOUT

                native.side_effect = partial
                self.assertEqual(transfer(self.handle, 1, 0, array('B', [0]*4), 10), 2)

    def test_timeout_without_data_raises(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                native.return_value = libusb1.LIBUSB_ERROR_TIMEOUT
                with self.assertRaises(USBTimeoutError):
                    transfer(self.handle, 1, 0, array('B', [0]), 10)

    def test_other_errors_raise_even_with_partial_data(self):
        for kind, direction, native, transfer in self.transfers():
            with self.subTest(kind=kind, direction=direction):
                def failure(*args):
                    cast(args[4], POINTER(c_int))[0] = 1
                    return libusb1.LIBUSB_ERROR_PIPE

                native.side_effect = failure
                with self.assertRaises(USBError) as cm:
                    transfer(self.handle, 1, 0, array('B', [0]*4), 10)
                self.assertEqual(cm.exception.backend_error_code,
                                 libusb1.LIBUSB_ERROR_PIPE)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(LibUSB1TransferTest)


if __name__ == '__main__':
    unittest.main()
