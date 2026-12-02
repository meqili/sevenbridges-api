import sevenbridges as sbg
import argparse
import pandas as pd
import os

# Argument Parsing ------------
usage = '''
Run split-family-joint-vcf on Cavatica for each family VCF.
Example:
    python run_split_family_joint_vcf.py --vcf_folder_id FOLDER_ID  ped_file       # create tasks as drafts (check first)
    python run_split_family_joint_vcf.py --vcf_folder_id FOLDER_ID  ped_file --run    # create and run tasks
'''
parser = argparse.ArgumentParser(description='Extract the proband VCF from family joint VCFs.', usage=usage)
parser.add_argument('--run', action='store_true', help='Include to run the task')
parser.add_argument('--vcf_folder_id', required=True, help='ID of the folder where the vcf files are located')
parser.add_argument('ped_file', help='The family ped file')
args = parser.parse_args()

# Authentication and Configuration ------------------
TOKEN = os.environ.get("SBG_API_TOKEN")
if not TOKEN:
    raise ValueError("❌ SBG_API_TOKEN environment variable not set.")
api = sbg.Api(url="https://cavatica-api.sbgenomics.com/v2", token=TOKEN)


project_id = 'yiran/variant-workbench-testing'
app = 'yiran/variant-workbench-testing/split-family-joint-vcf'

# Families to run (FM IDs not run yet); set to None to run every family in the PED file
fm_ids_to_run = None
# fm_ids_to_run = ['FM_0127619N', 'FM_02DJ7ZBV', ...]

# ------------------ PED file -> one proband per family ------------------
# PED columns: family, sample, father, mother, sex (1=male, 2=female),
# phenotype (1=unaffected, 2=affected). Rename below if your column names differ.
ped = pd.read_csv(
    args.ped_file,dtype=str,
)
ped.columns = ['family_id', 'sample_id', 'father_id', 'mother_id', 'sex', 'phenotype']

# Proband = affected child with at least one parent listed
probands = ped[
    (ped['phenotype'] == '2') &
    ((ped['father_id'] != '0') | (ped['mother_id'] != '0'))
]

# Each family must have exactly one proband; report the rest and leave them out
n_per_family = probands.groupby('family_id')['sample_id'].nunique()
bad_families = n_per_family[n_per_family != 1].index.tolist()
no_proband = sorted(set(ped['family_id']) - set(probands['family_id']))
if bad_families:
    print(f"⚠️ More than one proband, skipped: {bad_families}")
if no_proband:
    print(f"⚠️ No proband found, skipped: {no_proband}")

proband_by_family = (
    probands[~probands['family_id'].isin(bad_families)]
    .set_index('family_id')['sample_id']
    .to_dict()
)
print(f"Probands found for {len(proband_by_family)} families")

# ------------------ Create tasks ------------------
n_created = 0
for item in list(api.files.query(parent=args.vcf_folder_id).all()):
    if item.is_folder() or not item.name.endswith('.vcf.gz'):
        continue

    fm_id = (item.metadata or {}).get('Kids First Family ID')
    if fm_id not in proband_by_family:
        continue
    if fm_ids_to_run is not None and fm_id not in fm_ids_to_run:
        continue

    bs_id = proband_by_family[fm_id]
    inputs = {
        'family_joint_vcf': api.files.get(item.id),
        'proband_id': bs_id,
        'family_id': fm_id,
    }
    name = f'split-family-joint-vcf run - {fm_id}'

    try:
        api.tasks.create(name=name, project=project_id, app=app, inputs=inputs, run=args.run)
        status = 'running' if args.run else 'draft'
        print(f'✅ Task created ({status}) for {fm_id} – proband {bs_id}')
        n_created += 1
    except sbg.SbgError as e:
        print(f'❌ Unable to create task for {fm_id}. Error: {str(e)}')

print(f'🏁 Done. Tasks created: {n_created}')
