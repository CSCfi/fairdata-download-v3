<!--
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
-->

# Automated Behavioral Tests

This subdirectory contains behavioral tests and their related utilities and resources,
used to validate proper behavior and functionality of the service in a manner
agnostic to its underlying implementation.

## Configuration

... settings.cfg ...

## Running tests

The /tests subfolder contains a script 'run-tests' which will locate and run all
tests, or a subset of tests, depending on the arguments provided.

Further details and examples are provided in the comments of the script.

## Recommendations for writing tests

Each logical suite of tests should be executable by providing the package path
as a single parameter to the 'run-tests' script.

During execution of the tests, each set of logically related tests should be
indicated by outputting a status line containing a heading matching the pattern
"--- Heading" (typically output as part of the setup.

Prior to each specific test assertion, operation, action, a status line should be
output containing a brief summary, describing the behavioral operation being executed
(e.g. "Ingest a file", "Retrieve the metadata for a file", etc. If the operation should
not be allowed or possible, the summary should start with the "Attempt to", e.g
"Attempt to ingest a file that already exists", "Attempt to extract a file which does
not exist", etc.

When setting up for tests, output a status message "(initializing)". When cleaning
up after tests, output a status message "(cleaning)".

See the existing test execution for examples.

The summary of all test set headings and summaries should serve as documentation of
the functional test coverage provided by the implemented tests.
