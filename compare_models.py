# Ask My Blog - Part 8, Step 3
# Read the models' answers side by side, from the saved evaluation runs

# No model is called here - it reads the results that evaluate.py saved so it costs nothing and can be run as often as you like.

# Run on the server, from the root of the repo:
#    python compare_models.py                # list the questions, numbered
#    python compare_models.py 3              # every model's answer to question 3

import glob
import json
import sys

RUNS = {
    "Command A": "model-command-a",
    "Llama 3.3 70B": "model-llama-3.3",
    "Llama 4 Scout": "model-llama-4-scout",
}

def latest(label):
    files = sorted(glob.glob(f"data/eval/*-{label}.json"))
    if not files:
        sys.exit(f"No saved run called '{label}' - run evaluate.py with --label {label} first")
    return json.load(open(files[-1]))

def main():
    results = {name: latest(label) for name, label in RUNS.items()}
    questions = [r["question"] for r in next(iter(results.values()))]

    if len(sys.argv) < 2:
        for n, q in enumerate(questions, 1):
            print(f"  {n:>2}. {q}")
        print("\nShow one:  python compare_models.py <number>")
        return

    n = int(sys.argv[1])
    print(f"\nQ{n}: {questions[n - 1]}")
    for name, rows in results.items():
        r = rows[n - 1]
        verdict = "PASS" if r["correct"] else "FAIL"
        print(f"\n{'=' * 70}\n{name}  -  {verdict}, {r['writing_seconds']}s, "
              f"{r['chars_received']:,} characters\n{'=' * 70}")
        print(r["answer"])
    print()

if __name__ == "__main__":
    main()