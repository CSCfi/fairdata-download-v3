#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 3
#
# Copyright (C) 2026 CSC - IT Center for Science Ltd.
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
import requests
import json

SCHEME_TYPES = {
    "http://uri.suomi.fi/codelist/fairdata/agentrole":           "Role",
    "http://uri.suomi.fi/codelist/fairdata/contributor_role":    "Role",
    "http://uri.suomi.fi/codelist/fairdata/license":             "CreativeWork",
    "http://uri.suomi.fi/codelist/fairdata/lifecycle_event":     "Event",
    "http://uri.suomi.fi/codelist/fairdata/organization":        "Organization",
    "http://uri.suomi.fi/codelist/fairdata/preservation_event":  "Event"
}


ADDITIONAL_DETAILS = {
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC0-1.0": {
        "describedby": "https://spdx.org/licenses/CC0-1.0.jsonld",
        "name": "Creative Commons CC0 1.0 Universal",
        "alternateName": "CC0 1.0",
        "url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "identifier": "https://creativecommons.org/publicdomain/zero/1.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-4.0.jsonld",
        "name": "Creative Commons Attribution 4.0 International",
        "alternateName": "CC BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "identifier": "https://creativecommons.org/licenses/by/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-SA-4.0.jsonld",
        "name": "Creative Commons Attribution-ShareAlike 4.0 International",
        "alternateName": "CC BY-SA 4.0",
        "url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "identifier": "https://creativecommons.org/licenses/by-sa/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-4.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial 4.0 International",
        "alternateName": "CC BY-NC 4.0",
        "url": "https://creativecommons.org/licenses/by-nc/4.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-PDDL-1.0": {
        "describedby": "https://spdx.org/licenses/PDDL-1.0.jsonld",
        "name": "Open Data Commons Public Domain Dedication and License (PDDL) v1.0",
        "url": "https://opendatacommons.org/licenses/pddl/1-0/",
        "identifier": "https://opendatacommons.org/licenses/pddl/1-0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODbL-1.0": {
        "describedby": "https://spdx.org/licenses/ODbL-1.0.jsonld",
        "name": "Open Data Commons Open Database License (ODbL) v1.0",
        "url": "https://opendatacommons.org/licenses/odbl/1-0/",
        "identifier": "https://opendatacommons.org/licenses/odbl/1-0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ODC-BY-1.0": {
        "describedby": "https://spdx.org/licenses/ODC-BY-1.0.jsonld",
        "name": "Open Data Commons Attribution License (ODC-By) v1.0",
        "url": "https://opendatacommons.org/licenses/by/1-0/",
        "identifier": "https://opendatacommons.org/licenses/by/1-0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/GNU-GPL-v3": {
        "describedby": "https://spdx.org/licenses/GFDL-1.3.jsonld",
        "name": "GNU Free Documentation License, Version 1.3",
        "url": "https://www.gnu.org/licenses/fdl-1.3.html",
        "identifier": "https://www.gnu.org/licenses/fdl-1.3.html"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/GFDL-1.3-no-cover-texts-no-invariant-sections": {
        "describedby": "https://spdx.org/licenses/GFDL-1.3.jsonld",
        "name": "GNU Free Documentation License, Version 1.3 with no cover texts and no invariant sections",
        "url": "https://www.gnu.org/licenses/fdl-1.3.html",
        "identifier": "https://www.gnu.org/licenses/fdl-1.3.html"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-3.0.jsonld",
        "name": "Creative Commons Attribution 3.0 Unported",
        "alternateName": "CC BY 3.0",
        "url": "https://creativecommons.org/licenses/by/3.0/",
        "identifier": "https://creativecommons.org/licenses/by/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-SA-3.0.jsonld",
        "name": "Creative Commons Attribution-ShareAlike 3.0 Unported",
        "alternateName": "CC BY-SA 3.0",
        "url": "https://creativecommons.org/licenses/by-sa/3.0/",
        "identifier": "https://creativecommons.org/licenses/by-sa/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-3.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial 3.0 Unported",
        "alternateName": "CC BY-NC 3.0",
        "url": "https://creativecommons.org/licenses/by-nc/3.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-2.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-2.0.jsonld",
        "name": "Creative Commons Attribution 2.0 Generic",
        "alternateName": "CC BY 2.0",
        "url": "https://creativecommons.org/licenses/by/2.0/",
        "identifier": "https://creativecommons.org/licenses/by/2.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-2.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-SA-2.0.jsonld",
        "name": "Creative Commons Attribution-ShareAlike 2.0 Generic",
        "alternateName": "CC BY-SA 2.0",
        "url": "https://creativecommons.org/licenses/by-sa/2.0/",
        "identifier": "https://creativecommons.org/licenses/by-sa/2.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-2.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-2.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial 2.0 Generic",
        "alternateName": "CC BY-NC 2.0",
        "url": "https://creativecommons.org/licenses/by-nc/2.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc/2.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-1.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-1.0.jsonld",
        "name": "Creative Commons Attribution 1.0 Generic",
        "alternateName": "CC BY 1.0",
        "url": "https://creativecommons.org/licenses/by/1.0/",
        "identifier": "https://creativecommons.org/licenses/by/1.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-SA-1.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-SA-1.0.jsonld",
        "name": "Creative Commons Attribution-ShareAlike 1.0 Generic",
        "alternateName": "CC BY-SA 1.0",
        "url": "https://creativecommons.org/licenses/by-sa/1.0/",
        "identifier": "https://creativecommons.org/licenses/by-sa/1.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-1.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-1.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial 1.0 Generic",
        "alternateName": "CC BY-NC 1.0",
        "url": "https://creativecommons.org/licenses/by-nc/1.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc/1.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/Apache-2.0": {
        "describedby": "https://spdx.org/licenses/Apache-2.0.jsonld",
        "name": "Apache License, Version 2.0",
        "url": "https://www.apache.org/licenses/LICENSE-2.0",
        "identifier": "https://www.apache.org/licenses/LICENSE-2.0"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinPUB-1.0": {
        "name": "CLARIN Public License v1.0",
        "url": "https://www.clarin.eu/content/clarin-pub-license-v10",
        "identifier": "https://www.clarin.eu/content/clarin-pub-license-v10"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA-1.0": {
        "name": "CLARIN Academic License v1.0",
        "url": "https://www.clarin.eu/content/clarin-aca-license-v10",
        "identifier": "https://www.clarin.eu/content/clarin-aca-license-v10"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinACA%2BNC-1.0": {
        "name": "CLARIN Academic and Non-Commercial License v1.0",
        "url": "https://www.clarin.eu/content/clarin-aca-license-v10",
        "identifier": "https://www.clarin.eu/content/clarin-aca-license-v10"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/ClarinRES-1.0": {
        "name": "CLARIN Research License v1.0",
        "url": "https://www.clarin.eu/content/clarin-res-license-v10",
        "identifier": "https://www.clarin.eu/content/clarin-res-license-v10"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-ND-3.0.jsonld",
        "name": "Creative Commons Attribution-NoDerivs 3.0 Unported",
        "alternateName": "CC BY-ND 3.0",
        "url": "https://creativecommons.org/licenses/by-nd/3.0/",
        "identifier": "https://creativecommons.org/licenses/by-nd/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-ND-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-ND-4.0.jsonld",
        "name": "Creative Commons Attribution-NoDerivs 4.0 International",
        "alternateName": "CC BY-ND 4.0",
        "url": "https://creativecommons.org/licenses/by-nd/4.0/",
        "identifier": "https://creativecommons.org/licenses/by-nd/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-SA-3.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported",
        "alternateName": "CC BY-NC-SA 3.0",
        "url": "https://creativecommons.org/licenses/by-nc-sa/3.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc-sa/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-SA-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-SA-4.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International",
        "alternateName": "CC BY-NC-SA 4.0",
        "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc-sa/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-3.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-ND-3.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial-NoDerivs 3.0 Unported",
        "alternateName": "CC BY-NC-ND 3.0",
        "url": "https://creativecommons.org/licenses/by-nc-nd/3.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc-nd/3.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/CC-BY-NC-ND-4.0": {
        "describedby": "https://spdx.org/licenses/CC-BY-NC-ND-4.0.jsonld",
        "name": "Creative Commons Attribution-NonCommercial-NoDerivs 4.0 International",
        "alternateName": "CC BY-NC-ND 4.0",
        "url": "https://creativecommons.org/licenses/by-nc-nd/4.0/",
        "identifier": "https://creativecommons.org/licenses/by-nc-nd/4.0/"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/MIT": {
        "describedby": "https://spdx.org/licenses/MIT.jsonld",
        "name": "The MIT License",
        "url": "https://opensource.org/license/mit",
        "identifier": "https://opensource.org/license/mit"
    },
    "http://uri.suomi.fi/codelist/fairdata/license/code/MIT-0": {
        "describedby": "https://spdx.org/licenses/MIT-0.jsonld",
        "name": "MIT No Attribution License",
        "url": "https://opensource.org/license/mit-0",
        "identifier": "https://opensource.org/license/mit-0"
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/09206320": {
        "email": "servicedesk@csc.fi", # CSC
        "url": "https://www.csc.fi",
        "identifier": "https://ror.org/04m8m1253"
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01901": {
        "url": "https://www.helsinki.fi/en",
        "identifier": "https://ror.org/040af2s02" # University of Helsinki
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01904": {
        "url": "https://www.oulu.fi/en",
        "identifier": "https://ror.org/03yj89h83" # University of Oulu
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/10076": {
        "url": "https://www.aalto.fi/en",
        "identifier": "https://ror.org/020hwjq30" # Aalto University
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01903": {
        "url": "https://www.utu.fi/en",
        "identifier": "https://ror.org/05vghhr25" # University of Turku
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/10122": {
        "url": "https://www.tuni.fi/en",
        "identifier": "https://ror.org/033003e23" # Tampere University
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01906": {
        "url": "https://www.jyu.fi/en",
        "identifier": "https://ror.org/05n3dz165" # University of Jyväskylä
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01905": {
        "url": "https://www.uef.fi/en",
        "identifier": "https://ror.org/00cyydd11" # University of Eastern Finland
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01907": {
        "url": "https://www.abo.fi/en",
        "identifier": "https://ror.org/029pk6x14" # Åbo Akademi University
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01914": {
        "url": "https://www.lut.fi/en",
        "identifier": "https://ror.org/0208vgz68" # LUT University
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01910": {
        "url": "https://www.uwasa.fi/en",
        "identifier": "https://ror.org/03769b225" # University of Vaasa
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01912": {
        "url": "https://www.ulapland.fi/en",
        "identifier": "https://ror.org/05jzt8766" # University of Lapland
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/02459": {
        "url": "https://www.hanken.fi/en",
        "identifier": "https://ror.org/026086s92" # Hanken School of Economics
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/10103": {
        "url": "https://www.uniarts.fi/en",
        "identifier": "https://ror.org/05anqtc62" # University of the Arts Helsinki
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/02446": {
        "url": "https://www.vttresearch.com/en",
        "identifier": "https://ror.org/04b181w54" # VTT Technical Research Centre
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/09252": {
        "url": "https://www.luke.fi/en",
        "identifier": "https://ror.org/02hb7bm88" # Natural Resources Institute Finland (Luke)
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01918": {
        "url": "https://thl.fi/en",
        "identifier": "https://ror.org/03tf0c761" # Finnish Institute for Health and Welfare (THL)
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01921": {
        "url": "https://en.ilmatieteenlaitos.fi",
        "identifier": "https://ror.org/05hppb561" # Finnish Meteorological Institute (FMI)
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/01924": {
        "url": "https://www.gtk.fi/en",
        "identifier": "https://ror.org/03vjnqy43" # Geological Survey of Finland (GTK)
    },
    "http://uri.suomi.fi/codelist/fairdata/organization/code/09967": {
        "url": "https://www.syke.fi/en",
        "identifier": "https://ror.org/013nat269" # Finnish Environment Institute (Syke)
    }
}


def generate_fairdata_dictionary():

    registry_url = "https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/fairdata/codeschemes/"

    headers = {
        "Accept": "application/json",
        "User-Agent": "Fairdata-Dictionary-Builder/1.0"
    }
    
    fairdata_dict = {}

    try:
        print("Retrieving code schemes ...", file=sys.stderr)
        response = requests.get(registry_url, headers=headers, timeout=30)
        response.raise_for_status()
        data_wrapper = response.json()
        schemes = data_wrapper.get('results', [])
    except Exception as e:
        print(f"Error accessing registry metadata: {e}", file=sys.stderr)
        return None

    print(f"TOTAL SCHEMES: {len(schemes)}", file=sys.stderr)

    for scheme in schemes:

        scheme_uri = scheme.get('uri')
        if not scheme_uri:
            continue

        if scheme_uri in [ "http://uri.suomi.fi/codelist/fairdata/file_format_version" ]:
            continue

        print(f"Processing scheme {scheme_uri} ...", file=sys.stderr)

        codes_list_url = scheme.get('codesUrl')
        
        if not codes_list_url:
            continue
            
        try:

            # Fetch the list of codes for this scheme
            response = requests.get(codes_list_url, headers=headers, timeout=30)
            if response.status_code != 200:
                continue

            data_wrapper = response.json()
            
            codes = data_wrapper.get("results", [])
            
            print(f"TOTAL CODES: {len(codes)}", file=sys.stderr)

            for code in codes:
        
                try:

                    code_uri = code.get('uri')

                    if not code_uri:
                        raise Exception("Missing uri")

                    code_url = code.get('url')

                    if not code_url:
                        raise Exception("Missing url")

                    broader_code_uri = None

                    # For the name, first retrieve the full code details and try to build the name from labels in
                    # the full code details, taking into account broader code labels if defined, and ultimately
                    # falling back to what is defined for the code itself.

                    response = requests.get(code_url, headers=headers, timeout=30)

                    if response.status_code == 200:

                        details = response.json()

                        pref_labels = details.get('prefLabel', {})
                        name = pref_labels.get('en', pref_labels.get('fi', pref_labels.get('und')))

                        broader_code = details.get('broaderCode', {})
                        broader_name = None

                        if broader_code:
                            pref_labels = broader_code.get('prefLabel', {})
                            broader_name = pref_labels.get('en', pref_labels.get('fi', pref_labels.get('sv', pref_labels.get('und'))))
                            broader_code_uri = broader_code.get('uri')
                        
                        if name and broader_name:
                            name = f"{broader_name}, {name}"

                    if not name:
                        pref_labels = code.get('prefLabel', {})
                        name = pref_labels.get('en', pref_labels.get('fi', pref_labels.get('sv', pref_labels.get('und'))))

                    if not name:
                        raise Exception("Missing name")
                
                    # These are the defaults, which will be overridden by any additional details defined
                    code_details = {
                        "@type": SCHEME_TYPES.get(scheme_uri, "PropertyValue"),
                        "name": name,
                        "url": code_uri,
                        "identifier": code_uri
                    }

                    additional_details = ADDITIONAL_DETAILS.get(code_uri)
                    
                    #if not additional_details and broader_code_uri:
                    #    additional_details = ADDITIONAL_DETAILS.get(broader_code_uri)

                    if additional_details:
                        code_details.update({k: v for k, v in additional_details.items()})

                    if broader_code_uri and "uri.suomi.fi/codelist/fairdata/organization/code/" in broader_code_uri:
                        parent_details = ADDITIONAL_DETAILS.get(broader_code_uri)
                        if parent_details:
                            parent_identifier = parent_details.get("identifier")
                        else:
                            parent_identifier = broader_code_uri
                        if parent_identifier:
                            code_details["parentOrganization"] = { "@id": parent_identifier }

                    fairdata_dict[code_uri] = code_details

                    print(f"{code_uri}", file=sys.stderr)
                    print(f"    {name}", file=sys.stderr)

                except Exception as e:
                    print(f"Error processing code {code_uri}: {e}", file=sys.stderr)
                    continue
                    
        except Exception as e:
            print(f"Error processing codes for scheme {scheme_uri}: {e}", file=sys.stderr)
            continue

    return fairdata_dict


if __name__ == "__main__":
    try:
        result = generate_fairdata_dictionary()
        output_dict = result if result is not None else {}
        formatted_json = json.dumps(output_dict, indent=4, ensure_ascii=False)
        print(f"FAIRDATA_REFERENCE_VALUE_DESCRIPTIONS = {formatted_json}")
    except BaseException as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

