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

import sys
import socket
import subprocess
import copy
import shutil
import uuid
import json
import unittest
from common.utils import *
from common.templates import *
from download.core import validate_rocrate


class TestAppsupport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("=== tests/appsupport/test_appsupport")

    def setUp(self):

        print("(initializing)")

        self.assertNotEqual(os.environ.get('SIMULATE_DATASET_SHARE_FILE_LINKS'), "true")

        self.access_ids = []

        self.headers = { "Authorization": f"Bearer {os.environ['TRUSTED_SERVICE_TOKEN']}" }

        # keep track of success, for reference in tearDown
        self.success = False

        # timeout in seconds when waiting for actions to complete
        self.timeout = 120

        self.host = os.environ.get('DOWNLOAD_HOST', socket.getfqdn())

        self.metax_headers = { "Authorization": f"Token {os.environ['METAX_PASS']}" }
        self.metax_test_headers = { "Authorization": f"Token {os.environ['METAX_PASS_TESTING']}" }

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

        cmd_base = f"sudo -E -u download {os.environ['SERVICE_ROOT']}/appsupport"
        python_cmd_base = f"sudo -E -u download python3"
        bash_cmd_base = f"sudo -E -u download bash"
        pwsh_cmd_base = f"sudo -E -u download pwsh -NoProfile -File"

        env_copy = os.environ.copy()
        env_copy["TESTING"] = "true"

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
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_test_headers, json=dataset_data)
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
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_test_headers, json=dataset_data)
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
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_test_headers, json=dataset_data)
        self.assertEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        dataset = response.json()
        dataset_id_3 = dataset.get('id')
        self.assertIsNotNone(dataset_id_3)

        print("Creating cumulative dataset containing all files in scope of frozen baseline/ subfolder")
        dataset_data = copy.deepcopy(DATASET_TEMPLATE)
        dataset_data['metadata_owner']['user'] = self.ida_user
        dataset_data['title'] = DATASET_TITLES[3]
        dataset_data['cumulative_state'] = 1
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
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_test_headers, json=dataset_data)
        self.assertEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")
        dataset = response.json()
        dataset_id_4 = dataset.get('id')
        self.assertIsNotNone(dataset_id_4)

        print("Attempt to create dataset using read-only credentials")
        response = requests.post(f"{os.environ['METAX_URL']}/datasets", headers=self.metax_headers, json=dataset_data)
        self.assertNotEqual(response.status_code, 201, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        # --------------------------------------------------------------------------------

        print(f"Generating dataset share for open test dataset {dataset_id_1} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_1} >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Generating dataset share for restricted test dataset {dataset_id_2} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_2} >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Generating dataset share for external test dataset {dataset_id_3} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_3} >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Generating dataset share for cumulative test dataset {dataset_id_4} ...")
        cmd = f"{cmd_base}/generate-dataset-share {dataset_id_4} >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # --------------------------------------------------------------------------------

        # flatten-ro-crate.py

        script = "flatten-ro-crate.py"

        print(f"Creating flattened version of dataset share for open test dataset {dataset_id_1} with {script} ...")

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        unique_id = uuid.uuid4().hex[:8]
        temp_dir = f"/tmp/flatten-ro-crate_{unique_id}"
        cmd = f"sudo -E -u download mkdir -p {temp_dir}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        temp_root = f"{temp_dir}/{dataset_id_1}"
        cmd = f"sudo -E -u download cp -rL \"{dataset_share_root}\" \"{temp_root}\""
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        cmd = f"sudo -E -u download chmod -R u+w \"{temp_root}\""
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        cmd = f"cd \"{temp_root}\"; {python_cmd_base} utilities/{script} -y >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        self.assertFalse(os.path.exists(os.path.join(temp_root, "dataset")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "README.html")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "ro-crate-metadata.json.sha256")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "utilities/validate.py")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "utilities/validate.sh")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "utilities/validate.ps1")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "utilities/flatten-ro-crate.py")))
        self.assertFalse(os.path.exists(os.path.join(temp_root, "utilities")))
        self.assertTrue(os.path.exists(os.path.join(temp_root, "ro-crate-metadata.json")))
        self.assertTrue(os.path.exists(os.path.join(temp_root, "ro-crate-preview.html")))

        with open(os.path.join(temp_root, "ro-crate-metadata.json"), "r", encoding="utf-8") as f:
            metadata_content = f.read()
        self.assertNotIn('"@id": "ro-crate-preview.html"', metadata_content)
        self.assertNotIn('"@id": "dataset/"', metadata_content)
        self.assertNotIn('"@id": "README.html"', metadata_content)
        self.assertNotIn('"@id": "ro-crate-metadata.json.sha256"', metadata_content)
        self.assertNotIn('"@id": "utilities/validate.py"', metadata_content)
        self.assertNotIn('"@id": "utilities/validate.sh"', metadata_content)
        self.assertNotIn('"@id": "utilities/validate.ps1"', metadata_content)
        self.assertNotIn('"@id": "utilities/flatten-ro-crate.py"', metadata_content)
        self.assertNotIn('"https://download.fairdata.fi/profiles/', metadata_content)

        with open(os.path.join(temp_root, "ro-crate-preview.html"), "r", encoding="utf-8") as f:
            html_content = f.read()
        self.assertNotIn('id="dataset_package_documentation"', html_content)

        print(f"Full flattened attached dataset RO-Crate validation for open test dataset {dataset_id_1} ...")
        try:
            result = validate_rocrate(f"{temp_root}/ro-crate-metadata.json", detached=False, full=True)
            if result and result.has_issues():
                print("RO-Crate is invalid:", file=sys.stderr)
                for issue in result.get_issues():
                    print(
                        f"Detected detached RO-Crate {issue.severity.name} issue with check \"{issue.check.identifier}\": {issue.message}",
                        file=sys.stderr
                    )
                self.fail("RO-Crate validation of flattened share failed")
        except Exception as e:
            self.fail(e)

        cmd = f"sudo -E -u download rm -fr \"{temp_dir}\""
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # validate-ro-crate (full validation mode)

        script = "validate-ro-crate"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Full detached dataset RO-Crate validation for open test dataset {dataset_id_1} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_1} --detached --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Full detached dataset RO-Crate validation for restricted test dataset {dataset_id_2} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_2} --detached --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Full detached dataset RO-Crate validation for external test dataset {dataset_id_3} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_3} --detached --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Full detached dataset RO-Crate validation for cumulative test dataset {dataset_id_4} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_4} --detached --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Full attached dataset RO-Crate validation for open test dataset {dataset_id_1} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_1} --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Full attached dataset RO-Crate validation for restricted test dataset {dataset_id_2} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_2} --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Attempt full attached dataset RO-Crate validation for external test dataset {dataset_id_3} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_3} --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)

        print(f"Full attached dataset RO-Crate validation for cumulative test dataset {dataset_id_4} ...")
        cmd = f"{cmd_base}/validate-ro-crate {dataset_id_4} --full >/dev/null"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # --------------------------------------------------------------------------------

        # validate-dataset-share (and automatic disabling of invalid shares)

        script = "validate-dataset-share" # Uses validate.py

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Validate dataset share {dataset_id_1} with validate.py")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Validate dataset share {dataset_id_1} with validate.sh")
        cmd = f"cd {dataset_share_root}; FORCE_VALIDATION=true {bash_cmd_base} utilities/validate.sh"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue("The RO-Crate is VALID according to the manifest details" in result.stdout, result.stderr)

        print(f"Validate dataset share {dataset_id_1} with validate.ps1")
        cmd = f"cd {dataset_share_root}; FORCE_VALIDATION=true {pwsh_cmd_base} utilities/validate.ps1"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue("The RO-Crate is VALID according to the manifest details" in result.stdout, result.stderr)

        print(f"Validate dataset share {dataset_id_1} with validate.py in quick check mode")
        cmd = f"{cmd_base}/{script} {dataset_id_1} --quick-check"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        print(f"Validate dataset share {dataset_id_1} with validate.sh in quick check mode")
        cmd = f"cd {dataset_share_root}; QUICK_CHECK=true FORCE_VALIDATION=true {bash_cmd_base} utilities/validate.sh"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue("The RO-Crate is VALID according to the manifest details" in result.stdout, result.stderr)

        print(f"Validate dataset share {dataset_id_1} with validate.ps1 in quick check mode")
        cmd = f"cd {dataset_share_root}; QUICK_CHECK=true FORCE_VALIDATION=true {pwsh_cmd_base} utilities/validate.ps1"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue("The RO-Crate is VALID according to the manifest details" in result.stdout, result.stderr)

        print("Invalidating dataset share for test dataset")
        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"
        content_dir = f"{dataset_share_root}/dataset"
        content_file = f"{content_dir}/testdata/test01.dat"
        os.rename(content_file, f"{content_file}_INVALID")
        os.remove(f"{content_dir}/testdata/test03.dat")
        shutil.copy2(f"{content_dir}/testdata/test02.dat", f"{content_dir}/testdata/test03.dat")
        os.mknod(f"{content_file}_EXTRA")

        print("Validate invalid dataset share with validate.py and verify that it is automatically disabled")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("Validating detached dataset RO-Create metadata ..." in result.stdout)
        self.assertTrue(f"Validation failed: /mnt/download-cache/dataset-shares/{dataset_id_1}_ERRORS" in result.stderr)
        with open(f"/mnt/download-cache/dataset-shares/{dataset_id_1}_ERRORS", "r") as f:
            errors = f.read()
            self.assertTrue("Validating the manifest ..." in errors, errors)
            self.assertTrue("INVALID: dataset/testdata/test03.dat" in errors, errors)
            self.assertTrue("Expected checksum:" in errors, errors)
            self.assertTrue("Actual checksum:" in errors, errors)
            self.assertTrue("MISSING: dataset/testdata/test01.dat" in errors, errors)
            self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in errors, errors)
            self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in errors, errors)
            self.assertTrue("Total files validated:  17" in errors, errors)
            self.assertTrue("Total invalid files:    1" in errors, errors)
            self.assertTrue("Total missing files:    1" in errors, errors)
            self.assertTrue("Total unexpected files: 2" in errors, errors)
            self.assertTrue("WARNING: The RO-Crate is INVALID" in errors, errors)
            self.assertTrue("WARNING: The RO-Crate is INVALID according to the manifest details" in errors, errors)
            self.assertTrue("Errors detected: 4" in errors, errors)
        self.assertTrue(os.path.exists(f"{content_file}_INVALID"))
        self.assertTrue(os.path.exists(f"{content_file}_EXTRA"))
        self.assertTrue(os.path.exists(f"{dataset_share_root}_ERRORS"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}_DISABLED"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertFalse(os.path.exists(f"{attached_metadata_file_checksum}_DISABLED"))

        print("Validate invalid dataset share with validate.sh")
        cmd = f"cd {dataset_share_root}; FORCE_VALIDATION=true {bash_cmd_base} utilities/validate.sh"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("Validating the manifest ..." in result.stdout, result.stdout)
        self.assertTrue("INVALID: dataset/testdata/test03.dat" in result.stdout, result.stdout)
        self.assertTrue("Expected checksum:" in result.stdout, result.stdout)
        self.assertTrue("Actual checksum:" in result.stdout, result.stdout)
        self.assertTrue("MISSING: dataset/testdata/test01.dat" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in result.stdout, result.stdout)
        self.assertTrue("Total files validated:  17" in result.stdout, result.stdout)
        self.assertTrue("Total invalid files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total missing files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total unexpected files: 2" in result.stdout, result.stdout)
        self.assertTrue("WARNING: The RO-Crate is INVALID according to the manifest details" in result.stdout, result.stdout)
        self.assertTrue("Errors detected: 4" in result.stdout, result.stdout)

        print("Validate invalid dataset share with validate.ps1")
        cmd = f"cd {dataset_share_root}; FORCE_VALIDATION=true {pwsh_cmd_base} utilities/validate.ps1"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("Validating the manifest ..." in result.stdout, result.stdout)
        self.assertTrue("INVALID: dataset/testdata/test03.dat" in result.stdout, result.stdout)
        self.assertTrue("Expected checksum:" in result.stdout, result.stdout)
        self.assertTrue("Actual checksum:" in result.stdout, result.stdout)
        self.assertTrue("MISSING: dataset/testdata/test01.dat" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in result.stdout, result.stdout)
        self.assertTrue("Total files validated:  17" in result.stdout, result.stdout)
        self.assertTrue("Total invalid files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total missing files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total unexpected files: 2" in result.stdout, result.stdout)
        self.assertTrue("WARNING: The RO-Crate is INVALID according to the manifest details" in result.stdout, result.stdout)
        self.assertTrue("Errors detected: 4" in result.stdout, result.stdout)

        print("Attempt to validate an already disabled invalid dataset share")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue("The specified dataset share has already been validated and found to contain errors" in result.stderr)

        print("Resetting invalid dataset share")
        os.remove(f"{dataset_share_root}_ERRORS")
        os.rename(f"{detached_metadata_file_checksum}_DISABLED", detached_metadata_file_checksum)

        print("Validate invalid dataset share with validate.py in quick check mode and verify that it is automatically disabled")
        cmd = f"{cmd_base}/{script} {dataset_id_1} --quick-check" # Uses validate.py
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("Validating detached dataset RO-Create metadata ..." in result.stdout, result.stdout)
        self.assertTrue(f"Validation failed: /mnt/download-cache/dataset-shares/{dataset_id_1}_ERRORS" in result.stderr, result.stderr)
        with open(f"/mnt/download-cache/dataset-shares/{dataset_id_1}_ERRORS", "r") as f:
            errors = f.read()
            self.assertTrue("*** Warning: Performing quick check using file sizes in place of checksums" in errors, errors)
            self.assertTrue("*** Full validation is NOT being performed!" in errors, errors)
            self.assertTrue("Validating the manifest ..." in errors, errors)
            self.assertTrue("INVALID: dataset/testdata/test03.dat" in errors, errors)
            self.assertTrue("Expected size:" in errors, errors)
            self.assertTrue("Actual size:" in errors, errors)
            self.assertTrue("MISSING: dataset/testdata/test01.dat" in errors, errors)
            self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in errors, errors)
            self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in errors, errors)
            self.assertTrue("Total files validated:  17" in errors, errors)
            self.assertTrue("Total invalid files:    1" in errors, errors)
            self.assertTrue("Total missing files:    1" in errors, errors)
            self.assertTrue("Total unexpected files: 2" in errors, errors)
            self.assertTrue("WARNING: The RO-Crate is INVALID" in errors, errors)
            self.assertTrue("Errors detected: 4" in errors, errors)
        self.assertTrue(os.path.exists(f"{content_file}_INVALID"))
        self.assertTrue(os.path.exists(f"{content_file}_EXTRA"))
        self.assertTrue(os.path.exists(f"{dataset_share_root}_ERRORS"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}_DISABLED"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertFalse(os.path.exists(f"{attached_metadata_file_checksum}_DISABLED"))

        print("Validate invalid dataset share with validate.sh in quick check mode")
        cmd = f"cd {dataset_share_root}; QUICK_CHECK=true FORCE_VALIDATION=true {bash_cmd_base} utilities/validate.sh"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("*** Warning: Performing quick check using file sizes in place of checksums" in result.stdout, result.stdout)
        self.assertTrue("*** Full validation is NOT being performed!" in result.stdout, result.stdout)
        self.assertTrue("Validating the manifest ..." in result.stdout, result.stdout)
        self.assertTrue("INVALID: dataset/testdata/test03.dat" in result.stdout, result.stdout)
        self.assertTrue("Expected size:" in result.stdout, result.stdout)
        self.assertTrue("Actual size:" in result.stdout, result.stdout)
        self.assertTrue("MISSING: dataset/testdata/test01.dat" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in result.stdout, result.stdout)
        self.assertTrue("Total files validated:  17" in result.stdout, result.stdout)
        self.assertTrue("Total invalid files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total missing files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total unexpected files: 2" in result.stdout, result.stdout)
        self.assertTrue("WARNING: The RO-Crate is INVALID according to the manifest details" in result.stdout, result.stdout)
        self.assertTrue("Errors detected: 4" in result.stdout, result.stdout)

        print("Validate invalid dataset share with validate.ps1 in quick check mode")
        cmd = f"cd {dataset_share_root}; QUICK_CHECK=true FORCE_VALIDATION=true {pwsh_cmd_base} utilities/validate.ps1"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue("*** Warning: Performing quick check using file sizes in place of checksums" in result.stdout, result.stdout)
        self.assertTrue("*** Full validation is NOT being performed!" in result.stdout, result.stdout)
        self.assertTrue("Validating the manifest ..." in result.stdout, result.stdout)
        self.assertTrue("INVALID: dataset/testdata/test03.dat" in result.stdout, result.stdout)
        self.assertTrue("Expected size:" in result.stdout, result.stdout)
        self.assertTrue("Actual size:" in result.stdout, result.stdout)
        self.assertTrue("MISSING: dataset/testdata/test01.dat" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_EXTRA" in result.stdout, result.stdout)
        self.assertTrue("UNEXPECTED: dataset/testdata/test01.dat_INVALID" in result.stdout, result.stdout)
        self.assertTrue("Total files validated:  17" in result.stdout, result.stdout)
        self.assertTrue("Total invalid files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total missing files:    1" in result.stdout, result.stdout)
        self.assertTrue("Total unexpected files: 2" in result.stdout, result.stdout)
        self.assertTrue("WARNING: The RO-Crate is INVALID according to the manifest details" in result.stdout, result.stdout)
        self.assertTrue("Errors detected: 4" in result.stdout, result.stdout)

        print("Repairing invalid dataset share")
        os.rename(f"{content_file}_INVALID", content_file)
        os.remove(f"{content_file}_EXTRA")
        os.remove(f"{dataset_share_root}_ERRORS")
        os.rename(f"{detached_metadata_file_checksum}_DISABLED", detached_metadata_file_checksum)
        os.remove(f"{content_dir}/testdata/test03.dat")
        shutil.copy2(f"{content_dir}/testdata/baseline/test03.dat", f"{content_dir}/testdata/test03.dat")

        # validate-all-dataset-shares (validate-dataset-share, validate.sh)

        script = "validate-all-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Validate all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        print(result.stdout.strip())

        print("Validate all dataset shares in quick check mode")
        cmd = f"{cmd_base}/{script} --quick-check"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        print(result.stdout.strip())

        # authorize-temporary-dataset-share-access

        script = "authorize-temporary-dataset-share-access"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Attempt to authorize download of a complete dataset that does not exist")
        cmd = f"{cmd_base}/{script} no-such-dataset"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue("Error: Failed to authorize temporary dataset share access: No dataset share exists for the specified dataset no-such-dataset" in result.stderr, result.stderr)

        print("Authorize download of the complete dataset, with text output")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        values = result.stdout.strip().split()
        self.assertEqual(len(values), 4, f"Expected 4 values, got {len(values)}: {values}")
        dataset_id, access_id, access_token, expires = values
        self.assertEqual(dataset_id, dataset_id_1)
        self.assertTrue(access_id)
        self.assertTrue(access_token)
        self.assertTrue(expires)
        self.assertNotIn(access_id, self.access_ids)
        self.access_ids.append(access_id)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")

        print("Authorize download of a complete dataset, with JSON output")
        cmd = f"{cmd_base}/{script} {dataset_id_1} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        download_url = details.get('download_url')
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        expires = details.get('expires')
        self.assertIsNotNone(download_url)
        self.assertIsNotNone(access_id)
        self.assertIsNotNone(access_token)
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
        self.assertNotIn(access_id, self.access_ids)
        self.access_ids.append(access_id)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")
        #print(f"Downoad URL: {download_url}")

        print("Authorize download of a complete dataset, with explicit lifespan")
        scope = "testdata/test01.dat"
        cmd = f"{cmd_base}/{script} {dataset_id_1} 999 --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        expires = details.get('expires')
        self.assertNotIn(access_id, self.access_ids)
        self.access_ids.append(access_id)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")

        print("Attempt to authorize download of a dataset file using the existing temporary dataset share access without token")
        scope = "testdata/test01.dat"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {access_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertTrue("Error: ACCESS_ID requires ACCESS_TOKEN" in result.stderr, result.stderr)

        print("Authorize download of a dataset file using the existing temporary dataset share access")
        scope = "testdata/test01.dat"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {access_id} {access_token} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")

        print("Authorize download of a dataset folder using the existing temporary dataset share access")
        scope = "testdata/baseline"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {access_id} {access_token} --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")

        print("Authorize download of a dataset file using the existing temporary dataset share access with explicit lifespan")
        scope = "testdata/test01.dat"
        cmd = f"{cmd_base}/{script} {dataset_id_1} \"/{scope}\" {access_id} {access_token} 999 --json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('scope'), scope)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
        #print(f"Share Id: {access_id} Token: {access_token} Expires: {expires}")

        # fetch-dataset

        script = "fetch-dataset"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Fetch metadata for test dataset from Metax")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('id'), dataset_id_1)

        # fetch-dataset-files

        script = "fetch-dataset-files"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Fetch files for test dataset from Metax")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertTrue(len(details) > 0)
        file_id = details[0]['storage_identifier']

        # fetch-file

# Temporarily disabled until Metax API is fixed to properly respect read-only credentials
#       script = "fetch-file"

#       print(f"Verify usage guidance for script {script}")
#       cmd = f"{cmd_base}/{script} -h"
#       result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
#       self.assertEqual(result.returncode, 0, result.stderr)
#       self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

#       print("Fetch file metadata for test dataset from Metax")
#       cmd = f"{cmd_base}/{script} {file_id}"
#       result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
#       self.assertEqual(result.returncode, 0, result.stderr)
#       details = json.loads(result.stdout.strip())
#       self.assertTrue(len(details) > 0)
#       self.assertEqual(details['storage_identifier'], file_id)

        # fetch-published-datasets

        script = "fetch-published-datasets"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Fetch listing of all published datasets")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertTrue(len(details) > 0)

        # fix-temporary-dataset-share-access-permissions

        script = "fix-temporary-dataset-share-access-permissions"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Fix all temporary dataset share access permissions")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # generate-dataset-share

        script = "generate-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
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
        self.assertTrue(f"Error: Failed to generate dataset share: Dataset share for dataset {dataset_id_1} already exists" in result.stderr, result.stderr)

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"
        preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        content_dir = f"{dataset_share_root}/dataset"
        utilities_dir = f"{dataset_share_root}/utilities"

        print(f"Force regenerate existing dataset share")
        detached_metadata_timestamp_1 = os.path.getmtime(detached_metadata_file_checksum)
        attached_metadata_timestamp_1 = os.path.getmtime(attached_metadata_file_checksum)
        preview_timestamp_1 = os.path.getmtime(preview_file)
        content_timestamp_1 = os.path.getmtime(content_dir)
        utilities_timestamp_1 = os.path.getmtime(utilities_dir)
        cmd = f"{cmd_base}/{script} {dataset_id_1} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.exists(f"{dataset_share_root}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{preview_file}"))
        self.assertTrue(os.path.exists(f"{content_dir}"))
        self.assertTrue(os.path.exists(f"{utilities_dir}"))
        self.assertTrue(os.path.exists(f"{utilities_dir}/validate.sh"))
        self.assertTrue(os.path.exists(f"{utilities_dir}/validate.py"))
        attached_metadata_timestamp_2 = os.path.getmtime(attached_metadata_file_checksum)
        detached_metadata_timestamp_2 = os.path.getmtime(detached_metadata_file_checksum)
        preview_timestamp_2 = os.path.getmtime(preview_file)
        content_timestamp_2 = os.path.getmtime(content_dir)
        utilities_timestamp_2 = os.path.getmtime(utilities_dir)
        self.assertNotEqual(detached_metadata_timestamp_1, detached_metadata_timestamp_2)
        self.assertNotEqual(attached_metadata_timestamp_1, attached_metadata_timestamp_2)
        self.assertNotEqual(preview_timestamp_1, preview_timestamp_2)
        self.assertNotEqual(content_timestamp_1, content_timestamp_2)
        self.assertNotEqual(utilities_timestamp_1, utilities_timestamp_2)

        # update-dataset-share

        script = "update-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Update existing dataset share")
        detached_metadata_timestamp_1 = os.path.getmtime(detached_metadata_file_checksum)
        attached_metadata_timestamp_1 = os.path.getmtime(attached_metadata_file_checksum)
        preview_timestamp_1 = os.path.getmtime(preview_file)
        content_timestamp_1 = os.path.getmtime(content_dir)
        utilities_timestamp_1 = os.path.getmtime(utilities_dir)
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.exists(f"{dataset_share_root}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{detached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file}"))
        self.assertTrue(os.path.exists(f"{attached_metadata_file_checksum}"))
        self.assertTrue(os.path.exists(f"{preview_file}"))
        self.assertTrue(os.path.exists(f"{content_dir}"))
        self.assertTrue(os.path.exists(f"{utilities_dir}"))
        self.assertTrue(os.path.exists(f"{utilities_dir}/validate.sh"))
        self.assertTrue(os.path.exists(f"{utilities_dir}/validate.py"))
        attached_metadata_timestamp_2 = os.path.getmtime(attached_metadata_file_checksum)
        detached_metadata_timestamp_2 = os.path.getmtime(detached_metadata_file_checksum)
        preview_timestamp_2 = os.path.getmtime(preview_file)
        content_timestamp_2 = os.path.getmtime(content_dir)
        utilities_timestamp_2 = os.path.getmtime(utilities_dir)
        self.assertNotEqual(detached_metadata_timestamp_1, detached_metadata_timestamp_2)
        self.assertNotEqual(attached_metadata_timestamp_1, attached_metadata_timestamp_2)
        self.assertNotEqual(preview_timestamp_1, preview_timestamp_2)
        self.assertEqual(content_timestamp_1, content_timestamp_2)
        self.assertEqual(utilities_timestamp_1, utilities_timestamp_2)

        # update-dataset-shares

        script = "update-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print(f"Update all modified dataset shares (none modified)")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Skipping {dataset_id_1}" in result.stdout)
        self.assertTrue(f"Skipping {dataset_id_2}" in result.stdout)
        self.assertTrue(f"Skipping {dataset_id_3}" in result.stdout)
        self.assertTrue(f"Skipping {dataset_id_4}" in result.stdout)

        print(f"Record current state of metadata and preview for open dataset {dataset_id_1}")

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"

        detached_metadata_file_1_old_size = os.stat(detached_metadata_file).st_size
        detached_metadata_file_1_old_modified = os.stat(detached_metadata_file).st_mtime
        attached_preview_file_1_old_size = os.stat(attached_preview_file).st_size
        attached_preview_file_1_old_modified = os.stat(attached_preview_file).st_mtime
        attached_metadata_file_1_old_size = os.stat(attached_metadata_file).st_size
        attached_metadata_file_1_old_modified = os.stat(attached_metadata_file).st_mtime

        print(f"Record current state of metadata and preview for cumulative dataset {dataset_id_4}")

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_4}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"

        detached_metadata_file_4_old_size = os.stat(detached_metadata_file).st_size
        detached_metadata_file_4_old_modified = os.stat(detached_metadata_file).st_mtime
        attached_preview_file_4_old_size = os.stat(attached_preview_file).st_size
        attached_preview_file_4_old_modified = os.stat(attached_preview_file).st_mtime
        attached_metadata_file_4_old_size = os.stat(attached_metadata_file).st_size
        attached_metadata_file_4_old_modified = os.stat(attached_metadata_file).st_mtime
        new_content_file_link_4 = f"{dataset_share_root}/dataset/testdata/test01.dat"

        print(f"Verify new file to be added to cumulative dataset {dataset_id_4} has no link in dataset share")
        self.assertFalse(os.path.exists(new_content_file_link_4))

        print(f"Update the description of open dataset {dataset_id_1}")

