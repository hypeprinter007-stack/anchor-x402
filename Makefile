.PHONY: install lock bundle build verify deploy test clean

PY := .venv/bin/python

install:
	uv venv .venv --python 3.12
	uv pip install --python $(PY) -r requirements.txt

lock:
	uv pip compile requirements.in -o requirements.txt

bundle:
	npm install --silent
	npm run build

build: bundle
	sam build
	$(MAKE) verify

# The cp lists below are hand-maintained and drift from what the code imports;
# sam build never imports the result, so drift ships silently. Gate on it.
verify:
	$(PY) scripts/verify_artifacts.py

# Invoked by SAM (BuildMethod: makefile). Lambda only needs the runtime files —
# excluding node_modules, .venv, docs, tests, etc. keeps the unzipped artifact
# under Lambda's 250 MB limit.
#
# AnchorFunction is the FastAPI handler — needs the full anchor codebase + deps.
# DivigentSweep/OracleKeeper are cron Lambdas that only need web3 + eth-account
# + a tiny subset of services/. Split builds keep their artifacts ~10x smaller
# (~5-10 MB vs ~64 MB), shaving meaningful cold-start latency off the 5-min
# sweep schedule.

build-AnchorFunction:
	# Cross-compile from macOS arm64 to Lambda's Linux x86_64. Native modules
	# (pydantic_core, cryptography, solders, ...) need the right wheel.
	python3 -m pip install \
		--platform manylinux2014_x86_64 \
		--only-binary=:all: \
		--python-version 3.12 \
		--implementation cp \
		--quiet \
		-r requirements.txt \
		-t "$(ARTIFACTS_DIR)"
	cp app.py models.py "$(ARTIFACTS_DIR)/"
	cp -r services "$(ARTIFACTS_DIR)/"
	# x402 service registry for /v1/ledger (regenerate: node scripts/build-registry.mjs)
	mkdir -p "$(ARTIFACTS_DIR)/data"
	cp data/x402_registry.json "$(ARTIFACTS_DIR)/data/"
	# Standing authorization for POST /v1/a2a — read at request time, so it
	# must ship with the bundle or every peer call fails closed.
	cp data/a2a-policy.json "$(ARTIFACTS_DIR)/data/"
	# Hand-authored skill metadata; scripts/gen_agent_card.py merges it with the
	# charging table. Not read at runtime, but shipped so the --check guard works.
	cp data/agent-card-skills.json "$(ARTIFACTS_DIR)/data/"
	# Official A2A 0.3.0 JSON Schema — the card is validated against it in tests.
	cp data/a2a-0.3.0-schema.json "$(ARTIFACTS_DIR)/data/"
	mkdir -p "$(ARTIFACTS_DIR)/static"
	cp static/chat.html static/chat.bundle.js.gz static/farcaster.json static/icon.png static/splash.png static/s.png "$(ARTIFACTS_DIR)/static/"
	# Ship the .well-known/x402.json discovery doc + robots.txt + llms.txt
	# from docs/ at their canonical paths so the Lambda and the GitHub Pages
	# site read the same source files (single source of truth).
	mkdir -p "$(ARTIFACTS_DIR)/docs/.well-known"
	cp docs/.well-known/x402.json "$(ARTIFACTS_DIR)/docs/.well-known/x402.json"
	# Agent card: served on the API origin and read at runtime by /v1/a2a for
	# the skill catalog + our own key block.
	cp docs/.well-known/agent-card.json "$(ARTIFACTS_DIR)/docs/.well-known/agent-card.json"
	# ERC-8004 registration file — proves this domain controls the registry agentId.
	cp docs/.well-known/agent-registration.json "$(ARTIFACTS_DIR)/docs/.well-known/agent-registration.json"
	# AI Catalog (ai-catalog.io) discovery doc — wraps our A2A card, MCP server,
	# and OpenAPI as typed entries with the x402 access/monetization extension.
	cp docs/.well-known/ai-catalog.json "$(ARTIFACTS_DIR)/docs/.well-known/ai-catalog.json"
	cp docs/robots.txt "$(ARTIFACTS_DIR)/docs/robots.txt"
	cp docs/llms.txt   "$(ARTIFACTS_DIR)/docs/llms.txt"
	# Strip files Lambda doesn't need (size: 250 MB unzipped limit)
	#  - boto3/botocore: provided by the Lambda Python runtime
	#  - __pycache__, *.dist-info, tests: dev-time only
	rm -rf "$(ARTIFACTS_DIR)/boto3" "$(ARTIFACTS_DIR)/botocore" "$(ARTIFACTS_DIR)/s3transfer" "$(ARTIFACTS_DIR)/jmespath"
	find "$(ARTIFACTS_DIR)" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true
	# Note: *.dist-info dirs are kept — some packages query their own metadata
	# (e.g. email-validator) and importlib.metadata.entry_points needs them.

