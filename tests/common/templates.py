# --------------------------------------------------------------------------------
# Copyright (C) 2026 Ministry of Education and Culture, Finland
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
# @author   CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license  GNU Affero General Public License, version 3
# @link     https://research.csc.fi/
# --------------------------------------------------------------------------------
# NOTE: Some of the components of the following dataset templates were expanded
# by AI (claude) based on analysis of the Metax metadata model and v3 API input
# documentation, to provide as exhaustive a set of test datasets which include
# all possible user-defined properties and value permutations; however, extensive
# editing of the generated template components was required to comply with what
# is actually required/allowed by the Metax API and to optimize the templates
# for the automated tests.
# --------------------------------------------------------------------------------

DATASET_TEMPLATE = {
    "generate_pid_on_publish": "DOI",
    "title": {
        "en": "Test Dataset",
        "fi": "Testiaineisto",
        "sv": "Testdataset"
    },
    "description": {
        "en": "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.",
        "fi": "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
        "sv": "Lorem ipsum dolor sit amet."
    },
    "data_catalog": "urn:nbn:fi:att:data-catalog-ida",
    "cumulative_state": 0,
    "metadata_owner": {
        "user": "test_user_a",
        "organization": "Test Organization A"
    },
    "access_rights": {
        "access_type": {
            "url": "http://uri.suomi.fi/codelist/fairdata/access_type/code/open",
            "in_scheme": "http://uri.suomi.fi/codelist/fairdata/access_type",
            "pref_label": {
                "en": "Open",
                "fi": "Avoin"
            }
        },
        "license": [
			{
				"url": "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0"
			}
		],
        "restriction_grounds": [],
        "show_file_metadata": True
    },
    "keyword": ["test", "sample dataset", "fixture"],
    "bibliographic_citation": "Test User A (2026): Test Dataset. Fairdata IDA.",
    "field_of_science": [
        {"url": "http://www.yso.fi/onto/okm-tieteenala/ta111"}          # Mathematics
    ],
    "theme": [
        {"url": "http://www.yso.fi/onto/koko/p10"}                      # Test subjects (persons)
    ],
    "language": [
        {"url": "http://lexvo.org/id/iso639-3/fin"},
        {"url": "http://lexvo.org/id/iso639-3/eng"}
    ],
    "infrastructure": [
        {"url": "http://urn.fi/urn:nbn:fi:research-infras-2016111647"}  # Nordic Optical Telescope
    ],
    "other_identifiers": [
        {
            "notation": "10.1234/test-doi",
            "identifier_type": {"url": "http://uri.suomi.fi/codelist/fairdata/identifier_type/code/doi"},
            "old_notation": "urn:nbn:fi:test-old-id"
        }
    ],
    "relation": [
        {
            "entity": {
                "title": {"en": "Related publication"},
                "description": {"en": "The journal article describing the analysis performed on this dataset."},
                "entity_identifier": "10.1234/related-publication-doi",
                "type": {"url": "http://uri.suomi.fi/codelist/fairdata/resource_type/code/publication"}
            },
            "relation_type": {"url": "http://purl.org/dc/terms/relation"}
        }
    ],
    "data_sensitivity": {
        "is_sensitive": False,
        "rationales": []
    },
    "spatial": [
        {
            "full_address": "P.O. Box 405, FI-02101 Espoo, Finland",
            "geographic_name": "Espoo",
            "altitude_in_meters": 25.0,
            "reference": {"url": "http://www.yso.fi/onto/yso/p105065"},
            "custom_wkt": ["POINT(24.6559 60.2055)"],
            "geolocations": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [24.6559, 60.2055]},
                        "properties": {"description": "Espoo office"}
                    }
                ]
            }
        }
    ],
    "temporal": [
        {
            "start_date": "2020-01-01",
            "end_date": "2020-12-31",
            "temporal_coverage": "Calendar year 2020"
        }
    ],
    "provenance": [
        {
            "title": {"en": "Data collection"},
            "description": {"en": "Description of how and when the data was collected."},
            "spatial": {
                "geographic_name": "Espoo",
                "reference": {"url": "http://www.yso.fi/onto/yso/p105065"}
            },
            "temporal": {"start_date": "2020-01-01", "end_date": "2020-06-30"},
            "lifecycle_event": {"url": "http://uri.suomi.fi/codelist/fairdata/lifecycle_event/code/collected"},
            "preservation_event": {"url": "http://uri.suomi.fi/codelist/fairdata/preservation_event/code/cre"},
            "event_outcome": {"url": "http://uri.suomi.fi/codelist/fairdata/event_outcome/code/success"},
            "outcome_description": {"en": "Data collected successfully."},
            "is_associated_with": [
                {
                    "person": {"name": "Test User A"},
                    "organization": {"url": "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320"}
                }
            ],
            "used_entity": [
                {
                    "title": {"en": "Measurement instrument"},
                    "description": {"en": "The instrument used to collect the raw data."},
                    "entity_identifier": "https://example.org/instruments/1",
                    "type": {"url": "http://uri.suomi.fi/codelist/fairdata/resource_type/code/instrument"}
                }
            ],
            "variables": [
                {
                    "pref_label": {"en": "Age"},
                    "description": {"en": "The age of the respondent, in years."},
                    "concept": {
                        "concept_identifier": "https://example.org/concepts/age",
                        "pref_label": {"en": "Age"},
                        "definition": {"en": "The length of time a person has lived."},
                        "in_scheme": "https://example.org/concepts"
                    },
                    "universe": {
                        "concept_identifier": "https://example.org/universes/respondents",
                        "pref_label": {"en": "Survey respondents"},
                        "definition": {"en": "All persons who answered the survey."},
                        "in_scheme": "https://example.org/concepts"
                    },
                    "representation": "https://example.org/schemes/age-in-years"
                }
            ]
        }
    ],
    "actors": [
        {
            "roles": ["creator", "publisher"],
            "person": {
                "name": "Test User A",
                "email": "test.user.a@example.org",
                "external_identifier": "https://orcid.org/0000-0000-0000-0000",
                "homepage": {
                    "url": "https://example.org/test-user-a",
                    "title": {"en": "Test User A homepage"}
                }
            },
            "organization": {
                "url": "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320",
                "email": "info@csc.fi",
                "homepage": {"url": "https://www.csc.fi", "title": {"en": "CSC homepage"}},
                "parent": {
                    "pref_label": {"fi": "Opetus- ja kulttuuriministeriö"},
                    "external_identifier": "https://example.org/organizations/okm"
                }
            }
        },
        {
            "roles": ["contributor", "curator", "rights_holder"],
            "person": {"name": "Test User B"},
            "organization": {"pref_label": {"fi": "Test Organization B"}}
        }
    ],
    "projects": [
        {
            "title": {"en": "Test Project"},
            "project_identifier": "test-project-001",
            "participating_organizations": [
                {"url": "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320"},
                {"pref_label": {"en": "Partner Organization"}}
            ],
            "funding": [
                {
                    "funder": {
                        "organization": {"url": "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320"},
                        "funder_type": {"url": "http://uri.suomi.fi/codelist/fairdata/funder_type/code/academy-of-finland"}
                    },
                    "funding_identifier": "12345"
                }
            ]
        }
    ],
    "issued": "2024-01-01",
    "state": "published"
}

