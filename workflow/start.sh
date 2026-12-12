#!/bin/sh
set -eu
n8n import:workflow --input=/workflow/onboarding.json
n8n publish:workflow --id=northstaronboard
exec n8n start
