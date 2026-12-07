import unittest
from array import array
from ctypes import cast, POINTER
from unittest.mock import Mock, patch

from usb.backend import openusb


class OpenUSBControlTest(unittest.TestCase):
    def setUp(self):
        self.backend = openusb._OpenUSB()
        self.requests = []
        library = Mock()
        library.openusb_ctrl_xfer.side_effect = self.capture_request
        patcher = patch.object(openusb, '_lib', library)
        patcher.start()
        self.addCleanup(patcher.stop)

    def capture_request(self, handle, interface, endpoint, request_ptr):
        request = cast(request_ptr, POINTER(openusb._openusb_ctrl_request)).contents
        self.requests.append((handle, interface, endpoint,
                              request.setup.bmRequestType,
                              request.setup.bRequest, request.setup.wValue,
                              request.setup.wIndex, request.length,
                              request.timeout))
        if request.setup.bmRequestType & 0x80 and request.length:
            request.payload[0] = 0x7f
        request.result.transferred_bytes = request.length
        return 0

    def test_control_out_setup_fields(self):
        data = array('B', [1, 2])
        ret = self.backend.ctrl_transfer(1, 0x40, 0x22, 0x1234,
                                         0xabcd, data, 250)
        self.assertEqual(ret, 2)
        self.assertEqual(self.requests, [(1, 0, 0, 0x40, 0x22,
                                          0x1234, 0xabcd, 2, 250)])

    def test_control_in_setup_fields(self):
        data = array('B', [0])
        ret = self.backend.ctrl_transfer(1, 0xc1, 0x33, 0x4321,
                                         0x5678, data, 500)
        self.assertEqual(ret, 1)
        self.assertEqual(data[0], 0x7f)
        self.assertEqual(self.requests, [(1, 0, 0, 0xc1, 0x33,
                                          0x4321, 0x5678, 1, 500)])

    def test_clear_halt_request(self):
        for endpoint in (0x01, 0x82):
            with self.subTest(endpoint=endpoint):
                self.backend.clear_halt(1, endpoint)
                self.assertEqual(self.requests[-1],
                                 (1, 0, 0, 0x02, 0x01, 0,
                                  endpoint, 0, 1000))


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(OpenUSBControlTest)


if __name__ == '__main__':
    unittest.main()
