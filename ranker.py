import json
import csv
import time
import heapq
import os
from datetime import datetime

JD = {
    "required_skills": [
        "python", "llm", "embeddings", "retrieval",
        "ranking", "machine learning", "production ai"
    ],
    "preferred_yoe": (5, 9),
    "title_keywords": ["ai", "ml", "data scientist", "nlp", "research", "engineer"],
    "history_keywords": ["llm", "production", "model", "pipeline", "embedding", "ranking", "retrieval", "transformer"]
}

def normalize_skill(skill_name):
    s = skill_name.lower().replace("-", " ").replace("_", " ")
    if "llm" in s or "large language" in s or "gpt" in s: return "llm"
    if "machine learning" in s or s == "ml": return "machine learning"
    if "production" in s and "ai" in s: return "production ai"
    if "retriev" in s: return "retrieval"
    if "embed" in s: return "embeddings"
    if "rank" in s: return "ranking"
    return s

def score_candidate(c):
    score = 0
    cand_skills = set()
    for s in c.get('skills', []):
        norm = normalize_skill(s['name'])
        cand_skills.add(norm)
        if s.get('proficiency') == 'advanced' and norm in JD['required_skills']:
            score += 1

    jd_skills = set(JD['required_skills'])
    matches = len(cand_skills & jd_skills)
    score += min(50, matches / len(jd_skills) * 50)

    yoe = c.get('profile', {}).get('years_of_experience', 0)
    if JD['preferred_yoe'][0] <= yoe <= JD['preferred_yoe'][1]:
        score += 20
    else:
        score += max(0, 20 - abs(yoe - 7) * 2.5)

    history_score = 0
    for job in c.get('career_history', []):
        title = job.get('title', '').lower()
        desc = job.get('description', '').lower()
        if any(k in title for k in JD['title_keywords']):
            history_score += 6
        if any(k in desc for k in JD['history_keywords']):
            history_score += 1.5
    score += min(15, history_score)

    edu_score = 0
    for edu in c.get('education', []):
        if edu.get('tier') in ['tier_1', 'tier_2']:
            edu_score += 4
        field = edu.get('field_of_study', '').lower()
        if any(k in field for k in ['computer', 'data', 'ai', 'machine', 'math', 'statistics']):
            edu_score += 3
    score += min(10, edu_score)

    sig = c.get('redrob_signals', {})
    if sig.get('open_to_work_flag'): score += 1
    if sig.get('github_activity_score', -1) > 5: score += 2
    if sig.get('skill_assessment_scores'): score += 2

    return round(score, 2)

def generate_reasoning(c):
    matched = []
    for s in c.get('skills', []):
        if normalize_skill(s['name']) in JD['required_skills']:
            matched.append(s['name'])
    reasons = []
    if matched: reasons.append(f"Strong match for {', '.join(matched[:4])}")
    yoe = c.get('profile', {}).get('years_of_experience', 0)
    reasons.append(f"{yoe} years experience")
    desc_all = ' '.join([j.get('description', '') for j in c.get('career_history', [])]).lower()
    if any(k in desc_all for k in ['production', 'deployed', 'pipeline', 'scale']):
        reasons.append("experience building production AI systems")
    if c.get('redrob_signals', {}).get('github_activity_score', -1) > 10:
        reasons.append("active GitHub profile")
    return '. '.join(reasons) + '.'

def process_1lakh(input_file='candidates.jsonl', output_file='submission.csv'):
    start = time.time()
    print(f"Start: {datetime.now()}")

    if not os.path.exists(input_file):
        print(f"ERROR: {input_file} not found")
        return

    top3 = []
    worst = None
    all_rows = []
    count = 0
    bad_lines = 0

    print("Processing JSONL file...")
    with open(input_file, 'r', encoding='utf-8') as infile:
        for line_num, line in enumerate(infile, 1):
            line = line.strip()
            if not line: continue
            try:
                c = json.loads(line)
                score = score_candidate(c)
                reasoning = generate_reasoning(c)
                name = c.get('profile', {}).get('anonymized_name', 'Unknown')
                cid = c.get('candidate_id', f'UNKNOWN_{count}')

                all_rows.append([cid, score, reasoning, name])

                if len(top3) < 3:
                    heapq.heappush(top3, (score, cid, name, reasoning))
                else:
                    heapq.heappushpop(top3, (score, cid, name, reasoning))

                if worst is None or score < worst[0]:
                    worst = (score, cid, name, reasoning)

                count += 1
                if count % 10000 == 0:
                    print(f"Processed {count}... {time.time() - start:.1f}s")

            except json.JSONDecodeError:
                bad_lines += 1
                if bad_lines < 5: print(f"Skipping bad JSON on line {line_num}")
                continue
            except Exception as e:
                print(f"Error on line {line_num}: {e}")
                continue

    if count == 0:
        print("ERROR: No valid candidates found")
        return

    print(f"Scored {count} candidates. Bad lines: {bad_lines}. Writing CSV...")
    all_rows.sort(key=lambda x: x[1], reverse=True)

    with open(output_file, 'w', newline='', encoding='utf-8') as outfile:
        writer = csv.writer(outfile)
        writer.writerow(['candidate_id', 'rank', 'score', 'reasoning'])
        for i, row in enumerate(all_rows, 1):
            writer.writerow([row[0], i, row[1], row[2]])

    top3_sorted = sorted(top3, reverse=True)
    print("\n=== RESULTS ===")
    print("TOP 3 CANDIDATES:")
    for i, (score, cid, name, reason) in enumerate(top3_sorted, 1):
        print(f"Rank {i}: {name} | {cid} | Score: {score}")
        print(f" Reasoning: {reason}\n")

    if worst:
        print(f"WORST CANDIDATE:")
        print(f"Rank {count}: {worst[2]} | {worst[1]} | Score: {worst[0]}")
        print(f" Reasoning: {worst[3]}")

    print(f"\nTotal time: {time.time() - start:.1f}s")
    print(f"Full CSV saved: {output_file}")

if __name__ == "__main__":
    process_1lakh('candidates.jsonl', 'submission.csv')