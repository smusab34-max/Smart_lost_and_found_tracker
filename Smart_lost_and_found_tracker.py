import csv, hashlib, json, os, shutil
from datetime import date

FILE = "data.json"
KEYS = ["id", "type", "name", "category", "area", "date", "info", "secret", "phone", "photo", "status"]
CATS = ["Electronics", "Wallet/Bag", "Keys", "Documents", "Clothing", "Other"]
SKIP = {"a", "the", "my", "black", "white", "blue", "red", "green", "brown", "small", "big", "new", "old"}


def load():
    if not os.path.exists(FILE):
        return {"password": "", "last_id": 100, "items": []}
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        raise SystemExit("data.json is damaged. Rename it and run again.")


def save():
    with open(FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2)
    os.replace(FILE + ".tmp", FILE)


def ask(msg, old="", need=True):
    while True:
        value = input(f"{msg}{f' [{old}]' if old else ''}: ").strip() or old
        if value or not need:
            return value
        print("Required!")


def check(msg, old, rule, error):
    while True:
        value = ask(msg, old)
        if rule(value):
            return value
        print(error)


def valid_date(text):
    try:
        return date.fromisoformat(text).isoformat() == text and text <= date.today().isoformat()
    except ValueError:
        return False


def admin():
    text = input("Admin password: ")
    code = hashlib.sha256(text.encode()).hexdigest()
    if not db["password"]:
        if len(text) < 6 or text != input("Type again: "):
            print("Use 6+ characters and type the same password.")
            return False
        db["password"] = code
        save()
    if code != db["password"]:
        print("Wrong password!")
        return False
    return True


def fill(item):
    item["name"] = ask("Item name", item["name"])
    for n, c in enumerate(CATS, 1):
        print(n, c)
    old = str(CATS.index(item["category"]) + 1) if item["category"] else ""
    number = check("Category number", old, lambda x: x in [str(n) for n in range(1, 7)], "Choose 1-6")
    item["category"] = CATS[int(number) - 1]
    item["area"] = ask(f"{item['type']} area", item["area"])
    item["date"] = check("Date (YYYY-MM-DD)", item["date"] or date.today().isoformat(), valid_date, "Wrong date!")
    item["info"] = ask("Colour/brand (optional)", item["info"], False)
    if item["type"] == "Found":
        item["secret"] = ask("Secret proof detail", item["secret"])
    item["phone"] = check("10 digit mobile number", item["phone"],
                          lambda x: len(x) == 10 and x.isdecimal(), "Wrong number!")
    path = ask("Photo path (optional, Enter to skip)", need=False)
    if path:
        ext = os.path.splitext(path)[1].lower()
        if os.path.isfile(path) and ext in (".jpg", ".jpeg", ".png"):
            os.makedirs("photos", exist_ok=True)
            item["photo"] = f"photos/{item['id']}{ext}"
            if os.path.abspath(path) != os.path.abspath(item["photo"]):
                shutil.copy(path, item["photo"])
        else:
            print("Photo not added.")


def show(items):
    for i in items:
        print(f"\nID {i['id']} | {i['name']} ({i['category']}) | {i['status']}")
        print(f"{i['type']} area: {i['area']} | Date: {i['date']}")
        print(f"Info: {i['info'] or '-'} | Phone: ******{i['phone'][-4:]} | Photo: {i['photo'] or '-'}")
    if not items:
        print("No items found.")


def words(text):
    return set(text.lower().split())


def tags(name):
    w = [x for x in name.lower().replace("-", " ").split() if x not in SKIP]
    return {t.rstrip("s") for t in w + [x + y for x, y in zip(w, w[1:])]}


def is_match(a, b):
    return (a["status"] == "Lost" and b["status"] == "Found"
            and a["category"] == b["category"]
            and bool(tags(a["name"]) & tags(b["name"])))


def score(pair):
    a, b = pair
    return ((words(a["area"]) == words(b["area"])) * 3
            + len(words(a["info"]) & words(b["info"]))
            - (b["date"] < a["date"]) * 3)


def matches():
    pairs = [(a, b) for a in db["items"] for b in db["items"] if is_match(a, b)]
    return sorted(pairs, key=score, reverse=True)


def show_matches(pairs):
    for a, b in pairs:
        print(f"\n--- Possible match: {a['id']} and {b['id']} ---")
        show([a, b])
    if not pairs:
        print("No matches.")


def add(kind):
    db["last_id"] += 1
    item = dict.fromkeys(KEYS, "")
    item.update(id=str(db["last_id"]), type=kind, status=kind)
    fill(item)
    db["items"].append(item)
    save()
    print("Saved with ID", item["id"])
    show_matches([p for p in matches() if item in p])


def find(msg="Item ID"):
    key = ask(msg)
    for i in db["items"]:
        if i["id"] == key:
            return i
    print("ID not found.")


def verify():
    a, b = find("Lost ID"), find("Found ID")
    if not a or not b or not is_match(a, b):
        print("Not a match.")
        return
    print("Secret (do not read aloud):", b["secret"])
    if ask("Claimant described it correctly? (yes/no)").lower() == "yes":
        print("Owner:", a["phone"], "| Finder:", b["phone"])
        if ask("Item returned? (yes/no)").lower() == "yes":
            a["status"] = b["status"] = "Recovered"
            save()


def manage(choice):
    item = find()
    if not item:
        return
    if choice == "8":
        fill(item)
    elif ask("Are you sure? (yes/no)").lower() != "yes":
        return
    elif choice == "9":
        item["status"] = "Recovered"
    else:
        db["items"].remove(item)
        if item["photo"] and os.path.exists(item["photo"]):
            os.remove(item["photo"])
    save()
    print("Done.")


def export():
    with open("export.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        keys = [k for k in KEYS if k != "secret"]
        writer.writerow(keys)
        for i in db["items"]:
            writer.writerow("'" + i[k] if i[k].startswith(("=", "+", "-", "@")) else i[k] for k in keys)
    print("Saved export.csv")


MENU = """
1 Add lost     2 Add found
3 View lost    4 View found
5 Matches      6 Search
7 Verify claim 8 Edit
9 Recovered    10 Delete
11 Export CSV  0 Exit"""


def main():
    while True:
        print(MENU)
        c = input("Choose: ").strip()
        if c == "0":
            break
        elif c in ("1", "2"):
            add("Lost" if c == "1" else "Found")
        elif c in ("3", "4"):
            show([i for i in db["items"] if i["status"] == ("Lost" if c == "3" else "Found")])
        elif c == "5":
            show_matches(matches())
        elif c == "6":
            q = ask("Name, category or area").lower()
            show([i for i in db["items"] if q in f"{i['name']}|{i['category']}|{i['area']}".lower()])
        elif c in ("7", "8", "9", "10", "11"):
            if admin():
                if c == "7":
                    verify()
                elif c == "11":
                    export()
                else:
                    manage(c)
        else:
            print("Wrong choice!")


if __name__ == "__main__":
    db = load()
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nClosed.")
    except OSError as e:
        print("File error:", e)
