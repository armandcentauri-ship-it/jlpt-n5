#!/bin/bash
# E2E : carte ratée (Encore) puis réussie en rattrapage — doit « graduer » au-delà de 10 min
set -e
BASE=http://127.0.0.1:3000
WID=cmvw8xw6000dhoxlxl50lmndq

curl -s -o /dev/null -X POST $BASE/api/reset -H 'Content-Type: application/json' -d '{}'

step() { # grade label attendu_min
  R=$(curl -s -X POST $BASE/api/review -H 'Content-Type: application/json' \
    -d "{\"itemType\":\"word\",\"itemId\":\"$WID\",\"grade\":$1,\"mode\":\"flashcard\"}")
  python3 - "$2" "$3" <<PY
import sys, json
p = json.loads('''$R''')["progress"]
print(f"{sys.argv[1]:42} interval: {p['intervalDays']:.3f} j · reps {p['reps']} · lapses {p['lapses']}")
ok = p['intervalDays'] >= float(sys.argv[2])
print(f"{'':42} {'✅' if ok else '❌ Attendu ≥ ' + sys.argv[2] + ' j'}")
PY
}

echo "-- scénario utilisateur : rate puis réussit --"
step 0 "carte ratée (Encore → 10 min)"          0
step 3 "rattrapage réussi : Facile"             3
step 0 "re-rate (Encore → 10 min)"              0
step 2 "rattrapage réussi : Bien"               1

curl -s -o /dev/null -X POST $BASE/api/reset -H 'Content-Type: application/json' -d '{}'
echo "-- reset final ok --"