build-RefundCronFunction:
	# Daily refund backstop. Needs web3 + eth-account for USDC transfer +
	# boto3 (Lambda-provided) for DDB. Uses requirements-cron.txt's
	# minimal web3 set; pulls in services/refund.py + secrets + refund_cron.
	python3 -m pip install \
		--platform manylinux2014_x86_64 \
		--only-binary=:all: \
		--python-version 3.12 \
		--implementation cp \
		--quiet \
		-r requirements-cron.txt \
		-t "$(ARTIFACTS_DIR)"
	mkdir -p "$(ARTIFACTS_DIR)/services"
	touch "$(ARTIFACTS_DIR)/services/__init__.py"
	# screen.py is not optional here: refund.py imports it at module level for
	# the pre-payout sanctions gate, so omitting it made `from services import
	# refund` raise ImportError and killed the whole cron invocation. Its only
	# third-party import is requests, which web3 already pulls in transitively.
	# payment_claim.py + a2a.py: refunds are gated on a settled-payment mark kept
	# in the A2A state table (a2a.py imports cryptography, pinned in the cron reqs).
	cp services/refund.py services/refund_cron.py services/secrets.py services/screen.py services/ofac_sdn.py services/payment_claim.py services/a2a.py "$(ARTIFACTS_DIR)/services/"
	rm -rf "$(ARTIFACTS_DIR)/boto3" "$(ARTIFACTS_DIR)/botocore" "$(ARTIFACTS_DIR)/s3transfer" "$(ARTIFACTS_DIR)/jmespath"
	find "$(ARTIFACTS_DIR)" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true

build-CdpHeartbeatFunction:
	# Daily discovery heartbeat. Needs httpx + x402 SDK + eth-account; reuses
	# requirements.txt to keep the pin set unified with AnchorFunction. Only
	# fires once a day so artifact size isn't worth a third requirements file.
	python3 -m pip install \
		--platform manylinux2014_x86_64 \
		--only-binary=:all: \
		--python-version 3.12 \
		--implementation cp \
		--quiet \
		-r requirements.txt \
		-t "$(ARTIFACTS_DIR)"
	mkdir -p "$(ARTIFACTS_DIR)/services"
	touch "$(ARTIFACTS_DIR)/services/__init__.py"
	cp services/cdp_heartbeat.py "$(ARTIFACTS_DIR)/services/"
	rm -rf "$(ARTIFACTS_DIR)/boto3" "$(ARTIFACTS_DIR)/botocore" "$(ARTIFACTS_DIR)/s3transfer" "$(ARTIFACTS_DIR)/jmespath"
	find "$(ARTIFACTS_DIR)" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
	find "$(ARTIFACTS_DIR)" -name "*.pyc" -delete 2>/dev/null || true

build-SdnWatchFunction:
	# Weekly SDN drift check. Standard library only: compares Treasury's list
	# with the deployed services/ofac_sdn.py.
	mkdir -p "$(ARTIFACTS_DIR)/services"
	touch "$(ARTIFACTS_DIR)/services/__init__.py"
	cp services/sdn_watch.py services/ofac_sdn.py "$(ARTIFACTS_DIR)/services/"

deploy: verify
	sam deploy --stack-name anchor-x402 --capabilities CAPABILITY_IAM --resolve-s3 --no-confirm-changeset --no-fail-on-empty-changeset --region us-east-1

deploy-guided:
	sam deploy --stack-name anchor-x402 --capabilities CAPABILITY_IAM --resolve-s3 --guided

test:
	curl -s $$(jq -r '.[].Outputs[]|select(.OutputKey=="ApiUrl").OutputValue' .aws-sam/build/cfn-stack.json 2>/dev/null || echo http://localhost:8000)/health

local:
	$(PY) -m uvicorn app:app --reload --host 0.0.0.0 --port 8000

clean:
	rm -rf .aws-sam/ __pycache__ services/__pycache__