# Change to use read-only headers once Metax is fixed
#       response = requests.get(f"{os.environ['METAX_URL']}/datasets/{dataset_id_1}", headers=self.metax_headers)
        response = requests.get(f"{os.environ['METAX_URL']}/datasets/{dataset_id_1}", headers=self.metax_test_headers)
        self.assertEqual(response.status_code, 200)
        dataset_data = response.json()
        if isinstance(dataset_data.get('description'), dict):
            for lang in dataset_data['description']:
                dataset_data['description'][lang] += " --- UPDATED ---"
        elif isinstance(dataset_data.get('description'), str):
            dataset_data['description'] += " --- UPDATED ---"
        else:
            dataset_data['description'] = " --- UPDATED ---"
        response = requests.patch(f"{os.environ['METAX_URL']}/datasets/{dataset_id_1}", headers=self.metax_test_headers, json=dataset_data)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print(f"Add new files to cumulative dataset {dataset_id_4}")

# Change to use read-only headers once Metax is fixed
#       response = requests.get(f"{os.environ['METAX_URL']}/datasets/{dataset_id_4}", headers=self.metax_headers)
        response = requests.get(f"{os.environ['METAX_URL']}/datasets/{dataset_id_4}", headers=self.metax_test_headers)
        self.assertEqual(response.status_code, 200)
        dataset_data = response.json()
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
        response = requests.patch(f"{os.environ['METAX_URL']}/datasets/{dataset_id_4}", headers=self.metax_test_headers, json=dataset_data)
        self.assertEqual(response.status_code, 200, f"{response.status_code} {response.content.decode(sys.stdout.encoding)[:1000]}")

        print(f"Update dataset shares for all modified datasets")

        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Updating {dataset_id_1}" in result.stdout, result.stdout)
        self.assertTrue(f"Skipping {dataset_id_2}" in result.stdout, result.stdout)
        self.assertTrue(f"Skipping {dataset_id_3}" in result.stdout, result.stdout)
        self.assertTrue(f"Updating {dataset_id_4}" in result.stdout, result.stdout)

        print(f"Record updated state of metadata and preview for open dataset {dataset_id_1}")

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_1}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"

        detached_metadata_file_1_updated_size = os.stat(detached_metadata_file).st_size
        detached_metadata_file_1_updated_modified = os.stat(detached_metadata_file).st_mtime
        attached_preview_file_1_updated_size = os.stat(attached_preview_file).st_size
        attached_preview_file_1_updated_modified = os.stat(attached_preview_file).st_mtime
        attached_metadata_file_1_updated_size = os.stat(attached_metadata_file).st_size
        attached_metadata_file_1_updated_modified = os.stat(attached_metadata_file).st_mtime

        print(f"Record updated state of metadata and preview for cumulative dataset {dataset_id_4}")

        dataset_share_root = f"{os.environ['DOWNLOAD_CACHE_DIR']}/dataset-shares/{dataset_id_4}"
        detached_metadata_file = f"{dataset_share_root}-ro-crate-metadata.json"
        detached_metadata_file_checksum = f"{detached_metadata_file}.sha256"
        attached_preview_file = f"{dataset_share_root}/ro-crate-preview.html"
        attached_metadata_file = f"{dataset_share_root}/ro-crate-metadata.json"
        attached_metadata_file_checksum = f"{attached_metadata_file}.sha256"

        detached_metadata_file_4_updated_size = os.stat(detached_metadata_file).st_size
        detached_metadata_file_4_updated_modified = os.stat(detached_metadata_file).st_mtime
        attached_preview_file_4_updated_size = os.stat(attached_preview_file).st_size
        attached_preview_file_4_updated_modified = os.stat(attached_preview_file).st_mtime
        attached_metadata_file_4_updated_size = os.stat(attached_metadata_file).st_size
        attached_metadata_file_4_updated_modified = os.stat(attached_metadata_file).st_mtime

        print(f"Verify metadata and preview were updated for open dataset {dataset_id_1}")
        self.assertNotEqual(detached_metadata_file_1_old_size, detached_metadata_file_1_updated_size)
        self.assertNotEqual(detached_metadata_file_1_old_modified, detached_metadata_file_1_updated_modified)
        self.assertNotEqual(attached_preview_file_1_old_size, attached_preview_file_1_updated_size)
        self.assertNotEqual(attached_preview_file_1_old_modified, attached_preview_file_1_updated_modified)
        self.assertNotEqual(attached_metadata_file_1_old_size, attached_metadata_file_1_updated_size)
        self.assertNotEqual(attached_metadata_file_1_old_modified, attached_metadata_file_1_updated_modified)

        print(f"Verify metadata and preview were updated for cumulative dataset {dataset_id_4}")
        self.assertNotEqual(detached_metadata_file_4_old_size, detached_metadata_file_4_updated_size)
        self.assertNotEqual(detached_metadata_file_4_old_modified, detached_metadata_file_4_updated_modified)
        self.assertNotEqual(attached_preview_file_4_old_size, attached_preview_file_4_updated_size)
        self.assertNotEqual(attached_preview_file_4_old_modified, attached_preview_file_4_updated_modified)
        self.assertNotEqual(attached_metadata_file_4_old_size, attached_metadata_file_4_updated_size)
        self.assertNotEqual(attached_metadata_file_4_old_modified, attached_metadata_file_4_updated_modified)

        print(f"Verify new file link added to dataset share of cumulative dataset {dataset_id_4}")
        self.assertTrue(os.path.exists(new_content_file_link_4))

        print(f"Force update all existing dataset shares")
        cmd = f"{cmd_base}/{script} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Updating {dataset_id_1}" in result.stdout)
        self.assertTrue(f"Updating {dataset_id_2}" in result.stdout)
        self.assertTrue(f"Updating {dataset_id_3}" in result.stdout)
        self.assertTrue(f"Updating {dataset_id_4}" in result.stdout)

        # generate-manifests

        script = "generate-manifests"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate Sitemap and ResourceSync manifests for all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # generate-temporary-dataset-share-access

        script = "generate-temporary-dataset-share-access"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share access for test dataset")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        expiration = details.get('expiration')
        access_webdav_root = details.get('access_webdav_root')
        self.assertIsNotNone(access_id)
        self.assertIsNotNone(access_token)
        self.assertIsNotNone(expiration)
        self.assertIsNotNone(access_webdav_root)
        self.assertNotIn(access_id, self.access_ids)
        self.access_ids.append(access_id)

        print("Generate new temporary dataset share access for test dataset with explicit lifespan of 5 days")
        cmd = f"{cmd_base}/{script} {dataset_id_1} 5"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        access_id = details.get('access_id')
        access_token = details.get('access_token')
        expiration = details.get('expiration')
        access_webdav_root = details.get('access_webdav_root')
        self.assertIsNotNone(access_id)
        self.assertIsNotNone(access_token)
        self.assertIsNotNone(expiration)
        self.assertIsNotNone(access_webdav_root)
        self.assertNotIn(access_id, self.access_ids)
        self.access_ids.append(access_id)

        print("Attempt to generate new temporary dataset share access for external test dataset with no dataset files")
        cmd = f"{cmd_base}/{script} {dataset_id_3}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stdout)

        # generate-temporary-dataset-share-access-details

        script = "generate-temporary-dataset-share-access-details"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate temporary dataset share access details for dataset temporary share access")
        cmd = f"{cmd_base}/{script} {dataset_id_1} {access_id} {access_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        details = json.loads(result.stdout.strip())
        self.assertEqual(details.get('dataset_id'), dataset_id_1)
        self.assertEqual(details.get('access_id'), access_id)
        self.assertEqual(details.get('access_token'), access_token)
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
        self.assertIn(access_id, self.access_ids)

        # generate-temporary-dataset-share-access-id

        script = "generate-temporary-dataset-share-access-id"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share access id")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(result.stdout.strip(), self.access_ids)

        # generate-temporary-dataset-share-access-token

        script = "generate-temporary-dataset-share-access-token"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate new temporary dataset share access token")
        cmd = f"{cmd_base}/{script} {access_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(len(result.stdout.strip()) > 0)

        print("Generate new temporary dataset share access token with lifespan of 5 days")
        cmd = f"{cmd_base}/{script} {access_id} 5"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # list-dataset-files

        script = "list-dataset-files"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("List the relative pathnames of all files in dataset")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # list-published-datasets

        script = "list-published-datasets"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("List the identifiers of all published datasets")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(len(result.stdout.strip()) > 0)

        print(f"List the identifiers of all published datasets for project {self.ida_project}")
        cmd = f"{cmd_base}/{script} {self.ida_project}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(len(result.stdout.strip()) > 0)

        # validate-ro-crate

        script = "validate-ro-crate"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Validate RO-Crate metadata for dataset share")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # validate-temporary-dataset-share-access-token

        script = "validate-temporary-dataset-share-access-token"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Attempt to validate temporary dataset share access token for dataset temporary share access with missing token")
        cmd = f"{cmd_base}/{script} {access_id}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Attempt to validate temporary dataset share access token for dataset temporary share access with invalid share")
        cmd = f"{cmd_base}/{script} nosuchshare {access_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Attempt to validate temporary dataset share access token for dataset temporary share access with invalid token")
        cmd = f"{cmd_base}/{script} {access_id} notavalidtoken"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

        print("Validate temporary dataset share access token for dataset temporary share access")
        cmd = f"{cmd_base}/{script} {access_id} {access_token}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # revoke-temporary-dataset-share-access

        script = "revoke-temporary-dataset-share-access"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Revoke temporary dataset share access")
        cmd = f"{cmd_base}/{script} {access_id} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # flush-dataset-share

        script = "flush-dataset-share"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush dataset share")
        cmd = f"{cmd_base}/{script} {dataset_id_1}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # revoke-all-temporary-dataset-share-access

        script = "revoke-all-temporary-dataset-share-access"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Revoke all temporary dataset share access")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # flush-all-dataset-shares

        script = "flush-all-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # flush-deprecated-dataset-shares

        script = "flush-deprecated-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Flush all deprecated dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # revoke-expired-temporary-dataset-share-access

        script = "revoke-expired-temporary-dataset-share-access"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Revoke all expired temporary dataset share access")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # Generate dataset shares for all static test datasets

        datasets_root = f"{os.environ['SERVICE_ROOT']}/tests/datasets"
        cmd = f"cd {datasets_root}; ls"
        dataset_ids = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip().split()

        for dataset_id in dataset_ids:
            print(f"Generating dataset share for test dataset {dataset_id} ...")
            cmd = f"sudo -u download TEST_DATASET_ID={dataset_id} {os.environ['SERVICE_ROOT']}/appsupport/generate-dataset-share {dataset_id} --force >/dev/null"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

        # generate-new-dataset-shares

        script = "generate-new-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate all dataset shares (skipping existing)")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=env_copy)
        self.assertEqual(result.returncode, 0, result.stderr)

        print("Force regenerate all dataset shares")
        cmd = f"{cmd_base}/{script} --force"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=env_copy)
        self.assertEqual(result.returncode, 0, result.stderr)

        # generate-manifests

        script = "generate-manifests"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Generate Sitemap and ResourceSync manifests for all dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # reset-all-disabled-dataset-shares (list-disabled-dataset-shares, reset-disabled-dataset-share)

        # TODO manually simulate disabling a dataset share

        script = "reset-all-disabled-dataset-shares"

        print(f"Verify usage guidance for script {script}")
        cmd = f"{cmd_base}/{script} -h"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(f"Usage: {script}" in result.stdout, result.stdout)

        print("Reset all disabled dataset shares")
        cmd = f"{cmd_base}/{script}"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        # --------------------------------------------------------------------------------
        # If all tests passed, record success, in which case tearDown will be done

        self.success = True

        # --------------------------------------------------------------------------------
        # TODO: consider which tests may be missing...
