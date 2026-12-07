import unittest
from array import array
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

from usb.core import Device
from usb import util


class TransferDispatchTest(unittest.TestCase):
    def setUp(self):
        self.backend = Mock()
        self.intf = SimpleNamespace(bInterfaceNumber=2)
        self.ep = SimpleNamespace(bEndpointAddress=0x81, bmAttributes=0)
        self.ctx = SimpleNamespace(
            backend=self.backend, handle=sentinel.handle,
            setup_request=Mock(return_value=(self.intf, self.ep)))
        self.device = SimpleNamespace(
            _ctx=self.ctx, _Device__get_timeout=lambda timeout: timeout)
        self.buff = array('B', [1, 2, 3, 4])

    def test_dispatch(self):
        for direction in ('read', 'write'):
            for name, ep_type in (
                    ('bulk', util.ENDPOINT_TYPE_BULK),
                    ('intr', util.ENDPOINT_TYPE_INTR),
                    ('iso', util.ENDPOINT_TYPE_ISO)):
                with self.subTest(direction=direction, endpoint_type=name):
                    self.backend.reset_mock()
                    self.ctx.setup_request.reset_mock()
                    self.ep.bmAttributes = ep_type | 0x04
                    self.ep.bEndpointAddress = 0x81 if direction == 'read' else 1
                    fn = getattr(self.backend, name + '_' + direction)
                    fn.return_value = 4
                    self.assertEqual(getattr(Device, direction)(
                        self.device, self.ep.bEndpointAddress, self.buff, 100), 4)
                    fn.assert_called_once_with(sentinel.handle,
                        self.ep.bEndpointAddress, 2, self.buff, 100)
                    self.assertEqual(len(self.backend.mock_calls), 1)
                    self.ctx.setup_request.assert_called_once_with(
                        self.device, self.ep.bEndpointAddress)

    def test_control_endpoint_rejected(self):
        self.ep.bmAttributes = util.ENDPOINT_TYPE_CTRL
        for direction in ('read', 'write'):
            with self.subTest(direction=direction):
                with self.assertRaises(KeyError) as error:
                    getattr(Device, direction)(self.device, 0, self.buff, 100)
                self.assertEqual(error.exception.args, (util.ENDPOINT_TYPE_CTRL,))
        self.assertEqual(self.backend.mock_calls, [])

    def test_short_read(self):
        self.ep.bmAttributes = util.ENDPOINT_TYPE_BULK
        def receive(handle, ep, intf, buff, timeout):
            buff[:2] = array('B', [5, 6])
            return 2
        self.backend.bulk_read.side_effect = receive
        self.assertEqual(Device.read(self.device, 0x81, 4, 100), array('B', [5, 6]))


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TransferDispatchTest)
