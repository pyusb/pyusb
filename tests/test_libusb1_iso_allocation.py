import errno
import unittest
from array import array
from ctypes import POINTER, pointer
from types import SimpleNamespace
from unittest.mock import Mock, patch

from usb.backend import libusb1
from usb.core import USBError


class IsoTransferAllocationTest(unittest.TestCase):
    def setUp(self):
        self.lib = Mock()
        self.lib.libusb_get_max_iso_packet_size.return_value = 4
        self.lib.libusb_strerror.return_value = b'Insufficient memory'
        self.dev = SimpleNamespace(devid=object(), handle=None)
        self.buff = array('B', [0] * 8)
        mock_lib = patch.object(libusb1, '_lib', self.lib)
        mock_lib.start()
        self.addCleanup(mock_lib.stop)
        # Keep the partially initialized object available for explicit cleanup.
        self.handler = libusb1._IsoTransferHandler.__new__(libusb1._IsoTransferHandler)
        self.addCleanup(self.handler.finalize)

    def initialize(self):
        self.handler.__init__(self.dev, 0x81, self.buff, 1000)

    def test_null_allocation_raises_usb_error(self):
        self.lib.libusb_alloc_transfer.return_value = POINTER(libusb1._libusb_transfer)()
        with self.assertRaises(USBError) as cm:
            self.initialize()
        self.assertEqual(cm.exception.backend_error_code, libusb1.LIBUSB_ERROR_NO_MEM)
        self.assertEqual(cm.exception.errno, errno.ENOMEM)
        self.lib.libusb_alloc_transfer.assert_called_once_with(2)
        self.lib.libusb_fill_iso_transfer.assert_not_called()
        self.lib.libusb_set_iso_packet_lengths.assert_not_called()
        self.handler.finalize()
        self.lib.libusb_free_transfer.assert_not_called()

    def test_successful_allocation_is_initialized_and_freed_once(self):
        transfer = pointer(libusb1._libusb_transfer())
        self.lib.libusb_alloc_transfer.return_value = transfer
        self.initialize()
        self.assertIs(self.handler.transfer, transfer)
        self.lib.libusb_alloc_transfer.assert_called_once_with(2)
        self.lib.libusb_fill_iso_transfer.assert_called_once()
        self.assertIs(self.lib.libusb_fill_iso_transfer.call_args[0][0], transfer)
        self.lib.libusb_set_iso_packet_lengths.assert_called_once_with(transfer, 4)
        self.handler.finalize()
        self.handler.finalize()
        self.lib.libusb_free_transfer.assert_called_once_with(transfer)

    def test_initialization_failure_frees_successful_allocation(self):
        transfer = pointer(libusb1._libusb_transfer())
        self.lib.libusb_alloc_transfer.return_value = transfer
        self.lib.libusb_fill_iso_transfer.side_effect = RuntimeError('fill failed')
        with self.assertRaisesRegex(RuntimeError, 'fill failed'):
            self.initialize()
        self.handler.finalize()
        self.lib.libusb_free_transfer.assert_called_once_with(transfer)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(IsoTransferAllocationTest)


if __name__ == '__main__':
    unittest.main()
