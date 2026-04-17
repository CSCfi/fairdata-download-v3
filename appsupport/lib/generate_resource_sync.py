#--------------------------------------------------------------------------------
# This file is part of the Fairdata Download Service - Version 2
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

import os
import datetime
from xml.etree import ElementTree as ET


def build_resourcesync_xml(resources, capability, output_path, is_change=False):

    root = ET.Element("urlset")
    
    # ResourceSync Capability Metadata
    rs_md = ET.SubElement(root, "{http://www.openarchives.org/rs/terms/}md")
    rs_md.set("capability", capability)
    rs_md.set("at", datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))

    for res in resources:
        url_node = ET.SubElement(root, "url")
        
        loc = ET.SubElement(url_node, "loc")
        loc.text = res["loc"]
        
        lastmod = ET.SubElement(url_node, "lastmod")
        lastmod.text = res["lastmod"]
        
        # Link to the RO-Crate JSON directly
        rs_ln = ET.SubElement(url_node, "{http://www.openarchives.org/rs/terms/}ln")
        rs_ln.set("rel", "describedby")
        rs_ln.set("href", res["metadata"])
        rs_ln.set("type", "application/ld+json")
        
        if is_change:
            # For a brute force crawl, we assume these are 'created' or 'updated'
            res_md = ET.SubElement(url_node, "{http://www.openarchives.org/rs/terms/}md")
            res_md.set("change", "created")

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ", level=0)
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def build_traditional_sitemap_xml(resources, output_path):

    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    
    for res in resources:
        url_node = ET.SubElement(root, "url")
        
        # General bots only care about the human-readable Landing Page
        loc = ET.SubElement(url_node, "loc")
        loc.text = res["loc"]
        
        lastmod = ET.SubElement(url_node, "lastmod")
        lastmod.text = res["lastmod"]
        
        # Optional: Tell Google how often these metadata pages change
        changefreq = ET.SubElement(url_node, "changefreq")
        changefreq.text = "monthly"

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    
    tree.write(output_path, encoding="utf-8", xml_declaration=True)


def generate_resourcesync():

    # 1. Setup config from environment
    cache_dir = os.getenv("DOWNLOAD_CACHE_DIR")
    if not cache_dir:
        print("Error: DOWNLOAD_CACHE_DIR environment variable not set.")
        return

    dataset_shares_root = os.path.join(cache_dir, "dataset-shares")
    if not os.path.exists(dataset_shares_root):
        print(f"Error: Directory not found: {dataset_shares_root}")
        return

    download_host = os.getenv("DOWNLOAD_HOST")
    if not download_host:
        print("Error: DOWNLOAD_HOST environment variable not set.")
        return

    # Configuration for EOSC-ready endpoints
    PREVIEW_BASE = f"https://{download_host}/api/preview/"
    METADATA_BASE = f"https://{download_host}/api/metadata/"
    
    # Namespaces
    rs_ns = "http://www.openarchives.org/rs/terms/"
    sitemap_ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace('', sitemap_ns)
    ET.register_namespace('rs', rs_ns)

    # 2. Collect resources via "brute force" crawl
    resources = []
    for filename in os.listdir(dataset_shares_root):
        if filename.endswith(".json"):
            dataset_id = os.path.splitext(filename)[0]
            full_path = os.path.join(dataset_shares_root, filename)
            checksum_path = os.path.join(dataset_shares_root, dataset_id, "ro-crate-metadata.json.sha256")
            if not os.path.exists(checksum_path):
                print(f"Skipping {dataset_id}: checksum file missing: {checksum_path}")
                continue
            else:
                print(f"Processing {dataset_id}")
            # Get last modified time in ISO 8601 UTC
            mtime = os.path.getmtime(full_path)
            lastmod = datetime.datetime.fromtimestamp(mtime, tz=datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            resources.append({
                "loc": f"{PREVIEW_BASE}{dataset_id}",
                "metadata": f"{METADATA_BASE}{dataset_id}",
                "lastmod": lastmod
            })

    # 3. Build resourcelist.xml
    build_resourcesync_xml(resources, "resourcelist", os.path.join(dataset_shares_root, "resourcelist.xml"))
    
    # 4. Build changelist.xml (Using 'created' as default for brute force)
    build_resourcesync_xml(resources, "changelist", os.path.join(dataset_shares_root, "changelist.xml"), is_change=True)

    # 5. Build traditional sitemap.xml
    build_traditional_sitemap_xml(resources, os.path.join(dataset_shares_root, "sitemap.xml"))

    print(f"Processed {len(resources)} datasets. Done.")


if __name__ == "__main__":
    generate_resourcesync()
