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

import sys
import socket
import subprocess
import json
import unittest
from common.utils import *


class TestAppsupport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("=== tests/appsupport/test_appsupport")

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


    def test_appsupport(self):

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

        cmd_base = f"sudo -u download {os.environ['SERVICE_ROOT']}/appsupport"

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
        self.dataset_ids.append(dataset_id_2)

        # --------------------------------------------------------------------------------

        print(f"Generating dataset share for test dataset {dataset_id_1} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_1}"
        result = os.system(cmd)
        self.assertEqual(result, 0)

        print(f"Generating dataset share for test dataset {dataset_id_2} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_2}"
        result = os.system(cmd)
        self.assertEqual(result, 0)

        # --------------------------------------------------------------------------------

        # authorize-temporary-dataset-share

        script = "authorize-temporary-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Attempt to authorize download of a complete dataset that does not exist")
        cmd = f"{cmd_base}/{script} no-such-dataset"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue("Error: Failed to authorize temporary dataset share: No dataset share exists for the specified dataset no-such-dataset" in result.stderr, result.stderr)

        print("Authorize download of the complete dataset, with text output")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        values = result.stdout.strip().split()
        self.assertEqual(len(values), 4, f"Expected 4 values, got {len(values)}: {values}")
        dataset_id, share_id, share_token, expires = values
        self.assertEqual(dataset_id, dataset_id_1)
        self.assertTrue(share_id)
        self.assertTrue(share_token)
        self.assertTrue(expires)
        self.assertNotIn(share_id, self.share_ids)
        self.share_ids.append(share_id)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")

        print("Authorize download of a complete dataset, with JSON output")
        cmd = f"{cmd_base}/{script} {dataset_id_1} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        download_url = details.get('download_url')
        share_id = details.get('share_id')
        share_token = details.get('share_token')
        expires = details.get('expires')
        self.assertIsNotNone(download_url)
        self.assertIsNotNone(share_id)
        self.assertIsNotNone(share_token)
        self.assertIsNotNone(expires)
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertIsNone(details.get('scope'))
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
        self.assertNotIn(share_id, self.share_ids)
        self.share_ids.append(share_id)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")
        #print(f"Downoad URL: {download_url}")

        print("Authorize download of a complete dataset, with explicit lifespan")
        scope = "content/testdata/License.txt"
        cmd = f"{cmd_base}/{script} {dataset_id_1} 999 --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        share_id = details.get('share_id')
        share_token = details.get('share_token')
        expires = details.get('expires')
        self.assertNotIn(share_id, self.share_ids)
        self.share_ids.append(share_id)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")

        print("Attempt to authorize download of a dataset file using the existing temporary dataset share without token")
        scope = "content/testdata/License.txt"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {share_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertTrue("Error: SHARE_ID requires SHARE_TOKEN" in result.stderr, result.stderr)

        print("Authorize download of a dataset file using the existing temporary dataset share")
        scope = "content/testdata/License.txt"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {share_id} {share_token} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")

        print("Authorize download of a dataset folder using the existing temporary dataset share")
        scope = "content/testdata/2017-08/baseline"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {share_id} {share_token} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")

        print("Authorize download of a dataset file using the existing temporary dataset share with explicit lifespan")
        scope = "content/testdata/License.txt"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {share_id} {share_token} 999 --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)
        #print(f"Share Id: {share_id} Token: {share_token} Expires: {expires}")

        # fetch-dataset

        script = "fetch-dataset"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Fetch metadata for test dataset from Metax")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('id'), dataset_id_1)

        # fetch-dataset-files

        script = "fetch-dataset-files"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Fetch files for test dataset from Metax")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertTrue(len(details) > 0)
        file_id = details[0]['storage_identifier']

        # fetch-file

        script = "fetch-file"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Fetch file metadata for test dataset from Metax")
        cmd = f"{cmd_base}/{script} {file_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertTrue(len(details) > 0)
        self.assertEqual(details['storage_identifier'], file_id)

        # fetch-published-datasets

        script = "fetch-published-datasets"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Fetch listing of all published datasets")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertTrue(len(details) > 0)

        # fix-temporary-dataset-share-permissions

        script = "fix-temporary-dataset-share-permissions"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Fix all temporary dataset share permissions")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # generate-dataset-share

        script = "generate-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Attempt to generate dataset share for a dataset that does not exist")
        cmd = f"{cmd_base}/{script} no-such-dataset"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue("Error: Failed to generate dataset share: The specified dataset does not exist" in result.stderr, result.stderr)

        print("Attempt to generate existing dataset share without forcing regeneration")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(f"Error: Failed to generate dataset share: Dataset share for dataset {dataset_id_1} already exists and generation not forced" in result.stderr, result.stderr)

        print("Force regenerate existing dataset share for dataset")
        cmd = f"{cmd_base}/{script} {dataset_id_1} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # generate-dataset-shares

        script = "generate-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate all dataset shares (skipping existing)")
        cmd = f"{cmd_base}/{script} {dataset_id_1} {dataset_id_2}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        print("Force regenerate all dataset shares")
        cmd = f"{cmd_base}/{script} {dataset_id_1} {dataset_id_2} -force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # generate-resource-sync

        script = "generate-resource-sync"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate ResourceSync for all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # generate-temporary-dataset-share

        script = "generate-temporary-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share for test dataset")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        share_id = details.get('share_id')
        share_token = details.get('share_token')
        expiration = details.get('expiration')
        share_root = details.get('temporary_share_root')
        self.assertIsNotNone(share_id)
        self.assertIsNotNone(share_token)
        self.assertIsNotNone(expiration)
        self.assertIsNotNone(share_root)
        self.assertNotIn(share_id, self.share_ids)
        self.share_ids.append(share_id)

        print("Generate new temporary dataset share for test dataset with explicit lifespan of 5 days")
        cmd = f"{cmd_base}/{script} {dataset_id_1} 5"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        share_id = details.get('share_id')
        share_token = details.get('share_token')
        expiration = details.get('expiration')
        share_root = details.get('temporary_share_root')
        self.assertIsNotNone(share_id)
        self.assertIsNotNone(share_token)
        self.assertIsNotNone(expiration)
        self.assertIsNotNone(share_root)
        self.assertNotIn(share_id, self.share_ids)
        self.share_ids.append(share_id)

        # generate-temporary-dataset-share-details

        script = "generate-temporary-dataset-share-details"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate temporary dataset share details for dataset temporary share")
        cmd = f"{cmd_base}/{script} {dataset_id_1} {share_id} {share_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('share_id'), share_id)
        self.assertEqual(details.get('share_token'), share_token)
        self.assertIsNone(details.get('scope'))
        self.assertIsNotNone(details.get('download_url'))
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
        self.assertIn(share_id, self.share_ids)

        # generate-temporary-dataset-share-id

        script = "generate-temporary-dataset-share-id"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share id")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn(result.stdout.strip(), self.share_ids)

        # generate-temporary-dataset-share-token

        script = "generate-temporary-dataset-share-token"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share token")
        cmd = f"{cmd_base}/{script} {share_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(len(result.stdout.strip()) > 0)

        print("Generate new temporary dataset share token with lifespan of 5 days")
        cmd = f"{cmd_base}/{script} {share_id} 5"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # list-dataset-files

        script = "list-dataset-files"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("List the relative pathnames of all files in dataset")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # list-published-datasets

        script = "list-published-datasets"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("List the identifiers of all published datasets")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(len(result.stdout.strip()) > 0)

        print("List the identifiers of all published datasets for project {self.ida_project}")
        cmd = f"{cmd_base}/{script} {self.ida_project}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # validate-ro-crate

        script = "validate-ro-crate"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Validate RO-Crate metadata for dataset share")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # validate-temporary-dataset-share-token

        script = "validate-temporary-dataset-share-token"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Attempt to validate temporary dataset share token for dataset temporary share with missing token")
        cmd = f"{cmd_base}/{script} {share_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Attempt to validate temporary dataset share token for dataset temporary share with invalid share")
        cmd = f"{cmd_base}/{script} nosuchshare {share_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Attempt to validate temporary dataset share token for dataset temporary share with invalid token")
        cmd = f"{cmd_base}/{script} {share_id} notavalidtoken"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Validate temporary dataset share token for dataset temporary share")
        cmd = f"{cmd_base}/{script} {share_id} {share_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # remount-all-temporary-dataset-shares

        script = "remount-all-temporary-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Remount all temporary dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # unmount-all-temporary-dataset-shares

        script = "unmount-all-temporary-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Unmount all temporary dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        print("Remount all temporary dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # flush-temporary-dataset-share

        script = "flush-temporary-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush temporary dataset share")
        cmd = f"{cmd_base}/{script} {share_id} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # flush-dataset-share

        script = "flush-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush dataset share")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # flush-all-temporary-dataset-shares

        script = "flush-all-temporary-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush all temporary dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # flush-all-dataset-shares

        script = "flush-all-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

        # flush-deprecated-dataset-shares

        script = "flush-deprecated-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        # TODO actual testing

        # flush-expired-temporary-dataset-shares

        script = "flush-expired-temporary-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        # TODO actual testing

        # --------------------------------------------------------------------------------
        # Generate dataset shares for all static test datasets

        datasets_root = f"{os.environ['SERVICE_ROOT']}/tests/datasets"
        cmd = f"cd {datasets_root}; ls"
        dataset_ids = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip().split()

        for dataset_id in dataset_ids:
            print(f"Generating dataset share for test dataset {dataset_id} ...")
            cmd = f"sudo -u download TEST_DATASET_ID={dataset_id} {os.environ['SERVICE_ROOT']}/appsupport/generate-dataset-share {dataset_id} --force"
            result = os.system(cmd)
            self.assertEqual(result, 0)

        # --------------------------------------------------------------------------------
        # If all tests passed, record success, in which case tearDown will be done

        self.success = True

        # --------------------------------------------------------------------------------
        # TODO: consider which tests may be missing...
