# 🧩 Dataset Feature Framework

Generate image features (blur, low-resolution, low-light, overexposed, noise,
compression) across an image dataset — and clean up folder/image names — with
**one command each** and **one file to edit for all names**.

- Rename the dataset → `python rename.py …`
- Generate features → `python run.py …`
- Trace a result back to its original → `python trace.py …`

---

## 📁 Files you must have (in the traversal root)

Put every file below **flat in your project root**, except the `features/`
subfolder. Check with `ls *.py features/*.py`.

```
your_project/                 ← the traversal root
│
├── config.py                 ← settings (INPUT / OUTPUT / behavior)
├── rename_map.py             ← ⭐ THE ONE FILE FOR ALL NAMES
│
├── run.py                    ← run features (one command)
├── rename.py                 ← rename folders + images (one command)
├── trace.py                  ← find a generated image's original
│
├── image_utils.py            ← naming + image load/save (engine)
├── dataset_processor.py      ← the traversal engine
├── feature_base.py           ← feature runner + progress/ETA (engine)
├── rename_folders.py         ← folder-rename engine
├── rename_images.py          ← image-renumber engine
├── location_map.py           ← code map for “coded” names (engine)
├── build_location_map.py     ← (optional) build the map by hand
│
├── requirements.txt          ← dependencies
│
└── features/                 ← one file per feature (the algorithms)
    ├── __init__.py
    ├── blur.py
    ├── low_resolution.py
    ├── low_light.py
    ├── overexposed.py
    ├── noise.py
    └── compression.py
```

Install once: `pip install -r requirements.txt`

---

## ⚡ Quick start

```bash
# 1) (optional) clean up names — in place OR to a copy
python rename.py --in-place                      # preview
python rename.py --in-place --apply              # apply

# 2) generate features (auto-builds the name map, shows ETA)
python run.py blurry
python run.py --all

# 3) trace a flagged image back to its original
python trace.py L00042_blurry_gaussian_000123.webp
```

---

## 🎯 “I want to change X — where do I go?”

| I want to change… | Open this file | What to edit |
|---|---|---|
| **Where the dataset is** (input) | `config.py` | `INPUT_ROOT` |
| **Where output goes** (in place vs a copy) | `config.py` | `OUTPUT_ROOT` (`None` = in place) |
| **Any folder name** (category, item, profile, irregular) | `rename_map.py` | the matching map |
| **A feature name / feature type name** | `rename_map.py` | `FEATURES` / `FEATURE_TYPES` |
| **How output files are named** | `config.py` | `NAMING_MODE` |
| **Skip-vs-overwrite existing outputs** | `config.py` | `SKIP_EXISTING` |
| **Image quality of outputs** | `config.py` | `SAVE_QUALITY` |
| **A feature’s strength** (blur amount, sizes, etc.) | `features/<name>.py` | the params at the top |
| **Add a brand-new feature** | `features/` + `run.py` | new file + registry line |

Rule of thumb: **names → `rename_map.py`; input/output/behavior → `config.py`;
an algorithm → its `features/*.py`.** Everything else is engine — leave it.

---

## 📂 Input & Output (the two you’ll touch most)

Both live in **`config.py`**:

```python
# WHERE THE DATA IS (input):
INPUT_ROOT = Path("/home/mk/project/dataset/AI/test/category")

# WHERE OUTPUT GOES:
OUTPUT_ROOT = None          # None = write features INSIDE the dataset (in place)
# OUTPUT_ROOT = Path("/home/mk/Desktop/features_out")   # or mirror to a new place
```

You can also override per run without editing the file:
`python run.py blurry --input /path/category --output /path/out`.

---

## 🗂️ Every file explained

### ⭐ Files you edit

**`rename_map.py` — the single source of truth for all names**
- **Contains:** editable maps for every name — `CATEGORY`, `MULTI_CATEGORY`,
  `SUBCATEGORY`, `MULTI_SUBCATEGORY`, `ITEM`, `PROFILE`, `STYLE`, `FEATURES`,
  `FEATURE_TYPES` — plus the automatic clean-up rules.
- **Serves:** the one place all names come from. Both the rename tools **and**
  `config.py` read from here, so there’s no second copy anywhere.
- **Go here when:** you want to rename anything — a category, a profile
  (`Busy → busy_bg`), a feature, a type. Change the right side of `"old": "new"`.

