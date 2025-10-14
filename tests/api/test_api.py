#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 2
#
# Copyright (C) 2025 CSC - IT Center for Science Ltd.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
# License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
#
# @author CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license GNU Affero General Public License, version 3
# @link https://www.csc.fi/
#--------------------------------------------------------------------------------

import unittest
import sys
import shutil

from pathlib import Path

class TestApi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("=== tests/api/test_api")

    def setUp(self):

        print("(initializing)")

        self.fail("NOT IMPLEMENTED YET")


    def tearDown(self):

        # Flush all test files, but only if all tests passed, else leave data as-is so
        # failed test result state can be inspected

        if self.success and self.config.get("NO_FLUSH_AFTER_TESTS", "false") == "false":

            print("(cleaning)")
            self.assertTrue(flush_test_data(self.ice_host, self.test_storage_client_token))

        self.assertTrue(self.success)


    def test_api(self):

        self.success = False


