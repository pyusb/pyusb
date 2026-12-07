"""Regression tests for non-byte array buffers, without USB hardware."""

from array import array
from ctypes import memset
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import usb.core
import usb.backend.libusb1 as libusb1
import usb.backend.openusb as openusb
from usb._interop import as_array


class ArrayBufferTest(unittest.TestCase):
    def test_as_array_preserves_array(self):
        for data in (array('B', [0xff]), array('b', [-1]),
                     array('H', [0x1234, 0xabcd])):
            with self.subTest(typecode=data.typecode):
                self.assertIs(as_array(data), data)

    def test_control_read_updates_original_array(self):
        device = usb.core.Device.__new__(usb.core.Device)
        device._ctx = Mock()
        self.addCleanup(device.finalize)

        for typecode in ('B', 'b', 'H'):
            with self.subTest(typecode=typecode):
                data = array(typecode, [0, 0])
                size = len(data) * data.itemsize

                def transfer(handle, request_type, request, value, index,
                             buff, timeout):
                    self.assertIs(buff, data)
                    memset(buff.buffer_info()[0], 0x7f, size)
                    return size

                device._ctx.backend.ctrl_transfer.side_effect = transfer
                self.assertEqual(device.ctrl_transfer(0x80, 0,
                    data_or_wLength=data, timeout=100), size)
                self.assertEqual(data.tobytes(), b'\x7f' * size)

    def test_write_preserves_raw_array(self):
        device = usb.core.Device.__new__(usb.core.Device)
        device._ctx = Mock()
        self.addCleanup(device.finalize)
        device._ctx.setup_request.return_value = (
            SimpleNamespace(bInterfaceNumber=0),
            SimpleNamespace(bEndpointAddress=1, bmAttributes=2))
        data = array('H', [0x1234, 0xabcd])
        size = len(data) * data.itemsize
        device._ctx.backend.bulk_write.return_value = size

        self.assertEqual(device.write(1, data, timeout=100), size)
        buff = device._ctx.backend.bulk_write.call_args[0][3]
        self.assertIs(buff, data)
        self.assertEqual(buff.tobytes(), data.tobytes())

    def test_libusb1_iso_length_in_bytes(self):
        lib = Mock()
        lib.libusb_get_max_iso_packet_size.return_value = 4
        handle = SimpleNamespace(devid=1, handle=2)
        data = array('H', [0, 0, 0, 0])
        size = len(data) * data.itemsize
        with patch.object(libusb1, '_lib', lib):
            handler = libusb1._IsoTransferHandler(handle, 0x81, data, 100)
            try:
                lib.libusb_alloc_transfer.assert_called_once_with((size + 3) // 4)
                args = lib.libusb_fill_iso_transfer.call_args[0]
                self.assertEqual(args[4], size)
                self.assertEqual(args[5], (size + 3) // 4)
            finally:
                handler.finalize()

    def test_openusb_length_in_bytes(self):
        lib = Mock()
        backend = openusb._OpenUSB()
        data = array('H', [0x1234, 0xabcd])
        size = len(data) * data.itemsize

        def transfer(handle, intf, ep, request_ptr):
            request = request_ptr._obj
            self.assertEqual(request.length, size)
            request.result.transferred_bytes = request.length
            return 0

        lib.openusb_bulk_xfer.side_effect = transfer
        lib.openusb_intr_xfer.side_effect = transfer
        with patch.object(openusb, '_lib', lib):
            for method in (backend.bulk_write, backend.bulk_read,
                           backend.intr_write, backend.intr_read):
                with self.subTest(method=method.__name__):
                    self.assertEqual(method(1, 1, 0, data, 100), size)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(ArrayBufferTest)
