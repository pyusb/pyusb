"""Regression tests for device reset resource cleanup."""

import unittest
from unittest.mock import Mock, call, sentinel

import usb.core


class DeviceResetTest(unittest.TestCase):
    def setUp(self):
        self.device = Mock()
        self.ctx = self.device._ctx
        self.ctx.handle = sentinel.handle

    def assert_reset_cleanup(self):
        self.assertEqual(self.ctx.mock_calls, [
            call.managed_open(),
            call.dispose(self.device, False),
            call.backend.reset_device(sentinel.handle),
            call.dispose(self.device, True),
        ])

    def test_successful_reset_releases_resources(self):
        usb.core.Device.reset(self.device)
        self.assert_reset_cleanup()

    def test_failed_reset_releases_resources(self):
        error = usb.core.USBError('Reset failed', -5)
        self.ctx.backend.reset_device.side_effect = error

        with self.assertRaises(usb.core.USBError) as raised:
            usb.core.Device.reset(self.device)

        self.assertIs(raised.exception, error)
        self.assert_reset_cleanup()

    def test_failed_open_does_not_attempt_reset(self):
        error = usb.core.USBError('Open failed', -3)
        self.ctx.managed_open.side_effect = error

        with self.assertRaises(usb.core.USBError) as raised:
            usb.core.Device.reset(self.device)

        self.assertIs(raised.exception, error)
        self.assertEqual(self.ctx.mock_calls, [call.managed_open()])


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(DeviceResetTest)


if __name__ == '__main__':
    unittest.main()
