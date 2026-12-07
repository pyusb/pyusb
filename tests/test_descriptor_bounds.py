"""Regression tests for descriptor indices and control requests.

These tests do not require a USB device or a native USB library.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import usb.backend.libusb0 as libusb0
import usb.backend.libusb1 as libusb1
import usb.control
import usb.core
import usb.util


class _CheckedSequence:
    """Model native pointer indexing without accessing invalid memory."""

    def __init__(self, items):
        self.items = items

    def __getitem__(self, index):
        if not 0 <= index < len(self.items):
            raise AssertionError('Out-of-bounds pointer access: %r' % index)
        return self.items[index]


def _make_config(count):
    endpoints = _CheckedSequence([
        SimpleNamespace(bEndpointAddress=0x81 + i, extra=b'',
                        extra_length=0, extralen=0)
        for i in range(count)
    ])
    alternates = _CheckedSequence([
        SimpleNamespace(bAlternateSetting=i, bNumEndpoints=count,
                        endpoint=endpoints, extra=b'', extra_length=0,
                        extralen=0)
        for i in range(count)
    ])
    interfaces = _CheckedSequence([
        SimpleNamespace(num_altsetting=count, altsetting=alternates)
        for _ in range(count)
    ])
    return SimpleNamespace(bNumInterfaces=count, interface=interfaces,
                           extra=b'', extra_length=0, extralen=0)


def _make_libusb1():
    library = Mock()
    library.libusb_init.return_value = 0
    library.libusb_get_config_descriptor.return_value = 0
    return libusb1._LibUSB(library)


class DescriptorBoundsTest(unittest.TestCase):
    def test_libusb0_configuration_indices(self):
        backend = libusb0._LibUSB()
        for count in (0, 1, 2):
            configs = [_make_config(i) for i in range(count)]
            dev = SimpleNamespace(
                descriptor=SimpleNamespace(bNumConfigurations=count),
                config=_CheckedSequence(configs))
            for index in (-1, count, count + 1):
                with self.subTest(count=count, index=index):
                    with self.assertRaises(IndexError):
                        backend.get_configuration_descriptor(dev, index)
            for index in range(count):
                with self.subTest(count=count, index=index):
                    self.assertIs(
                        backend.get_configuration_descriptor(dev, index),
                        configs[index])

    def test_libusb1_configuration_indices(self):
        backend = _make_libusb1()
        dev = SimpleNamespace(devid=object())
        native_get = backend.lib.libusb_get_config_descriptor
        for index in (-256, -1, 256, 257):
            with self.subTest(index=index):
                with self.assertRaises(IndexError):
                    backend.get_configuration_descriptor(dev, index)
        native_get.assert_not_called()

        config = _make_config(1)
        with patch.object(libusb1, '_ConfigDescriptor', return_value=config):
            for index in (0, 1, 254):
                with self.subTest(index=index):
                    self.assertIs(
                        backend.get_configuration_descriptor(dev, index),
                        config)
                    self.assertEqual(native_get.call_args.args[:2],
                                     (dev.devid, index))

    def test_interface_and_alternate_indices(self):
        for backend in (libusb0._LibUSB(), _make_libusb1()):
            for count in (1, 2):
                config = _make_config(count)
                with patch.object(backend, 'get_configuration_descriptor',
                                  return_value=config):
                    for index in (-1, count, count + 1):
                        with self.subTest(backend=type(backend).__module__,
                                          count=count, index=index):
                            with self.assertRaises(IndexError):
                                backend.get_interface_descriptor(None, index, 0, 0)
                            with self.assertRaises(IndexError):
                                backend.get_interface_descriptor(None, 0, index, 0)
                    for index in range(count):
                        with self.subTest(backend=type(backend).__module__,
                                          count=count, index=index):
                            desc = backend.get_interface_descriptor(None, index, index, 0)
                            self.assertEqual(desc.bAlternateSetting, index)

    def test_endpoint_indices(self):
        for backend in (libusb0._LibUSB(), _make_libusb1()):
            for count in (0, 1, 2):
                endpoints = _CheckedSequence([
                    SimpleNamespace(bEndpointAddress=0x81 + i, extra=b'',
                                    extra_length=0, extralen=0)
                    for i in range(count)
                ])
                intf = SimpleNamespace(bNumEndpoints=count, endpoint=endpoints)
                with patch.object(backend, 'get_interface_descriptor',
                                  return_value=intf):
                    for index in (-1, count, count + 1):
                        with self.subTest(backend=type(backend).__module__,
                                          count=count, index=index):
                            with self.assertRaises(IndexError):
                                backend.get_endpoint_descriptor(None, index, 0, 0, 0)
                    for index in range(count):
                        with self.subTest(backend=type(backend).__module__,
                                          count=count, index=index):
                            desc = backend.get_endpoint_descriptor(None, index, 0, 0, 0)
                            self.assertEqual(desc.bEndpointAddress, 0x81 + index)


class ControlRequestRegressionTest(unittest.TestCase):
    def test_clear_endpoint_halt(self):
        dev = Mock()
        endpoint = usb.core.Endpoint.__new__(usb.core.Endpoint)
        endpoint.bEndpointAddress = 0x81
        for recipient in (endpoint, 0x81):
            with self.subTest(recipient=type(recipient)):
                dev.reset_mock()
                usb.control.clear_feature(dev, usb.control.ENDPOINT_HALT, recipient)
                dev.clear_halt.assert_called_once_with(recipient)
                dev.ctrl_transfer.assert_not_called()

    def test_clear_function_suspend(self):
        dev = Mock()
        intf = usb.core.Interface.__new__(usb.core.Interface)
        intf.bInterfaceNumber = 2
        usb.control.clear_feature(dev, usb.control.FUNCTION_SUSPEND, intf)
        dev.clear_halt.assert_not_called()
        dev.ctrl_transfer.assert_called_once_with(
            bmRequestType=usb.util.CTRL_RECIPIENT_INTERFACE,
            bRequest=0x01, wIndex=2, wValue=0)

    def test_clear_device_feature(self):
        dev = Mock()
        usb.control.clear_feature(dev, usb.control.FUNCTION_SUSPEND)
        dev.clear_halt.assert_not_called()
        dev.ctrl_transfer.assert_called_once_with(
            bmRequestType=usb.util.CTRL_RECIPIENT_DEVICE,
            bRequest=0x01, wIndex=0, wValue=0)

    def test_set_descriptor_default_and_explicit_index(self):
        dev = Mock()
        data = b'\x04\x03A\x00'
        for args, expected_index in (((), 0), ((0x0409,), 0x0409)):
            with self.subTest(index=expected_index):
                dev.reset_mock()
                usb.control.set_descriptor(
                    dev, data, usb.util.DESC_TYPE_STRING, 1, *args)
                dev.ctrl_transfer.assert_called_once_with(
                    bmRequestType=usb.util.CTRL_RECIPIENT_DEVICE,
                    bRequest=0x07, wValue=0x0301,
                    wIndex=expected_index, data_or_wLength=data)


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromModule(
        __import__(__name__))


if __name__ == '__main__':
    unittest.main()
