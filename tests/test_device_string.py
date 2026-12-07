"""Hardware-independent regression tests for device string formatting."""

import unittest
from unittest.mock import MagicMock

import usb.core


class DeviceStringTest(unittest.TestCase):
    def setUp(self):
        self.device = MagicMock(spec=usb.core.Device)
        self.device._get_full_descriptor_str.return_value = 'device'
        self.configuration = MagicMock(spec=usb.core.Configuration)
        self.configuration.__str__.return_value = 'configuration'

    def test_normal_configuration_iteration(self):
        self.device.__iter__.return_value = iter([self.configuration])
        self.assertEqual(usb.core.Device.__str__(self.device),
                         'device\nconfiguration')
        self.device.get_active_configuration.assert_not_called()

    def test_active_configuration_fallback(self):
        self.device.__iter__.side_effect = usb.core.USBError('Cannot enumerate')
        self.device.get_active_configuration.return_value = self.configuration
        self.assertEqual(usb.core.Device.__str__(self.device),
                         'device\nconfiguration')
        self.device.get_active_configuration.assert_called_once_with()

    def test_active_configuration_unavailable(self):
        self.device.__iter__.side_effect = usb.core.USBError('Cannot enumerate')
        self.device.get_active_configuration.side_effect = usb.core.USBError(
            'No active configuration')
        self.assertEqual(usb.core.Device.__str__(self.device),
                         'device USBError Accessing Configurations')

    def test_active_configuration_formatting_fails(self):
        self.device.__iter__.side_effect = usb.core.USBError('Cannot enumerate')
        self.device.get_active_configuration.return_value = self.configuration
        self.configuration.__str__.side_effect = usb.core.USBError('Cannot read')
        self.assertEqual(usb.core.Device.__str__(self.device),
                         'device USBError Accessing Configurations')


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(DeviceStringTest)


if __name__ == '__main__':
    unittest.main()
