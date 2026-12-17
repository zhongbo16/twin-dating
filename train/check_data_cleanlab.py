#!/usr/bin/env python3
"""Data-quality check of the humanized training chats with cleanlab. Local only: nothing leaves this machine.

  python3 -m venv .venv-tools && .venv-tools/bin/pip install cleanlab scikit-learn pandas   # once (core cleanlab:
  # Datalab would need the extra `cleanlab[datalab]` dependencies, so near duplicates use TF-IDF cosine similarity)
  .venv-tools/bin/python train/check_data_cleanlab.py        # -> train/data/cleanlab_report.md

What it looks for (each result is a candidate for a person to read, not a verdict):
- near duplicates: lines repeated across chats, which the model would memorize as templates, and lines that sit
  in both the train and the valid split (they make validation loss look better than it is);
- voice mismatches: a message that doesn't sound like its speaker's texting style (dry, warm, energetic,
  thoughtful). The style classifier is cross-validated BY PERSONA, so it has to recognise a style from other
  people who share it, not memorise one person's words;
- turn mismatches: a message that doesn't read like its turn in the 10-step plan (cross-validated by chat);
- outliers: messages unlike the rest.
Facts (invented places, numbers, names) are not checked here; the runtime checker (check_twin) does that.
"""
import collections
import json
import os
import re
import sys

import numpy as np
import pandas as pd
from cleanlab.filter import find_label_issues
from cleanlab.outlier import OutOfDistribution
from cleanlab.rank import get_label_quality_scores
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline, make_union
from sklearn.preprocessing import Normalizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]
from build_dataset import is_valid  # noqa: E402
from curated import curated  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")
OUT = os.path.join(DATA, "cleanlab_report.md")
SEED = 7


def load():
    """One row per message, with the same train/valid split build_dataset.py uses (held-out personas)."""
    people, rows = curated(), []
    for name in sorted(f for f in os.listdir(DATA) if f.startswith("humanized_batch") and f.endswith(".json")):
        with open(os.path.join(DATA, name)) as f:
            chats = json.load(f)
        for c in chats:
            split = "valid" if is_valid(c) else "train"
            for i, m in enumerate(c["messages"]):
                uid = c["a"] if i % 2 == 0 else c["b"]  # CHAT_PLAN alternates speakers, the opener first
                p = people[uid]["prefs"]
                rows.append({"chat": c["id"], "turn": i + 1, "speaker": p["name"], "persona": uid,
                             "style": p["style"], "split": split, "text": (m if isinstance(m, str) else m["text"]).strip()})
    return pd.DataFrame(rows)


def cv_probs(pipe, texts, labels, groups, classes):
    """Out-of-fold predicted probabilities with columns in `classes` order."""
    y = np.array([classes.index(x) for x in labels])
    probs = cross_val_predict(pipe, texts, y, groups=groups, cv=GroupKFold(n_splits=5), method="predict_proba")
    return y, probs


def norm_sentence(s):
    return re.sub(r"[^a-z0-9' ]+", "", s.lower()).strip()


