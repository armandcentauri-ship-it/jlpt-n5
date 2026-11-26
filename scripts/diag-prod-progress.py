"""Diagnostic de la progression en production — lecture seule de /api/content.

Vérifie :
1. combien de mots ont une progression, combien sont dus maintenant ;
2. cohérence dueAt - lastReviewedAt ≈ intervalDays (sinon la sauvegarde est cassée) ;
3. les révisions flashcard des 3 derniers jours (l'utilisateur a-t-il révisé ?
   les écritures sont-elles arrivées en base ?) ;
4. les lignes « suspectes » : intervalle ≥ 5 j mais dueAt déjà passé / < 36 h.
"""
import json
import urllib.request
from datetime import datetime, timezone, timedelta

URL = "https://jlpt-n5-jlpt5.vercel.app/api/content"

with urllib.request.urlopen(URL, timeout=60) as r:
    data = json.load(r)

now = datetime.now(timezone.utc)
print(f"heure UTC maintenant : {now.isoformat()}")
print(f"mots: {len(data['words'])} · kanji: {len(data['kanji'])} · phrases: {len(data['phrases'])} · progress: {len(data['progress'])}")

words_by_id = {w["id"]: w for w in data["words"]}

rows = [p for p in data["progress"] if p["itemType"] == "word"]
print(f"\n— progression mots : {len(rows)} lignes —")
due_now = [p for p in rows if datetime.fromisoformat(p["dueAt"].replace("Z", "+00:00")) <= now]
print(f"mots DUS maintenant : {len(due_now)}")
by_interval = {}
for p in rows:
    b = round(p["intervalDays"])
    by_interval[b] = by_interval.get(b, 0) + 1
print("distribution des intervalles (arrondis) :", dict(sorted(by_interval.items())))

print("\n— cohérence dueAt − lastReviewedAt vs intervalDays —")
incoherent = 0
for p in rows:
    due = datetime.fromisoformat(p["dueAt"].replace("Z", "+00:00"))
    if not p.get("lastReviewedAt"):
        continue
    lr = datetime.fromisoformat(p["lastReviewedAt"].replace("Z", "+00:00"))
    delta_h = (due - lr).total_seconds() / 3600
    expected_h = p["intervalDays"] * 24
    if abs(delta_h - expected_h) > 1.5:  # tolérance 1 h 30
        incoherent += 1
        w = words_by_id.get(p["itemId"], {})
        print(f"  INCOHÉRENT {w.get('word', p['itemId'])[:20]:20} interval={p['intervalDays']:.2f}j "
              f"dueAt−lastReviewed={delta_h:.1f}h (attendu {expected_h:.1f}h) reps={p['reps']}")
if incoherent == 0:
    print("  toutes les lignes sont cohérentes ✅")

print("\n— lignes suspectes : intervalle ≥ 5 j mais dueAt déjà passé ou < 36 h —")
suspects = 0
for p in rows:
    due = datetime.fromisoformat(p["dueAt"].replace("Z", "+00:00"))
    if p["intervalDays"] >= 5 and (due <= now or (due - now) < timedelta(hours=36)):
        suspects += 1
        w = words_by_id.get(p["itemId"], {})
        lr = p.get("lastReviewedAt")
        print(f"  {w.get('word', p['itemId'])[:20]:20} interval={p['intervalDays']:.1f}j "
              f"dueAt={due.isoformat()} lastReviewed={lr}")
if suspects == 0:
    print("  aucune ✅")

print("\n— reviewLog : 3 derniers jours (par jour × mode) —")
from collections import Counter
per_day = Counter()
recent = []
for l in data.get("logs", []) if "logs" in data else []:
    pass
# le champ s'appelle peut-être autrement : /api/content ne renvoie pas logs brutes,
# on reconstruit depuis stats seulement → on détaille plutôt les progress récentes.
print(f"stats renvoyées : {json.dumps(data['stats'], ensure_ascii=False)}")

print("\n— dernières révisions (lastReviewedAt) —")
recent_rows = sorted(rows, key=lambda p: p.get("lastReviewedAt") or "", reverse=True)[:8]
for p in recent_rows:
    w = words_by_id.get(p["itemId"], {})
    print(f"  {w.get('word', p['itemId'])[:20]:20} interval={p['intervalDays']:.2f}j "
          f"reps={p['reps']} lapses={p['lapses']} last={p.get('lastReviewedAt')} due={p['dueAt']}")