**`config.py` — settings (input / output / behavior)**
- **Contains:** `INPUT_ROOT`, `OUTPUT_ROOT`, image extensions, `ITEM_PREFIXES`,
  `NAMING_MODE`, `SKIP_EXISTING`, `SAVE_QUALITY`, code/id sizes. It **reads all
  names from `rename_map.py`** (it doesn’t define them).
- **Serves:** all input/output paths and run behavior.
- **Go here when:** you move the dataset (input), change where output is written,
  switch naming style, or toggle skip/quality.

**`features/<name>.py` — one algorithm per feature**
- **Contains:** a small class (e.g. `BlurFeature`) with tunable parameters at the
  top and one `transform()` method (the actual image math).
- **Serves:** the image processing for that feature only.
- **Go here when:** you want a feature stronger/weaker (blur radius, resize sizes,
  brightness, noise level, JPEG quality), or to add a new feature.

**`run.py` — the feature command + registry**
- **Contains:** the CLI and `FEATURE_REGISTRY` (feature name → its class). Also
  auto-builds the name map when needed.
- **Serves:** running features; picking which features exist.
- **Go here when:** you add a new feature (one line in the registry). Otherwise you
  just *run* it, you don’t edit it.

### 🔧 Files that just work (don’t edit)

| File | What it contains | What it serves |
|---|---|---|
| `dataset_processor.py` | the traversal engine — walks the tree, finds `Iconic`/`Natural`, works out category/subcategory/item/source, emits one task per image | discovering **what** to process (never writes) |
| `feature_base.py` | the shared runner — loops images, skips done ones, saves outputs, prints **progress + ETA** | running any feature end to end |
| `image_utils.py` | name builders (coded / traceable / default), image load & save, PIL↔NumPy | naming and reading/writing image files |
| `location_map.py` | builds/reads the `L00042` ↔ folder and `000432` ↔ image map | “coded” names + tracing |
| `rename.py` | one command that runs folder-rename then image-renumber | the whole rename job |
| `rename_folders.py` | folder renaming (copy mode and in-place mode) | step 1 of renaming |
| `rename_images.py` | renumbering images `1..N` per folder | step 2 of renaming |
| `trace.py` | decodes a generated name back to its original file | debugging a bad evaluation |
| `build_location_map.py` | optional manual map build (run.py does it automatically) | rebuilding the map by hand |
| `features/__init__.py` | marks `features/` as a package | lets `run.py` import the features |

---

## 🌳 How the traversal works

The engine (`dataset_processor.py`) walks your tree and only cares about the
fixed style folders. Everything else is discovered:

```
category/                          ← INPUT_ROOT
 └─ <Category>/                     ← discovered (e.g. Jewelry)
     └─ <Subcategory>/              ← discovered (e.g. Rings)
         └─ <Item-N>/               ← discovered
             └─ <Profile>/          ← discovered (Busy/Clear/Fake/…)
                 └─ Iconic | Natural ← FIXED — images live here
```

For each `Iconic`/`Natural` folder it collects the images, and all profiles that
feed the same item are **merged** into one output folder per style:

```
<Item-N>/Iconic/<feature>/<type>/   ← generated images land here
```

Irregular folders that hold `Iconic`/`Natural` directly (`multiple_ Jewelry`,
`Multiple_rings`, `Multiple categories`) are handled automatically — they become
their own item. Generated folders are always skipped, so re-runs never reprocess
output.

---

## 🏷️ Output naming (set in `config.py` → `NAMING_MODE`)

| Mode | Example filename | Needs the map? |
|---|---|---|
| `coded` *(default)* | `L00042_blurry_gaussian_000123.webp` | yes (auto-built) |
| `traceable` | `Jewelry_Rings_Item-1_Clear_Iconic_1__blurry_gaussian.webp` | no |
| `default` | `Jewelry_Rings_Item-1_Clear_blurry_gaussian_1.webp` | no |

In `coded` mode, `run.py` builds `location_map.json` for you the first time.
Rebuild it after changing originals with `python run.py <feature> --rebuild-map`.

---

## ✅ Everyday cheat-sheet

```bash
# rename (clean names) — pick ONE mode
python rename.py --in-place --apply
python rename.py --output /home/mk/Desktop/renamed --apply

# generate
python run.py blurry            # one feature (auto map + ETA)
python run.py --all             # all features
python run.py blurry --dry-run  # preview counts, write nothing
python run.py --list            # list features

# trace a flagged image
python trace.py <generated_name>
```

**One file for names → `rename_map.py`. Input/output/behavior → `config.py`.
Then run one command.**
