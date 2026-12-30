PY = .venv/bin/python
.PHONY: setup setup-demo run showcase demo test evaluate timing

setup: REQUIREMENTS = requirements-dev.txt
setup-demo: REQUIREMENTS = requirements.txt
setup setup-demo:
	python3 -m venv .venv
	$(PY) -m pip install --only-binary=:all: -r $(REQUIREMENTS)

showcase:
	$(PY) -m meetingos.showcase

timing:
	$(PY) -m evaluations.timing

run:
	$(PY) -m uvicorn meetingos.api:app --host 127.0.0.1 --port 8023 --no-access-log

demo:
	$(PY) -m meetingos.demo

test:
	$(PY) -m pytest -q

evaluate:
	$(PY) -m pytest -v tests/test_development.py

.PHONY: score baseline benchmark

score:
	$(PY) -m evaluations.score

baseline:
	$(PY) -m evaluations.collect rules
	$(PY) -m evaluations.score --runs .local/benchmark --rules-only --save

benchmark:
	$(PY) -m evaluations.collect rules
	$(PY) -m evaluations.collect qwen
	$(PY) -m evaluations.score --runs .local/benchmark --save

.PHONY: match-demo
match-demo:
	$(PY) -m meetingos.match_demo

.PHONY: recommend-demo
recommend-demo:
	$(PY) -m meetingos.recommend_demo

.PHONY: seller-demo pilot-check execute-demo
seller-demo:
	$(PY) -m meetingos.seller_demo

pilot-check:
	$(PY) -m meetingos.seller_demo pilot

execute-demo:
	$(PY) -m meetingos.seller_demo execute

.PHONY: evaluate-workflow
evaluate-workflow:
	$(PY) -m evaluations.workflow
