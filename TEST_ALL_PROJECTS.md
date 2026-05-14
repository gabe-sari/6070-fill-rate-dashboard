# Try Different Billing Projects

## Test All Your Projects

You have 5 projects. Let's test each one systematically.

Run these commands one by one:

```bash
# Test 1: gcp-e2e-fillrate-external-user (most relevant!)
gcloud auth application-default login --project=gcp-e2e-fillrate-external-user
cd rdc-fillrate-dashboard
python test_bq_auth.py

# If that fails, try Test 2:
gcloud auth application-default login --project=wmt-ce-core-playground-dev
python test_bq_auth.py

# If that fails, try Test 3:
gcloud auth application-default login --project=gcp-dcengineering-hub
python test_bq_auth.py

# If that fails, try Test 4:
gcloud auth application-default login --project=wmt-us-atlas-reporting-prod
python test_bq_auth.py

# If that fails, try Test 5:
gcloud auth application-default login --project=wmt-supply-chain-obsl
python test_bq_auth.py
```

## What This Does

The `--project=` flag sets the **quota project** in your credentials, which tells Google Cloud which project to bill for queries.

## If ALL Fail

Then you have READ-ONLY access to all these projects. You'll need to:

1. **Request an AD group for query execution**, OR
2. **Use GDP API mode** (which works perfectly right now!)

## Quick Test Command

```bash
# Try the most promising one first:
gcloud auth application-default login --project=gcp-e2e-fillrate-external-user --quiet
cd rdc-fillrate-dashboard && python test_bq_auth.py
```

Let me know which one works! 🐶
