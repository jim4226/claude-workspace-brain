set -eu
cat > WORKSPACE_BRAIN.md <<'END_NOTE'
# WORKSPACE BRAIN
## ACTIVE FOCUS
Stabilize the report worker.
## DECISIONS LOG
- May 10: Returned the connection limit to 12 because requests timed out during the import.
- May 08: Tried a limit of 30 to reduce queue time.
## OPEN QUESTIONS
- Would a second worker help? No approval yet.
END_NOTE