RESTRICTED_ACCESS_RIGHTS = {
    "description": {
        "en": "Reuse of the dataset is subject to approval in accordance with institutional and project-level policies."
    },
    "access_type": {
        "url": "http://uri.suomi.fi/codelist/fairdata/access_type/code/restricted",
        "in_scheme": "http://uri.suomi.fi/codelist/fairdata/access_type",
        "pref_label": {
            "en": "Restricted use",
            "fi": "Saatavuutta rajoitettu"
        }
    },
    "license": [
        {
            "url": "http://uri.suomi.fi/codelist/fairdata/license/code/other",
            "in_scheme": "http://uri.suomi.fi/codelist/fairdata/license",
            "pref_label": {
                "en": "Other",
                "fi": "Muu"
            }
        }
    ],
    "restriction_grounds": [
        {
            "url": "http://uri.suomi.fi/codelist/fairdata/restriction_grounds/code/national_interest",
            "in_scheme": "http://uri.suomi.fi/codelist/fairdata/restriction_grounds",
            "pref_label": {
                "en": "Restricted access due to international relations, public security or national defense",
                "fi": "Saatavuutta rajoitettu kansainvälisiin suhteisiin, yleiseen turvallisuuteen tai kansalliseen puolustukseen perustuen",
                "sv": "Begränsad åtkomst på grund av nationellt intresse eller säkerhet"
            }
        }
    ],
    "data_access_application_instructions": {"en": "Apply through REMS."},
    "data_access_terms": {"en": "By requesting access you agree to use the data only for the stated purpose."},
    "data_access_reviewer_instructions": {"en": "Internal note for REMS reviewers."},
    "show_file_metadata": False
}

REMOTE_RESOURCES = [
    {
        "title": {
            "en": "Data in remote location",
            "fi": "Aineisto ulkoisessa palvelussa",
            "sv": "Material i en extern tjänst"
        },
        "description": {"en": "Resource resides outside of Fairdata storage"},
        "use_category": {
            "id": "e91e4ce8-6167-4b1e-96e3-9d506570c642",
            "url": "http://uri.suomi.fi/codelist/fairdata/use_category/code/source",
            "in_scheme": "http://uri.suomi.fi/codelist/fairdata/use_category",
            "pref_label": {
                "en": "Source material",
                "fi": "Lähdeaineisto"
            }
        },
        "file_type": {"url": "http://uri.suomi.fi/codelist/fairdata/file_type/code/binary"},
        "access_url": "https://example.org/data",
        "download_url": "https://example.org/data/dataset.zip",
        "mediatype": "application/zip",
        "byte_size": 1234567890,
        "checksum": "md5:6f5902ac237024bdd0c176cb93063dc4"
    }
]

DATASET_TITLES = [
    { "en": "Test Dataset 1", "fi": "Testiaineisto 1", "sv": "Testdataset 1" },
    { "en": "Test Dataset 2", "fi": "Testiaineisto 2", "sv": "Testdataset 2" },
    { "en": "Test Dataset 3", "fi": "Testiaineisto 3", "sv": "Testdataset 3" },
    { "en": "Test Dataset 4", "fi": "Testiaineisto 4", "sv": "Testdataset 4" }
]
