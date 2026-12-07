import unittest
from types import SimpleNamespace
from unittest.mock import patch

from usb import libloader


class LibraryLoaderTest(unittest.TestCase):
    def test_cygwin_missing_symbols(self):
        with patch.object(libloader.sys, 'platform', 'cygwin'), \
                patch.object(libloader, 'load_library', return_value=object()) as load:
            with self.assertLogs('usb.libloader', level='ERROR') as logs:
                with self.assertRaises(libloader.LibraryMissingSymbolsException) as cm:
                    libloader.load_locate_library([], 'cygusb.dll', 'USB',
                                                  check_symbols=('required',))
            self.assertEqual(cm.exception.args, ('cygusb.dll',))
            self.assertEqual(logs.output, [
                "ERROR:usb.libloader:'cygusb.dll', missing symbols: ['required']"
            ])
            load.assert_called_once_with('cygusb.dll', 'USB', None)

    def test_missing_symbols_log_message(self):
        with patch.object(libloader.sys, 'platform', 'linux'), \
                patch.object(libloader, 'locate_library', return_value='libusb.so'), \
                patch.object(libloader, 'load_library', return_value=object()):
            with self.assertLogs('usb.libloader', level='ERROR') as logs:
                with self.assertRaises(libloader.LibraryMissingSymbolsException) as cm:
                    libloader.load_locate_library(['usb'], None, 'USB',
                                                  check_symbols=('required',))
            self.assertEqual(cm.exception.args, ('libusb.so',))
            self.assertEqual(logs.output, [
                "ERROR:usb.libloader:'libusb.so', missing symbols: ['required']"
            ])

    def test_cygwin_success(self):
        library = SimpleNamespace(required=object())
        with patch.object(libloader.sys, 'platform', 'cygwin'), \
                patch.object(libloader, 'load_library', return_value=library) as load:
            result = libloader.load_locate_library([], 'cygusb.dll', 'USB',
                                                   check_symbols=('required',))
        self.assertIs(result, library)
        load.assert_called_once_with('cygusb.dll', 'USB', None)

    def test_cygwin_no_candidate(self):
        with patch.object(libloader.sys, 'platform', 'cygwin'), \
                patch.object(libloader, 'load_library') as load:
            with self.assertRaises(libloader.NoLibraryCandidatesException):
                libloader.load_locate_library([], None, 'USB')
        load.assert_not_called()


def get_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(LibraryLoaderTest)


if __name__ == '__main__':
    unittest.main()
