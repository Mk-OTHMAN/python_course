import os
import cv2
import hashlib
import random
from icrawler.builtin import BingImageCrawler

# ================= CONFIG =================

BASE_PATH = "dataset"
OBJECT = "smartphone"
FEATURE = "clear"

SUB_FEATURES = ["irrelevant", "multiple_object", "natural", "icon"]

TARGET_COUNT = 50

SYNONYMS = ["smartphone", "mobile phone", "cell phone"]


# ================= QUERY =================

def shuffle_queries(queries):
    random.shuffle(queries)
    return queries


def expand_queries(queries):
    expanded = []
    for q in queries:
        for syn in SYNONYMS:
            expanded.append(q.replace("smartphone", syn))
    return expanded


def generate_queries(obj, sub):
    base = obj.replace("_", " ")

    QUERY_BANK = {
        "icon": [
            f"{base} advertisement product photo dramatic lighting",
            f"{base} brand marketing image",
            f"{base} studio lighting gradient background",
            f"{base} commercial product shot"
        ],
        "natural": [
            f"{base} in hand real life photo",
            f"{base} on table real environment",
            f"{base} everyday usage scene",
            f"{base} real world background"
        ],
        "multiple_object": [
            f"multiple {base}s side by side",
            f"{base} comparison multiple devices",
            f"group of {base}s",
            f"several {base}s together"
        ],
        "irrelevant": [
            f"{base} toy fake plastic",
            f"{base} case only no phone",
            f"{base} accessories without phone",
            f"tablet instead of {base}"
        ]
    }

    queries = QUERY_BANK[sub]
    queries = expand_queries(queries)
    queries = shuffle_queries(queries)

    return queries


# ================= DUPLICATE =================

def get_hash(file_path):
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def remove_duplicates(folder):
    hashes = {}
    for file in os.listdir(folder):
        path = os.path.join(folder, file)
        try:
            h = get_hash(path)
            if h in hashes:
                os.remove(path)
            else:
                hashes[h] = path
        except:
            pass


# ================= VALIDATION =================

def is_valid_image(path):
    try:
        img = cv2.imread(path)
        if img is None:
            return False

        h, w = img.shape[:2]
        if w < 300 or h < 300:
            return False

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        blur = cv2.Laplacian(gray, cv2.CV_64F).var()

        return blur > 50
    except:
        return False


def clean_invalid(folder):
    for file in os.listdir(folder):
        path = os.path.join(folder, file)
        if not is_valid_image(path):
            try:
                os.remove(path)
            except:
                pass


# ================= SCORING =================

def score_image(img, sub):
    score = 0

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    if blur > 80:
        score += 30

    edges = cv2.Canny(gray, 100, 200)
    density = edges.mean()

    if sub == "natural" and density > 30:
        score += 50

    elif sub == "icon" and img.std() > 60:
        score += 50

    return score


def rank_images(folder, sub):
    scored = []

    for file in os.listdir(folder):
        path = os.path.join(folder, file)
        img = cv2.imread(path)

        if img is None:
            continue

        score = score_image(img, sub)
        scored.append((score, path))

    scored.sort(reverse=True)

    return [p for _, p in scored]


# ================= DOWNLOAD =================

def download_until_target(queries, folder):
    crawler = BingImageCrawler(storage={'root_dir': folder})

    max_rounds = 10
    rounds = 0

    while True:
        rounds += 1

        if rounds > max_rounds:
            print("⚠ Stopped: not enough valid images.")
            break

        files = sorted(os.listdir(folder))
        current = len(files)

        if current >= TARGET_COUNT:
            if current > TARGET_COUNT:
                for f in files[TARGET_COUNT:]:
                    os.remove(os.path.join(folder, f))
            break

        needed = TARGET_COUNT - current

        # 🔥 shuffle every round
        random.shuffle(queries)

        # 🔥 random batch size (diversity)
        batch_size = random.randint(5, 15)

        print(f"\n🔄 Round {rounds} | Need {needed}")

        for q in queries:
            try:
                print(f"Query: {q}")
                crawler.crawl(keyword=q, max_num=batch_size)
            except Exception as e:
                print(f"⚠ Error: {e}")
                continue

        remove_duplicates(folder)
        clean_invalid(folder)

        print(f"Current count: {len(os.listdir(folder))}")


# ================= REVIEW =================

def review_images(folder, sub):
    files = rank_images(folder, sub)
    index = 0

    while index < len(files):
        path = files[index]

        img = cv2.imread(path)
        if img is None:
            index += 1
            continue

        cv2.imshow("D=Delete | S=Keep | Q=Quit", img)
        key = cv2.waitKey(0)

        if key == ord('d'):
            os.remove(path)
            print("❌ Deleted")
        elif key == ord('s'):
            index += 1
        elif key == ord('q'):
            break

    cv2.destroyAllWindows()


# ================= MAIN =================

def process_step(obj, feature, sub):
    folder = os.path.join(BASE_PATH, obj, feature, sub)
    os.makedirs(folder, exist_ok=True)

    print(f"\n=== {obj} → {feature} → {sub} ===")

    queries = generate_queries(obj, sub)

    download_until_target(queries, folder)

    print("\n🔍 Review best images first...")
    review_images(folder, sub)

    print(f"\n✅ Final count: {len(os.listdir(folder))}")


def main():
    for sub in SUB_FEATURES:
        process_step(OBJECT, FEATURE, sub)

        input("\n⏸ Press ENTER to continue...")

    print("\n🎉 Done!")


if __name__ == "__main__":
    main()