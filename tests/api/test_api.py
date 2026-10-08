#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 3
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
import socket
import subprocess
import copy
import uuid
import json
import datetime
from common.utils import *
from common.templates import *


class TestApi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("=== tests/api/test_api")

    def setUp(self):

        print("(initializing)")

        self.assertNotEqual(os.environ.get('SIMULATE_DATASET_SHARE_FILE_LINKS'), "true")

        self.headers = { "Authorization": f"Bearer {os.environ['TRUSTED_SERVICE_TOKEN']}" }

        # keep track of success, for reference in tearDown
        self.success = False

        # timeout in seconds when waiting for actions to complete
        self.timeout = 120

        self.host = os.environ.get('DOWNLOAD_HOST', socket.getfqdn())

        self.metax_headers = { "Authorization": f"Token {os.environ['METAX_PASS_TESTING']}" }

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


    def files_are_sanitized(self, rocrate_pathname: str) -> bool:
        """Verifies that an RO-Crate JSON file has no 'File' type objects in @graph and that 
           the 'Dataset' object's 'hasPart' array equals [{'@id': '#restricted_dataset_files'}]"""

        with open(rocrate_pathname, "r", encoding="utf-8") as f:
            crate_data = json.load(f)

        graph = crate_data.get("@graph", [])

        no_files_in_graph = True
        dataset_has_part_ok = False

        for object in graph:
            if object.get("@id") == "ro-crate-metadata.json":
                continue
            elif object.get("@type") == "Dataset":
                has_part = object.get("hasPart")
                if len(has_part) == 1 and has_part[0].get("@id") == "#restricted_dataset_files":
                    dataset_has_part_ok = True
            elif object.get("@type") == "File":
                no_files_in_graph = False

        return no_files_in_graph and dataset_has_part_ok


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
        data = { "project": self.ida_project, "pathname": "/testdata" }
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
        self.assertEqual(len(files), 12)

        print("Creating open dataset containing all files in scope of frozen folder")
        dataset_data = copy.deepcopy(DATASET_TEMPLATE)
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

        print("Creating restricted dataset containing all files in scope of frozen baseline/ subfolder")
        dataset_data = copy.deepcopy(DATASET_TEMPLATE)
        dataset_data['metadata_owner']['user'] = self.ida_user
        dataset_data['title'] = DATASET_TITLES[1]
        dataset_data['access_rights'] = RESTRICTED_ACCESS_RIGHTS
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

        print("Creating external dataset containing remote resources")
        dataset_data = copy.deepcopy(DATASET_TEMPLATE)
        dataset_data["generate_pid_on_publish"] = "URN"
        dataset_data["data_catalog"] = "urn:nbn:fi:att:data-catalog-test"
        dataset_data["remote_resources"] = REMOTE_RESOURCES
        dataset_data['metadata_owner']['user'] = self.ida_user
        dataset_data['title'] = DATASET_TITLES[2]
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_headers, json=dataset_data)
        self.assertEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        dataset = response.json()
        dataset_id_3 = dataset.get('id')
        self.assertIsNotNone(dataset_id_3)

        # --------------------------------------------------------------------------------

        cmd_base = f"sudo -u download {os.environ['SERVICE_ROOT']}/appsupport"

        print(f"Generating dataset share for open test dataset {dataset_id_1} ...")
        response = requests.post(f"https://{self.host}/api/generate/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}-ro-crate-metadata.json"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}-ro-crate-metadata.json.sha256"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/ro-crate-preview.html"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/ro-crate-metadata.json"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/ro-crate-metadata.json.sha256"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/README.html"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/validate.sh"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/dataset"))

        print(f"Verifying dataset share for open test dataset {dataset_id_1} is read-only ...")
        self.assertTrue(verify_read_only(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"))

        print(f"Verifying files are not sanitized from detached RO-Crate for open test dataset {dataset_id_1} ...")
        self.assertFalse(self.files_are_sanitized(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}-ro-crate-metadata.json"))

        print(f"Verifying files are not sanitized from attached RO-Crate for open test dataset {dataset_id_1} ...")
        self.assertFalse(self.files_are_sanitized(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}/ro-crate-metadata.json"))

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"
        preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        validate_file = f"{dataset_share_root}/validate.sh"
        content_dir = f"{dataset_share_root}/dataset"

        print(f"Update (force regenerate) dataset share for open test dataset {dataset_id_1}")
        detached_metadata_timestamp_1 = os.path.getmtime(detached_metadata_file_checksum)
        attached_metadata_timestamp_1 = os.path.getmtime(attached_metadata_file_checksum)
        preview_timestamp_1 = os.path.getmtime(preview_file)
        validate_timestamp_1 = os.path.getmtime(validate_file)
        content_timestamp_1 = os.path.getmtime(content_dir)
        response = requests.post(f"https://{self.host}/api/update/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{dataset_share_root}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{preview_file}"))
        self.assertTrue(os.path.exists(f"{validate_file}"))
        self.assertTrue(os.path.exists(f"{content_dir}"))
        attached_metadata_timestamp_2 = os.path.getmtime(attached_metadata_file_checksum)
        detached_metadata_timestamp_2 = os.path.getmtime(detached_metadata_file_checksum)
        preview_timestamp_2 = os.path.getmtime(preview_file)
        validate_timestamp_2 = os.path.getmtime(validate_file)
        content_timestamp_2 = os.path.getmtime(content_dir)
        self.assertNotEqual(detached_metadata_timestamp_1, detached_metadata_timestamp_2)
        self.assertNotEqual(attached_metadata_timestamp_1, attached_metadata_timestamp_2)
        self.assertNotEqual(preview_timestamp_1, preview_timestamp_2)
        self.assertNotEqual(validate_timestamp_1, validate_timestamp_2)
        self.assertNotEqual(content_timestamp_1, content_timestamp_2)

        print(f"Update (force regenerate) metadata for dataset share for open test dataset {dataset_id_1}")
        detached_metadata_timestamp_1 = os.path.getmtime(detached_metadata_file_checksum)
        attached_metadata_timestamp_1 = os.path.getmtime(attached_metadata_file_checksum)
        preview_timestamp_1 = os.path.getmtime(preview_file)
        validate_timestamp_1 = os.path.getmtime(validate_file)
        content_timestamp_1 = os.path.getmtime(content_dir)
        response = requests.post(f"https://{self.host}/api/update/{dataset_id_1}?metadata=true", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{dataset_share_root}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{preview_file}"))
        self.assertTrue(os.path.exists(f"{validate_file}"))
        self.assertTrue(os.path.exists(f"{content_dir}"))
        attached_metadata_timestamp_2 = os.path.getmtime(attached_metadata_file_checksum)
        detached_metadata_timestamp_2 = os.path.getmtime(detached_metadata_file_checksum)
        preview_timestamp_2 = os.path.getmtime(preview_file)
        validate_timestamp_2 = os.path.getmtime(validate_file)
        content_timestamp_2 = os.path.getmtime(content_dir)
        self.assertNotEqual(detached_metadata_timestamp_1, detached_metadata_timestamp_2)
        self.assertNotEqual(attached_metadata_timestamp_1, attached_metadata_timestamp_2)
        self.assertNotEqual(preview_timestamp_1, preview_timestamp_2)
        self.assertEqual(validate_timestamp_1, validate_timestamp_2)
        self.assertEqual(content_timestamp_1, content_timestamp_2)

        print(f"Flush dataset share for open test dataset {dataset_id_1}")
        response = requests.post(f"https://{self.host}/api/flush/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"))

        print(f"Regenerating dataset share for open test dataset {dataset_id_1} ...")
        response = requests.post(f"https://{self.host}/api/generate/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"))

        print(f"Verifying dataset share for open test dataset {dataset_id_1} is read-only ...")
        self.assertTrue(verify_read_only(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"))

        print(f"Generating dataset share for restricted test dataset {dataset_id_2} ...")
        response = requests.post(f"https://{self.host}/api/generate/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}-ro-crate-metadata.json"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}-ro-crate-metadata.json.sha256"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/ro-crate-preview.html"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/ro-crate-metadata.json"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/ro-crate-metadata.json.sha256"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/README.html"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/validate.sh"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/dataset"))

        print(f"Verifying dataset share for restricted test dataset {dataset_id_2} is read-only ...")
        self.assertTrue(verify_read_only(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}"))

        print(f"Verifying files are sanitized from detached RO-Crate for restricted test dataset {dataset_id_2} ...")
        self.assertTrue(self.files_are_sanitized(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}-ro-crate-metadata.json"))

        print(f"Verifying files are not sanitized from attached RO-Crate for restricted test dataset {dataset_id_2} ...")
        self.assertFalse(self.files_are_sanitized(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_2}/ro-crate-metadata.json"))

        print(f"Generating dataset share for external test dataset {dataset_id_3} ...")
        response = requests.post(f"https://{self.host}/api/generate/{dataset_id_3}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}-ro-crate-metadata.json"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}-ro-crate-metadata.json.sha256"))
        self.assertTrue(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/ro-crate-preview.html"))
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/ro-crate-metadata.json"))
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/ro-crate-metadata.json.sha256"))
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/README.html"))
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/validate.sh"))
        self.assertFalse(os.path.exists(f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_3}/dataset"))

        # --------------------------------------------------------------------------------

        print(f"Generating Sitemap and ResourceSync manifests for all dataset shares ...")
        cmd = f"{cmd_base}/generate-manifests"
        result = os.system(cmd)
        self.assertEqual(result, 0)

        # --------------------------------------------------------------------------------

        print("Retrieve /robots.txt")
        response = requests.get(f"https://{self.host}/robots.txt", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("Disallow: /webdav/", content)

        print("Retrieve /sitemap.xml")
        response = requests.get(f"https://{self.host}/sitemap.xml", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("<urlset ", content)

        print("Retrieve /.well-known/security.txt")
        response = requests.get(f"https://{self.host}/.well-known/security.txt", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("Contact: mailto:security@csc.fi", content)

        print("Retrieve /.well-known/resourcesync")
        response = requests.get(f"https://{self.host}/.well-known/resourcesync", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("<rs:md capability=\"resourcelist\"/>", content)

        print("Retrieve /.well-known/resourcesync/resourcelist.xml")
        response = requests.get(f"https://{self.host}/.well-known/resourcesync/resourcelist.xml", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("<rs:md capability=\"resourcelist\" ", content)

        print("Retrieve /.well-known/resourcesync/changelist.xml")
        response = requests.get(f"https://{self.host}/.well-known/resourcesync/changelist.xml", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        content = response.content.decode(sys.stdout.encoding)
        self.assertIn("<rs:md capability=\"changelist\" ", content)

        print("Retrieve and verify service status")
        response = requests.get(f"https://{self.host}/api/status")
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        self.assertIsNotNone(details.get('service_started'))

        print("Check availability of a dataset that does not exist")
        response = requests.get(f"https://{self.host}/api/available/no-such-dataset", headers=self.headers)
        self.assertEqual(response.status_code, 404, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print(f"Check availability of open test dataset {dataset_id_1}")
        response = requests.get(f"https://{self.host}/api/available/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print(f"Check availability of restricted test dataset {dataset_id_2}")
        response = requests.get(f"https://{self.host}/api/available/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print(f"Retrieve and check dataset RO-Crate preview for open test dataset {dataset_id_1}")
        response = requests.get(f"https://{self.host}/api/preview/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        print(f"Retrieve and check dataset RO-Crate preview for restricted test dataset {dataset_id_2}")
        response = requests.get(f"https://{self.host}/api/preview/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        print(f"Retrieve and check the status of the dataset RO-Crate metadata for open test dataset {dataset_id_1}")
        response = requests.head(f"https://{self.host}/api/metadata/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        print(f"Retrieve and check the status of the dataset RO-Crate metadata for restricted test dataset {dataset_id_2}")
        response = requests.head(f"https://{self.host}/api/metadata/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        print(f"Retrieve and check dataset RO-Crate metadata for restricted test dataset {dataset_id_2}")
        response = requests.get(f"https://{self.host}/api/metadata/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        # TODO: verify RO-Crate metadata

        print(f"Retrieve and check dataset RO-Crate metadata for open test dataset {dataset_id_1}")
        response = requests.get(f"https://{self.host}/api/metadata/{dataset_id_1}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        # TODO: verify RO-Crate metadata

        print(f"Retrieve and check dataset RO-Crate metadata for restricted test dataset {dataset_id_2}")
        response = requests.get(f"https://{self.host}/api/metadata/{dataset_id_2}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        # TODO: verify RO-Crate metadata

        print("Authorize download of the complete dataset, triggering generation of a new temporary dataset share")
        data = { "dataset_id": dataset_id_1 }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        download_url = details.get('download_url')
        rclone_copy = details.get('rclone_copy')
        self.assertIsNotNone(access_id)
        self.assertIsNotNone(access_token)
        self.assertIsNotNone(download_url)
        self.assertIsNotNone(rclone_copy)
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertIsNone(details.get('scope'))
        self.assertIsNotNone(details.get('expires'))
        self.assertIsNotNone(details.get('curl'))
        self.assertIsNotNone(details.get('wget'))
        self.assertIsNotNone(details.get('rclone_ls'))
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
        #print(f"Access Id: {access_id} Token: {access_token}")

        print("Revoke a specific temporary dataset share access")
        response = requests.post(f"https://{self.host}/api/revoke/{access_id}", headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print("Re-authorize download of the complete dataset, triggering generation of a new temporary dataset share")
        data = { "dataset_id": dataset_id_1 }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        download_url = details.get('download_url')
        rclone_copy = details.get('rclone_copy')
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        self.assertIsNotNone(download_url)
        self.assertIsNotNone(rclone_copy)
        self.assertIsNotNone(access_id)
        self.assertIsNotNone(access_token)
        #print(f"Access Id: {access_id} Token: {access_token}")

        print("Attempt to validate invalid access token")
        data = { "access_id": access_id, "access_token": "notavalidtoken" }
        response = requests.post(f"https://{self.host}/api/validate", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 401, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print("Validate access token")
        data = { "access_id": access_id, "access_token": access_token }
        response = requests.post(f"https://{self.host}/api/validate", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print("Download the complete dataset using rclone copy command")
        unique_id = uuid.uuid4().hex[:8]
        temp_dir = f"/tmp/rclone_copy_{unique_id}"
        cmd = f"mkdir -p {temp_dir} && cd {temp_dir} && {rclone_copy}"
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
            # TODO: verify downloaded dataset content in /tmp
        except subprocess.CalledProcessError as e:
            print(f"Rclone copy command: {cmd}")
            print(f"Rclone copy command failed: {e.stderr}")
            raise
        finally:
            if os.path.exists(temp_dir):
                subprocess.run(f"rm -rf {temp_dir}", shell=True)

        print("Verify WebDAV session sentinel file was created")
        today_str = datetime.date.today().strftime('%Y-%m-%d')
        webdav_sessions_dir = f"{os.environ['DOWNLOAD_CACHE_DIR']}/temporary-share-access-webdav/{access_id}/.webdav_sessions"
        self.assertTrue(os.path.exists(webdav_sessions_dir), f"WebDAV session directory {webdav_sessions_dir} does not exist")
        sentinel_file = f"{webdav_sessions_dir}/{today_str}"
        self.assertTrue(os.path.exists(sentinel_file), f"WebDAV session sentinel file {sentinel_file} does not exist")

        print("Download the complete dataset using the download URL")
        #print(f"Download URL: {download_url}")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded zip file
        # name = dataset_id_1 + ".zip"
        # size = ???

        print("Authorize download of a dataset file using the existing temporary dataset share")
        scope = "testdata/test01.dat"
        data = { "dataset_id": dataset_id_1, "scope": scope, "access_id": access_id, "access_token": access_token }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
        download_url = details.get('download_url')
        #print(f"Download URL: {download_url}")

        print("Download the dataset file using the download URL")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded file
        # name = test01.dat
        # size = ???

        print("Authorize download of a dataset folder using the existing temporary dataset share")
        scope = "testdata/baseline"
        data = { "dataset_id": dataset_id_1, "scope": scope, "access_id": access_id, "access_token": access_token }
        response = requests.post(f"https://{self.host}/api/authorize", json=data, headers=self.headers)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        details = response.json()
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
        download_url = details.get('download_url')
        #print(f"Download URL: {download_url}")

        print("Download the folder using the download URL")
        response = requests.get(download_url)
        self.assertEqual(response.status_code, 200)
        # TODO: verify name and size of downloaded zip file
        # name = dataset_id_1 + ".zip"
        # size = ???

        # TODO: Authorize with invalid share token

        # --------------------------------------------------------------------------------

        print("Retrieve and verify the test form page")
        response = requests.get(f"https://{self.host}/api/test")
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        print("Submit test form and verify results")
        data = { "dataset_id": dataset_id_1, "access_id": access_id, "access_token": access_token }
        response = requests.post(f"https://{self.host}/api/test", data=data)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response
        # TODO: test all permutations of POST /api/test requests and verify correct response

        print("Retrieve and verify the full guidance details")
        guidance_url = "".join([
            f"/api/guidance?dataset_id={dataset_id_1}",
            f"&scope={scope}",
            f"&access_id={access_id}",
            f"&access_token={access_token}",
            f"&show_all=true"
        ])
        response = requests.get(f"https://{self.host}{guidance_url}")
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        # TODO: spot check particular content is contained in response

        # --------------------------------------------------------------------------------
        # If all tests passed, record success, in which case tearDown will be done

        self.success = True

        # --------------------------------------------------------------------------------
        # TODO: consider which tests may be missing...
