import argparse
import os

# Argument Parsing ------------
usage = '''
Add a tag to files whose name contains a Kids First biospecimen ID.
Example:
    python add_tag.py --parent_folder_id FOLDER_ID --tag TAG bs_ids.list
    python add_tag.py --parent_folder_id FOLDER_ID --tag TAG --run bs_ids.list
'''
parser = argparse.ArgumentParser(description='Tag files by biospecimen ID in file name.', usage=usage)
parser.add_argument('--parent_folder_id', required=True, help='ID of the parent folder to search')
parser.add_argument('--tag', required=True, help='Tag to add to matching files')
parser.add_argument('list_file', help='File containing one biospecimen ID per line')
parser.add_argument('--run', action='store_true', help='Include to actually add the tags')
args = parser.parse_args()

# Authentication and Configuration ------------------
import sevenbridges as sbg

TOKEN = os.environ.get("SBG_API_TOKEN")
if not TOKEN:
    raise ValueError("❌ SBG_API_TOKEN environment variable not set.")
api = sbg.Api(url="https://cavatica-api.sbgenomics.com/v2", token=TOKEN)

# Read BS IDs: remove spaces and empty lines
with open(args.list_file) as f:
    bs_ids = [line.strip() for line in f if line.strip()]
print(f"{len(bs_ids)} BS IDs in list")

# Match files whose name contains any BS ID
n_matched, n_tagged = 0, 0
found_ids = set()
for item in api.files.query(parent=args.parent_folder_id).all():
    if item.is_folder():
        continue
    hits = [bs for bs in bs_ids if bs in item.name]
    if not hits:
        continue

    n_matched += 1
    found_ids.update(hits)
    current_tags = item.tags or []
    if args.tag in current_tags:
        continue

    if args.run:
        item.tags = current_tags + [args.tag]
        item.save()
        print(f"✅ Tagged: {item.name}")
    else:
        print(f"[dry run] Would tag: {item.name}")
    n_tagged += 1

missing = sorted(set(bs_ids) - found_ids)
print(f"🏁 Files matched: {n_matched}, newly tagged: {n_tagged}")
if missing:
    print(f"⚠️ No file found for {len(missing)} BS IDs: {missing}")
