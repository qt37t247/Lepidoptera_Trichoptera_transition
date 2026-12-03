import subprocess
import pandas as pd

ORDERS = {"Lepidoptera": "7088", "Trichoptera": "30263"}

GENOME_FIELDS = ("organism-tax-id,accession,organism-name,assminfo-name,"
                 "assminfo-level,assmstats-contig-n50,annotinfo-provider,"
                 "annotinfo-release-date")
TAX_FIELDS = "tax-id,family-name"


def run(cmd):
    """Run a command and stop with a clear message if it fails."""
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{result.stderr}")
    return result.stdout


for name, taxid in ORDERS.items():
    print(f"Downloading annotated genome list for {name}...")

    # 1. Annotated genome reports (JSON lines), then convert to TSV
    with open(f"{name}_genomes.jsonl", "w", encoding="utf-8") as f:
        f.write(run(["datasets", "summary", "genome", "taxon", taxid,
                   "--reference", "--as-json-lines"]))
    with open(f"{name}_genomes.tsv", "w", encoding="utf-8") as f:
        f.write(run(["dataformat", "tsv", "genome",
                     "--inputfile", f"{name}_genomes.jsonl",
                     "--fields", GENOME_FIELDS]))

    genomes = pd.read_csv(f"{name}_genomes.tsv", sep="\t", dtype=str)
    genomes = genomes.rename(columns={genomes.columns[0]: "TaxID"})

    # 2. Look up family for each unique species taxid
    genomes["TaxID"].drop_duplicates().to_csv(
        f"{name}_taxids.txt", index=False, header=False)
    with open(f"{name}_taxonomy.jsonl", "w", encoding="utf-8") as f:
        f.write(run(["datasets", "summary", "taxonomy", "taxon",
                     "--inputfile", f"{name}_taxids.txt", "--as-json-lines"]))
    with open(f"{name}_taxonomy.tsv", "w", encoding="utf-8") as f:
        f.write(run(["dataformat", "tsv", "taxonomy",
                     "--inputfile", f"{name}_taxonomy.jsonl",
                     "--fields", TAX_FIELDS]))

    tax = pd.read_csv(f"{name}_taxonomy.tsv", sep="\t", dtype=str)
    tax.columns = ["TaxID", "Family"]

    # 3. Join, put Family first, sort, and save (CSV opens in Excel)
    out = genomes.merge(tax, on="TaxID", how="left")
    out[["Family"]] = out[["Family"]].fillna("NA")
    cols = ["Family"] + [c for c in out.columns
                                        if c not in ("Family")]
    out = out[cols].sort_values(["Family", cols[3]])
    out.to_csv(f"{name}_with_family.csv", index=False)

    print(f"  {len(out)} assemblies, {out['TaxID'].nunique()} species, "
          f"{out['Family'].nunique()} families -> {name}_with_family.csv")