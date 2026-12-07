"""Regression tests for control request recipient handling."""

import unittest
from unittest.mock import Mock

import usb.core
import usb.util


class ControlRecipientTest(unittest.TestCase):
    def setUp(self):
        self.device = usb.core.Device.__new__(usb.core.Device)
        self.device._ctx = Mock()
        self.addCleanup(self.device.finalize)
        self.device._ctx.backend.ctrl_transfer.return_value = 0

    def test_only_interface_recipient_is_claimed(self):
        for direction in (usb.util.CTRL_OUT, usb.util.CTRL_IN):
            for request_type in (usb.util.CTRL_TYPE_STANDARD,
                                 usb.util.CTRL_TYPE_CLASS,
                                 usb.util.CTRL_TYPE_VENDOR):
                for recipient in range(32):
                    with self.subTest(direction=direction,
                                      request_type=request_type,
                                      recipient=recipient):
                        ctx = self.device._ctx
                        ctx.reset_mock()
                        bmRequestType = direction | request_type | recipient
                        self.device.ctrl_transfer(bmRequestType, 0,
                                                  wIndex=0x1203, timeout=1000)
                        if (recipient == usb.util.CTRL_RECIPIENT_INTERFACE
                                and request_type != usb.util.CTRL_TYPE_VENDOR):
                            ctx.managed_claim_interface.assert_called_once_with(
                                self.device, 3)
                        else:
                            ctx.managed_claim_interface.assert_not_called()
                        ctx.backend.ctrl_transfer.assert_called_once()


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(ControlRecipientTest)


if __name__ == '__main__':
    unittest.main()
