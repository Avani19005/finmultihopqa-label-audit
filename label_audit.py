"""
label_audit.py - finds answers that give a number the wrong name.

Example: the answer says "revenue was $8,208 million", but the table that
contains 8,208 never mentions revenue or sales anywhere. That is suspicious.

Usage
  python label_audit.py final_master_dataset.json           # the 555-question version
  python label_audit.py hf:domyn/FinMultiHopQA              # the 15,600-question version
Output: a short summary on screen and flags.csv for manual review.
No LLM and no API key needed.
"""
import csv, json, re, sys

# metric name -> words that must appear in the evidence for that name to be believable
METRICS = {
    "revenue": r"revenues?|sales",
    "net income": r"net (?:income|earnings|loss|\(loss\))|net \(?loss\)? ?income|(?:income|earnings|profit)\b",
    "operating income": r"operating (?:income|profit|loss|earnings|margin)|income from operations|\bOCI\b|earnings|profit",
}
CLAIM = {"revenue": r"revenues?", "net income": r"net income|net loss", "operating income": r"operating income"}
NUM = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")


def load(src):
    """Return rows in one common shape: id, question, answer, hops[]."""
    if src.startswith("hf:"):
        from datasets import load_dataset
        for r in load_dataset(src[3:], split="test"):
            yield {"id": r["id"], "question": r["question"], "answer": r["answer"], "hops": r["hops"]}
    else:
        for q in json.load(open(src, encoding="utf-8"))["questions"]:
            hops = [v for k, v in sorted(q["path_data"].items()) if k.startswith("hop_")]
            yield {"id": q["question_id"], "question": q["question"], "answer": q["answer"], "hops": hops}


def is_table(text):
    return bool(re.search(r"^\s*\|.*-{3,}.*\|\s*$", text, re.M))


def has_caption(text):
    """True if there is any text outside the table rows."""
    return any(l.strip() and not l.strip().startswith("|") for l in text.splitlines())


def claims(answer):
    """Yield (metric, number) when a $ number sits next to a metric name in the same clause."""
    for clause in re.split(r"(?<=[a-z)%])[.;]\s|, (?:while|whereas|and the)\b", answer):
        names = [(m.start(), k) for k, p in CLAIM.items() for m in re.finditer(p, clause, re.I)]
        for n in NUM.finditer(clause):
            if names:
                dist, metric = min((abs(pos - n.start()), k) for pos, k in names)
                if dist <= 70:
                    yield metric, n.group(1).rstrip(",")


def contains(text, number):
    """Is this number in the text? "1.551" (billion) also matches "1,551" (millions)."""
    forms = [number]
    if re.fullmatch(r"\d+\.\d{3}", number):
        forms.append(f"{round(float(number) * 1000):,}")
    return any(_has(text, f) for f in forms)


def _has(text, number):
    return re.search(r"(?<![\d.,])" + re.escape(number) + r"(?![\d]|,\d|\.\d)", text) is not None


def audit(row):
    """Flag a claim if the number is in the evidence but the metric name is not."""
    found = {}
    for metric, number in claims(row["answer"]):
        homes = [h for h in row["hops"] if contains(h["chunk_text"] or "", number)]
        if homes and not any(re.search(METRICS[metric], h["chunk_text"], re.I) for h in homes):
            found[(metric, number)] = homes[0]
    return found


def main(src):
    rows = list(load(src))
    tables = bare = 0
    flags = []
    for r in rows:
        for h in r["hops"]:
            t = h["chunk_text"] or ""
            if is_table(t):
                tables += 1
                bare += not has_caption(t)
        hit = audit(r)
        if hit:
            h = next(iter(hit.values()))
            flags.append([r["id"], "; ".join(f"{m} = ${n}" for m, n in hit), h["source_file"], h["page_id"],
                          r["question"], r["answer"], h["chunk_text"]])
    with open("flags.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "suspicious_claim", "source_file", "page", "question", "answer", "evidence"])
        w.writerows(flags)
    print(f"questions checked        {len(rows)}")
    print(f"table chunks             {tables}")
    print(f"tables with no caption   {bare}")
    print(f"questions flagged        {len(flags)}  -> flags.csv (review each one by hand)")
    print("flagged ids:", [f[0] for f in flags][:60])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "final_master_dataset.json")