def main():
    df = load()
    texts = df["text"].tolist()

    # features for near duplicates and outliers: word + character n-grams (cosine space)
    tfidf = make_union(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1),
                       TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2))
    sparse = Normalizer().fit_transform(tfidf.fit_transform(texts))
    feats = make_pipeline(TruncatedSVD(n_components=128, random_state=SEED), Normalizer()).fit_transform(sparse)

    # voice: does it sound like a dry / warm / energetic / thoughtful texter? (case and punctuation kept)
    styles = sorted(df["style"].unique())
    style_pipe = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), lowercase=False, sublinear_tf=True, min_df=2),
        LogisticRegression(max_iter=3000, C=4.0, class_weight="balanced"))
    y_style, p_style = cv_probs(style_pipe, texts, df["style"], df["persona"], styles)

    # turn: does it read like its step in the plan?
    turns = list(range(1, 11))
    turn_pipe = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1),
                              LogisticRegression(max_iter=3000, C=4.0, class_weight="balanced"))
    y_turn, p_turn = cv_probs(turn_pipe, texts, df["turn"], df["chat"], turns)

    # cleanlab: label issues (confident learning) and quality scores, outlier scores
    style_flag = find_label_issues(y_style, p_style, filter_by="prune_by_noise_rate")
    style_score = get_label_quality_scores(y_style, p_style)
    turn_flag = find_label_issues(y_turn, p_turn, filter_by="prune_by_noise_rate")
    turn_score = get_label_quality_scores(y_turn, p_turn)
    ood = OutOfDistribution()
    out_score = ood.fit_score(features=feats)
    out_flag = out_score < np.quantile(out_score, 0.02)
    acc_style = float((p_style.argmax(1) == y_style).mean())
    acc_turn = float((p_turn.argmax(1) == y_turn).mean())

    # near duplicates: cosine similarity of the TF-IDF vectors, grouped transitively
    sim = (sparse @ sparse.T).toarray()
    np.fill_diagonal(sim, 0)
    DUP = 0.80
    parent = list(range(len(df)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, j in zip(*np.where(np.triu(sim) >= DUP)):
        parent[find(int(i))] = find(int(j))
    by_root = collections.defaultdict(list)
    for i in range(len(df)):
        by_root[find(i)].append(i)
    groups = sorted((g for g in by_root.values() if len(g) > 1), key=len, reverse=True)
    leaks = [g for g in groups if len({df.loc[j, "split"] for j in g}) > 1]
    n_dup = sum(len(g) for g in groups)

    # exact repeated sentences (not cleanlab: plain counting, to show the template phrases behind the groups)
    sent_counts = collections.Counter()
    sent_where = collections.defaultdict(set)
    for _, r in df.iterrows():
        for s in re.split(r"(?<=[.!?])\s+", r["text"]):
            k = norm_sentence(s)
            if len(k.split()) >= 3:
                sent_counts[k] += 1
                sent_where[k].add(r["chat"])
    repeated = [(k, c, len(sent_where[k])) for k, c in sent_counts.most_common() if c >= 4][:15]

    def row(i, extra=""):
        r = df.loc[i]
        return f"| {r['chat']} · msg {r['turn']} | {r['speaker']} ({r['style']}) | {extra}{r['text']} |"

    lines = ["# Cleanlab data check: humanized training chats", "",
             "Generated by `train/check_data_cleanlab.py` (cleanlab core: confident learning and out-of-distribution scores; local). Every item below is a candidate "
             "for a person to read, not a verdict.", "",
             "## Overview", "",
             "| | |", "|---|---|",
             f"| Messages / chats | {len(df)} / {df['chat'].nunique()} |",
             f"| Split | {int((df['split'] == 'train').sum())} train / {int((df['split'] == 'valid').sum())} valid messages |",
             f"| Style classifier accuracy (cross-validated by persona, chance 25%) | {acc_style:.0%} |",
             f"| Turn classifier accuracy (cross-validated by chat, chance 10%) | {acc_turn:.0%} |",
             f"| Voice mismatches flagged (cleanlab find_label_issues) | {int(style_flag.sum())} |",
             f"| Turn mismatches flagged (cleanlab find_label_issues) | {int(turn_flag.sum())} |",
             f"| Near-duplicate messages / groups (TF-IDF cosine ≥ {DUP}) | {n_dup} / {len(groups)} |",
             f"| Groups that cross train and valid | {len(leaks)} |",
             f"| Outliers flagged (cleanlab OutOfDistribution, lowest 2%) | {int(out_flag.sum())} |", ""]

    lines += ["", "## Repeated sentences (exact, 4 or more times)", "",
              "The template phrases the model is most likely to memorise.", "",
              "| sentence | times | chats |", "|---|---|---|"]
    lines += [f"| {k} | {c} | {w} |" for k, c, w in repeated]

    lines += ["", "## Near-duplicate groups (largest first)", ""]
    for g in groups[:12]:
        splits = sorted({df.loc[j, "split"] for j in g})
        lines += [f"**{len(g)} messages** · turns {sorted({int(df.loc[j, 'turn']) for j in g})} · splits {', '.join(splits)}", "",
                  "| where | speaker | text |", "|---|---|---|"]
        lines += [row(j) for j in g[:6]] + [""]

    lines += ["## Voice mismatches (worst first)", "",
              "Flagged when the classifier, trained on OTHER personas, says the line sounds like a different texting style.", "",
              "| where | speaker | text |", "|---|---|---|"]
    for i in sorted(np.where(style_flag)[0], key=lambda k: style_score[k])[:15]:
        pred = styles[int(p_style[i].argmax())]
        lines.append(row(i, f"*sounds {pred}* · "))

    lines += ["", "## Turn mismatches (worst first)", "",
              "Flagged when the line reads more like another step of the plan.", "",
              "| where | speaker | text |", "|---|---|---|"]
    for i in sorted(np.where(turn_flag)[0], key=lambda k: turn_score[k])[:15]:
        pred = turns[int(p_turn[i].argmax())]
        lines.append(row(i, f"*reads like msg {pred}* · "))

    lines += ["", "## Outliers (most unusual first)", "", "| where | speaker | text |", "|---|---|---|"]
    for i in sorted(np.where(out_flag)[0], key=lambda k: out_score[k])[:10]:
        lines.append(row(i))

    lines += ["", "## Caveats", "",
              "- 810 short messages is small for statistics; classifiers built on n-grams see wording, not meaning.",
              "- Voice mismatches near a style boundary (warm vs thoughtful) are often fine; dry lines that sound energetic are worth fixing.",
              "- Turn mismatches are expected where the plan itself overlaps (msg 4 and 5 both talk about pace)."]
    with open(OUT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:22]))
    print(f"\nreport: {OUT}")


if __name__ == "__main__":
    main()
