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
import socket
from pathlib import Path
from common.utils import *


class TestApi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("=== tests/api/test_api")

    def setUp(self):

        print("(initializing)")

        self.dataset_ids = []
        self.share_ids = []

        self.headers = { "Authorization": f"Bearer {os.environ['TRUSTED_SERVICE_TOKEN']}" }

        # keep track of success, for reference in tearDown
        self.success = False

        # timeout in seconds when waiting for actions to complete
        self.timeout = 120

        self.host = os.environ.get('DOWNLOAD_HOST', socket.getfqdn())

        self.metax_headers = { "Authorization": f"Token {os.environ['METAX_PASS']}" }

        self.ida_project = os.environ['IDA_TEST_PROJECT']
        self.ida_user = os.environ['IDA_TEST_USER']
        self.ida_user_auth = (self.ida_user, os.environ['IDA_TEST_PASS'])
        self.ida_admin = os.environ['IDA_ADMIN_USER']
        self.ida_admin_auth = (self.ida_admin, os.environ['IDA_ADMIN_PASS'])

        flush_ida(self)
        flush_metax(self)
        flush_download(self)
        upload_test_data(self)


    def tearDown(self):

        # Flush all test files, but only if all tests passed, else leave data as-is so
        # failed test result state can be inspected

        if self.success and os.environ.get("NO_FLUSH_AFTER_TESTS", "false") == "false":

            print("(cleaning)")
            flush_ida(self)
            flush_metax(self)
            flush_download(self)

        self.assertTrue(self.success)


    def test_api(self):

        """
        Overview:

        1. The test project and user account will be created and initialized as usual.

        2. Project A will have one folder frozen, and the tests will wait until all postprocessing
           has completed such that all metadata is recorded in Metax.

        3. A dataset will be created in Metax, with files included from the frozen folder.

        4. The download service will be tested based on the defined dataset, requesting generation of
           multiple packages, both for full and partial dataset, listings of pending and available
           package generation, retrieval of authorization tokens, and download of individual files.
        """

        print("Freezing folder")
        data = {"project": self.ida_project, "pathname": "/testdata"}
        response = requests.post(f"{os.environ['IDA_URL']}/apps/ida/api/freeze", json=data, auth=self.ida_user_auth, verify=False)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        action_data = response.json()
        self.assertEqual(action_data['action'], "freeze")
        self.assertEqual(action_data['project'], data['project'])
        self.assertEqual(action_data['pathname'], data['pathname'])

        wait_for_pending_actions(self)
        check_for_failed_actions(self)

        print("Retrieving frozen file details for all files associated with freeze action of folder")
        response = requests.get(f"{os.environ['IDA_URL']}/apps/ida/api/files/action/{action_data['pid']}", auth=self.ida_user_auth, verify=False)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        files = response.json()
        self.assertEqual(len(files), 10)

        print("Creating dataset containing all files in scope of frozen folder")
        dataset_data = DATASET_TEMPLATE_V3
        dataset_data['metadata_owner']['user'] = self.ida_user
        dataset_data['title'] = DATASET_TITLES[0]
        dataset_data['fileset'] = {
            "storage_service": "ida",
            "csc_project": self.ida_project,
            "directory_actions": [
                {
                    "action": "add",
                    "pathname": "/testdata/"
                }
            ]
        }
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_headers, json=dataset_data)
        self.assertEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        dataset = response.json()
        dataset_id_1 = dataset.get('id')
        self.assertIsNotNone(dataset_id_1)
        generate_dataset_share(self, dataset_id_1)
        self.dataset_ids.append(dataset_id_1)

        print("Creating dataset containing all files in scope of frozen baseline/ subfolder")
        dataset_data = DATASET_TEMPLATE_V3
        dataset_data['metadata_owner']['user'] = self.ida_user
        dataset_data['title'] = DATASET_TITLES[1]
        dataset_data['fileset'] = {
            "storage_service": "ida",
            "csc_project": self.ida_project,
            "directory_actions": [
                {
                    "action": "add",
                    "pathname": "/testdata/baseline/"
                }
            ]
        }
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_headers, json=dataset_data)
        self.assertEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        dataset = response.json()
        dataset_id_2 = dataset.get('id')
        self.assertIsNotNone(dataset_id_2)
        generate_dataset_share(self, dataset_id_2)
        self.dataset_ids.append(dataset_id_2)

        # --------------------------------------------------------------------------------

        print("Verify that status reports that IDA is online and that downloads are supported")
        response = requests.get(f"https://{self.host}/api/status")
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print("Authorize download of the complete dataset, triggering generation of a new temporary dataset share")
        data = { "dataset_id": dataset_id_1 }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        download_url = details.get('download_url')
        share_id = details.get('share_id')
        share_token = details.get('share_token')
        self.assertIsNotNone(download_url)
        self.assertIsNotNone(share_id)
        self.assertIsNotNone(share_token)
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertIsNone(details.get('scope'))
        self.assertIsNotNone(details.get('expires'))
        self.assertIsNotNone(details.get('curl'))
        self.assertIsNotNone(details.get('wget'))
        self.assertIsNotNone(details.get('rclone_ls'))
        self.assertIsNotNone(details.get('rclone_copy'))
        self.assertIsNotNone(details.get('rclone_mount'))
        self.assertIsNotNone(details.get('windows_mount_en'))
        self.assertIsNotNone(details.get('windows_mount_fi'))
        self.assertIsNotNone(details.get('windows_mount_sv'))
        self.assertIsNotNone(details.get('macos_mount_en'))
        self.assertIsNotNone(details.get('macos_mount_fi'))
        self.assertIsNotNone(details.get('macos_mount_sv'))
        self.assertIsNotNone(details.get('linux_mount_en'))
        self.assertIsNotNone(details.get('linux_mount_fi'))
        self.assertIsNotNone(details.get('linux_mount_sv'))
        self.share_ids.append(share_id)
        print(f"Share Id: {share_id} Token: {share_token}")
        print(f"Downoad URL: {download_url}")

        print("Download the complete dataset using the download URL")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded zip file
        # name = dataset_id_1 + ".zip"
        # size = ???

        print("Authorize download of a dataset file using the existing temporary dataset share")
        pathname = "/testdata/License.txt"
        self.assertIsNotNone(pathname)
        data = { "dataset_id": dataset_id_1, "scope": pathname, "share_id": share_id, "share_token": share_token, "testing": True }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), pathname)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)

        print("Download the dataset file using the download URL")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded file
        # name = License.txt
        # size = ???

        print("Authorize download of a dataset folder using the existing temporary dataset share")
        pathname = "/testdata/2017-08/baseline"
        data = { "dataset_id": dataset_id_1, "scope": pathname, "share_id": share_id, "share_token": share_token, "testing": True }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), pathname)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)

        print("Download the folder using the download URL")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded zip file
        # name = dataset_id_1 + ".zip"
        # size = ???


        # TODO:

        # Check operation of /available endpoint, both with existing and non-existing dataset shares

        # Authorize with invalid share token, resulting in new temporary dataset share being generated
        # self.share_ids.append(share_id)

        # Check basic operation of /test and /guidance endpoints

        # Check operation of /status when IDA is offline

        # --------------------------------------------------------------------------------
        # If all tests passed, record success, in which case tearDown will be done

        self.success = True

        # --------------------------------------------------------------------------------
        # TODO: consider which tests may be missing...
